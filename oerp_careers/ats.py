"""ATS: CV text, rule-based score and "shortlist the top N" for HR.

Score (0-100) of a Job Applicant against its Job Opening. Three parts, with
weights from Candidate Portal Settings (default 60 / 25 / 15):

    Skills      every skill in the opening's Required Skills table (if that is
                empty, the Designation's skills) is looked up as a whole word
                in the CV text and the candidate's profile (skills, headline,
                summary, work history). Must Have counts 2, Nice to Have 1.
    Experience  candidate's years / the opening's minimum years, at most 1
                (full marks when the opening sets no minimum).
    Profile     one third each: the CV could be read (300+ characters),
                education is listed, the role title appears in CV / headline.

A part that cannot apply (no skills defined anywhere) is left out and the
others are scaled up. This is keyword matching, not AI: it orders CVs for a
person to review, it never rejects anyone by itself.
"""

import html
import io
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from oerp_careers.utils import PROFILE, experience_years, settings

MAX_TEXT = 200_000
STOP_WORDS = {"senior", "junior", "lead", "head", "chief", "assistant", "associate", "trainee", "and", "the", "for", "with"}

# OCR (scanned PDFs): Tesseract, a system program (apt install tesseract-ocr).
# A PDF that gives less text than OCR_MIN_TEXT is taken to be a scan.
OCR_MIN_TEXT = 100
OCR_MAX_PAGES = 4
OCR_DPI = 300
OCR_PAGE_TIMEOUT = 40
OCR_TOTAL_SECONDS = 90


# ------------------------------------------------------------------ CV text


def ocr_available():
	return bool(shutil.which("tesseract"))


def ocr_pdf(content, max_pages=OCR_MAX_PAGES):
	"""Text of a scanned PDF read with Tesseract ("" when it is not installed).
	Pages are drawn as images with pypdfium2; at most max_pages, and no new page
	is read after OCR_TOTAL_SECONDS (a page is cut off there), so an upload never
	waits too long."""
	exe = shutil.which("tesseract")
	if not exe:
		return ""
	import pypdfium2 as pdfium

	started, texts = time.monotonic(), []
	pdf = pdfium.PdfDocument(content)
	try:
		with tempfile.TemporaryDirectory(prefix="careers-ocr-") as folder:
			for index in range(min(len(pdf), max_pages)):
				if OCR_TOTAL_SECONDS - (time.monotonic() - started) < 5:
					break
				path = os.path.join(folder, f"page-{index}.png")
				pdf[index].render(scale=OCR_DPI / 72, grayscale=True).to_pil().save(path)
				# a page never runs past the total budget: the upload stays well under
				# the web server's request timeout (bench default: 120 s)
				left = OCR_TOTAL_SECONDS - (time.monotonic() - started)
				try:
					result = subprocess.run(
						[exe, path, "stdout", "-l", "eng"],
						capture_output=True,
						timeout=max(1, min(OCR_PAGE_TIMEOUT, left)),
						check=False,
					)
				except subprocess.TimeoutExpired:
					break  # keep the pages already read
				texts.append(result.stdout.decode("utf8", "ignore"))
	finally:
		pdf.close()
	return "\n".join(texts)


def extract_text(file_url, ocr=False):
	"""Plain text of a PDF / DOCX / TXT file stored in Frappe ("" when unreadable).
	ocr: read a scanned PDF (no text layer) with Tesseract, when installed. Only
	the profile's CV asks for it: its text is stored, so OCR runs once per CV."""
	if not file_url:
		return ""
	name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not name:
		return ""
	try:
		content = frappe.get_doc("File", name).get_content()
	except Exception:
		return ""
	if isinstance(content, str):
		content = content.encode()
	ext = file_url.rsplit(".", 1)[-1].lower()
	text = ""
	try:
		if content[:4] == b"%PDF":
			from pdfminer.high_level import extract_text as pdf_text

			text = pdf_text(io.BytesIO(content), maxpages=15)
			if ocr and len((text or "").strip()) < OCR_MIN_TEXT:
				try:
					text = ocr_pdf(content) or text
				except Exception:  # keep what pdfminer read
					frappe.log_error(title="Careers: CV OCR failed", message=frappe.get_traceback())
		elif ext == "docx" and content[:2] == b"PK":
			with zipfile.ZipFile(io.BytesIO(content)) as archive:
				xml = archive.read("word/document.xml").decode("utf8", "ignore")
			xml = re.sub(r"</w:p>", "\n", xml)
			text = html.unescape(re.sub(r"<[^>]+>", " ", xml))
		elif ext == "txt":
			text = content.decode("utf8", "ignore")
	except Exception:
		frappe.log_error(title="Careers: CV text extraction failed", message=frappe.get_traceback())
		text = ""
	text = re.sub(r"[ \t\r\f\v]+", " ", text or "")
	return re.sub(r"\n\s*\n+", "\n", text).strip()[:MAX_TEXT]


# ----------------------------------------------------------------- matching


def _norm(text):
	return re.sub(r"\s+", " ", (text or "").lower())


def skill_found(skill, text):
	"""Whole-word match: "SQL" is not found in "MySQL", "Excel" not in
	"excellent". A skill of several parts also matches with other or no
	separators between them: "Node.js" finds "NodeJS" and "node js"."""
	needle = (skill or "").lower().strip()
	if not needle:
		return False
	if re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", text):
		return True
	parts = re.findall(r"[a-z0-9+#]+", needle)
	if len(parts) < 2:
		return False
	pattern = r"[\s\-_./]*".join(re.escape(part) for part in parts)
	return bool(re.search(r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])", text))


def opening_skills(opening):
	"""[(skill, weight, importance)] for a Job Opening name."""
	rows = frappe.get_all(
		"Job Opening Skill",
		filters={"parent": opening, "parenttype": "Job Opening", "parentfield": "custom_required_skills"},
		fields=["skill", "importance"],
		order_by="idx asc",
	)
	if rows:
		return [(r.skill, 1 if r.importance == "Nice to Have" else 2, r.importance or "Must Have") for r in rows]
	designation = frappe.db.get_value("Job Opening", opening, "designation")
	if designation and frappe.db.table_exists("Designation Skill"):
		skills = frappe.get_all(
			"Designation Skill", filters={"parent": designation, "parenttype": "Designation"}, pluck="skill"
		)
		return [(skill, 1, "Nice to Have") for skill in skills if skill]
	return []


def profile_text(profile):
	"""Searchable text of a Candidate Profile (without the CV)."""
	if not profile:
		return ""
	parts = [profile.get("headline"), profile.get("summary"), profile.get("current_employer")]
	parts += [row.skill for row in profile.get("skills") or []]
	for row in profile.get("experience") or []:
		parts += [row.designation, row.description]
	for row in profile.get("education") or []:
		parts += [row.qualification, row.specialisation]
	return "\n".join(p for p in parts if p)


def skill_match(opening, text):
	"""Weighted share (0-100) of the opening's skills found in text, with the
	matched and missing skill names. None when the opening has no skills."""
	skills = opening_skills(opening)
	if not skills:
		return None, [], []
	norm = _norm(text)
	total = sum(weight for _skill, weight, _imp in skills)
	got, matched, missing = 0, [], []
	for skill, weight, _imp in skills:
		if skill_found(skill, norm):
			got += weight
			matched.append(skill)
		else:
			missing.append(skill)
	return round(100 * got / total), matched, missing


def _title_found(opening_doc, text):
	words = set()
	for title in (opening_doc.job_title, opening_doc.designation):
		words |= {w for w in re.findall(r"[a-z]{3,}", (title or "").lower()) if w not in STOP_WORDS}
	if not words:
		return False
	found = sum(1 for w in words if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", text))
	return found >= max(1, len(words) // 2)


def compute_score(opening_doc, resume_text="", profile=None, years=0.0):
	"""(score, breakdown lines, matched skills, missing skills)."""
	s = settings()
	weights = {
		"skills": cint(s.skills_weight),
		"experience": cint(s.experience_weight),
		"profile": cint(s.profile_weight),
	}
	if not any(weights.values()):
		weights = {"skills": 60, "experience": 25, "profile": 15}

	text = _norm("\n".join([resume_text or "", profile_text(profile)]))
	parts, lines = {}, []

	share, matched, missing = skill_match(opening_doc.name, text)
	if share is not None and weights["skills"]:
		parts["skills"] = (share / 100, weights["skills"])
		lines.append(
			_("Skills: {0} of {1} found ({2}%)").format(len(matched), len(matched) + len(missing), share)
			+ (" - " + _("missing: {0}").format(", ".join(missing)) if missing else "")
		)

	if weights["experience"]:
		minimum = flt(opening_doc.get("custom_min_experience"))
		ratio = 1.0 if minimum <= 0 else min(1.0, flt(years) / minimum)
		parts["experience"] = (ratio, weights["experience"])
		lines.append(
			_("Experience: {0} years").format(flt(years, 1))
			+ (" " + _("(minimum {0})").format(flt(minimum, 1)) if minimum > 0 else "")
		)

	if weights["profile"]:
		checks = {
			_("CV readable"): len(resume_text or "") >= 300,
			_("education listed"): bool(profile and profile.get("education")),
			_("role title in CV"): _title_found(opening_doc, text),
		}
		parts["profile"] = (sum(checks.values()) / len(checks), weights["profile"])
		lines.append(
			_("Profile: {0}").format(", ".join(f"{label} {'yes' if ok else 'no'}" for label, ok in checks.items()))
		)

	total = sum(weight for _ratio, weight in parts.values())
	score = round(100 * sum(ratio * weight for ratio, weight in parts.values()) / total, 1) if total else 0
	return score, lines, matched, missing


# ------------------------------------------------------------- applicants


def _profile_of(applicant):
	name = applicant.get("custom_candidate_profile")
	if name and frappe.db.exists(PROFILE, name):
		return frappe.get_doc(PROFILE, name)
	return None


def score_applicant(applicant):
	"""Score one Job Applicant and store the result on it."""
	if not applicant.job_title:
		return None
	opening = frappe.get_doc("Job Opening", applicant.job_title)
	profile = _profile_of(applicant)

	if profile and applicant.resume_attachment and applicant.resume_attachment == profile.resume and profile.resume_text:
		resume_text = profile.resume_text
	else:
		resume_text = extract_text(applicant.resume_attachment)

	years = flt(applicant.get("custom_total_experience")) or (experience_years(profile) if profile else 0)
	score, lines, matched, _missing = compute_score(opening, resume_text, profile, years)
	values = {
		"custom_ats_score": score,
		"custom_ats_breakdown": "\n".join(lines),
		"custom_ats_matched_skills": ", ".join(matched),
		"custom_ats_scored_on": now_datetime(),
	}
	applicant.db_set(values, update_modified=False)
	return values


def applicant_after_insert(doc, method=None):
	try:
		score_applicant(doc)
	except Exception:
		frappe.log_error(title=f"Careers: ATS score failed for {doc.name}", message=frappe.get_traceback())


def _check_hr():
	if not frappe.has_permission("Job Applicant", "write"):
		frappe.throw(_("Only HR users can do this."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def rescore_applicant(name):
	_check_hr()
	doc = frappe.get_doc("Job Applicant", name)
	doc.check_permission("write")
	return score_applicant(doc)


@frappe.whitelist(methods=["POST"])
def shortlist(job_opening, limit=None, min_score=None):
	"""Re-score every open application of the opening, then shortlist the best
	ones until the opening has `limit` shortlisted CVs in total. Applications
	under `min_score` are never shortlisted. Candidates get the "Shortlisted"
	e-mail (Notification "Careers: Shortlisted")."""
	_check_hr()
	opening = frappe.get_doc("Job Opening", job_opening)
	opening.check_permission("read")
	s = settings()
	limit = cint(limit) if limit not in (None, "") else (cint(opening.get("custom_shortlist_limit")) or cint(s.default_shortlist_limit) or 5)
	min_score = flt(min_score) if min_score not in (None, "") else flt(opening.get("custom_min_ats_score") or s.default_min_ats_score)

	rows = frappe.get_all(
		"Job Applicant",
		filters={"job_title": job_opening, "status": ["!=", "Rejected"]},
		fields=["name", "custom_shortlisted", "creation"],
		order_by="creation asc",
	)
	already = sum(1 for row in rows if cint(row.custom_shortlisted))
	candidates = []
	for row in rows:
		doc = frappe.get_doc("Job Applicant", row.name)
		values = score_applicant(doc) or {}
		if not cint(row.custom_shortlisted):
			candidates.append((flt(values.get("custom_ats_score")), row.creation, doc))

	candidates.sort(key=lambda c: (-c[0], c[1]))
	slots = max(0, limit - already)
	eligible = [c for c in candidates if c[0] >= min_score]
	picked = eligible[:slots]
	for _score, _created, doc in picked:
		doc.reload()
		doc.custom_shortlisted = 1
		doc.custom_shortlisted_on = now_datetime()
		doc.save()

	return {
		"scored": len(rows),
		"already_shortlisted": already,
		"limit": limit,
		"min_score": min_score,
		"shortlisted": [{"name": d.name, "applicant_name": d.applicant_name, "score": sc} for sc, _c, d in picked],
		"below_min_score": len(candidates) - len(eligible),
		"not_picked": len(eligible) - len(picked),
	}
