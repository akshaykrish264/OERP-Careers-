"""ATS: CV text, rule-based score and "shortlist the top N" for HR.

Score (0-100) of a Job Applicant against its Job Opening, in four parts with
weights from Candidate Portal Settings (default 45 / 30 / 10 / 15):

    Skills      the opening's Required Skills (if that is empty: the
                Designation's skills, else the skills of the Skill list that
                the description names), looked up as whole words in the CV and
                the profile. Must Have counts 2, Nice to Have 1. A skill found
                counts in full when the candidate rates it Advanced or Expert,
                or (not rated) it appears in the work history; Intermediate or
                not rated 85%, Beginner 60%.
    Experience  against the opening's minimum (else the lower end of its
                Experience Level): total years count once, years in related
                jobs twice. A job of the work history is related when its
                title shares the opening's field ("Process" in "Process
                Engineer", with a few synonyms such as purchase / procurement)
                or its text names one of the opening's skills. Lead / Manager
                openings also look for a lead or manager title.
    Education   the qualification the description asks for (the lowest degree
                it names, not counting "preferred" or "a plus") and its field
                ("in Chemical Engineering"). Left out when it names none.
    CV and      the CV can be read and has contact details, dated work history
    profile     (or the candidate is a fresher), education and skills; the
                profile has a summary or headline and every job described.

Salary, location and notice period are shown to HR but not scored. A part
that cannot apply (no skills anywhere) is left out and the others are scaled
up. This is keyword matching, not AI: it orders CVs for a person to review,
it never rejects anyone by itself.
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
from frappe.utils import cint, date_diff, flt, fmt_money, getdate, now_datetime, nowdate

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


def _table_skills(opening):
	rows = frappe.get_all(
		"Job Opening Skill",
		filters={"parent": opening, "parenttype": "Job Opening", "parentfield": "custom_required_skills"},
		fields=["skill", "importance"],
		order_by="idx asc",
	)
	return [(r.skill, 1 if r.importance == "Nice to Have" else 2, r.importance or "Must Have") for r in rows if r.skill]


def _designation_skills(designation):
	if not designation or not frappe.db.table_exists("Designation Skill"):
		return []
	skills = frappe.get_all(
		"Designation Skill", filters={"parent": designation, "parenttype": "Designation"}, pluck="skill"
	)
	return [(skill, 1, "Nice to Have") for skill in skills if skill]


def opening_skills(opening):
	"""[(skill, weight, importance)] for a Job Opening name: its Required
	Skills, else its Designation's skills."""
	return _table_skills(opening) or _designation_skills(frappe.db.get_value("Job Opening", opening, "designation"))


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
	"""The opening's skills found in text, as the portal shows them to
	candidates: (share 0-100, or None when it has no skills, matched, missing)."""
	return match_skills(opening_skills(opening), text)


def match_skills(skills, text):
	"""Weighted share (0-100) of [(skill, weight, importance)] found in text,
	with the matched and missing names. None when there are no skills."""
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


# ------------------------------------------------------------------ scoring

DEFAULT_WEIGHTS = {"skills": 45, "experience": 30, "education": 10, "profile": 15}

# usual years of each Experience Level (None: no upper end). The lower end is
# the minimum when the opening sets no Minimum Experience.
LEVEL_YEARS = {"Entry Level": (0, 2), "Mid Level": (2, 5), "Senior": (5, 10), "Lead / Manager": (8, None)}

# a skill that is found counts this much, by the level the candidate gives it
SKILL_CREDIT = {"Expert": 1.0, "Advanced": 1.0, "Intermediate": 0.85, "Beginner": 0.6}
UNRATED_CREDIT = 0.85  # no level given, and not seen in the work history

# words of a job title that say what kind of job it is, not its field
ROLE_NOUNS = {
	"engineer", "officer", "executive", "manager", "technician", "developer", "specialist", "analyst",
	"coordinator", "supervisor", "consultant", "operator", "administrator", "architect", "designer",
	"inspector", "foreman", "incharge", "intern", "apprentice", "director", "representative",
}  # fmt: skip
# a field word of the opening's title also finds these in a job title
FIELD_SYNONYMS = (
	{"procurement", "purchase", "purchasing", "buyer", "buying", "sourcing"},
	{"hse", "ehs", "hsse", "safety"},
	{"software", "programmer", "programming"},
	{"instrumentation", "instrument", "controls"},
	{"drilling", "driller"},
	{"maintenance", "reliability"},
	{"accounts", "accounting", "finance"},
	{"logistics", "warehouse", "stores"},
)
LEAD_TITLE = re.compile(
	r"\b(?:lead|leader|manager|head|chief|supervisor|superintendent|in[\s-]?charge|principal|director|foreman)\b",
	re.I,
)

EDUCATION_LEVELS = ("School", "Diploma", "Graduate", "Post Graduate", "Doctorate")
# degrees named in a job description. Not cv_parse.DEGREES, which reads CVs:
# it also takes "HSE", "NEBOSH" and "secondary", which mean other things here.
JD_DEGREES = (
	("Doctorate", r"\bph\.?\s?d\b|\bdoctorate\b"),
	(
		"Post Graduate",
		r"\bm\.?\s?tech\b|\bm\.\s?e\b|\bmba\b|\bm\.?\s?sc\b|\bm\.?\s?com\b|\bmca\b|\bmasters?\b|\bmaster'?s\b|"
		r"\bpost[\s-]?graduat\w*",
	),
	(
		"Graduate",
		r"\bb\.?\s?tech\b|\bb\.\s?e\b|\bb\.?\s?sc\b|\bb\.?\s?com\b|\bbca\b|\bbba\b|\bb\.\s?a\b|\bbachelors?\b|"
		r"\bbachelor'?s\b|(?<!post )(?<!post-)\bgraduate\b|\bdegree\b",
	),
	("Diploma", r"\bdiploma\b|\bpolytechnic\b|\biti\b"),
	("School", r"\b(?:10|12)\s?th\b|\bsslc\b|\bssc\b|\bhsc\b|\bhigher\s+secondary\b|\bhigh\s+school\b|\bplus\s+two\b"),
)
JD_DEGREE_PATTERNS = [(level, re.compile(pattern, re.I)) for level, pattern in JD_DEGREES]
NOT_REQUIRED = re.compile(r"\b(?:plus|preferred|preferably|advantage|advantageous|desirable|nice to have|bonus)\b", re.I)
FIELD = re.compile(
	r"\b(?:in|of)\s+([a-z][a-z &/,\-]*?)(?=\s+(?:from|with|at|having|or\s+equivalent|or\s+related|is|are)\b|[.;:()]|$)"
)
FIELD_STOP = {
	"engineering", "engineer", "science", "sciences", "technology", "studies", "study", "degree", "related",
	"relevant", "field", "fields", "equivalent", "any", "discipline", "disciplines", "and", "the", "from",
	"recognised", "recognized", "university", "similar", "subject", "subjects", "allied", "experience",
	"years", "year", "work", "working",
}  # fmt: skip
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CV_READABLE = 300  # characters of CV text


def _stem(word):
	"""'instrumentation' -> 'instrument', 'drilling' -> 'drill': the start of a
	word to look for, so that its other forms match too."""
	if not word.endswith("ss"):
		for suffix in ("ation", "ment", "ing", "ers", "er", "s"):
			if word.endswith(suffix) and len(word) - len(suffix) >= 4:
				return word[: -len(suffix)]
	return word


def _word_in(word, text):
	return bool(re.search(r"(?<![a-z0-9])" + re.escape(_stem(word)), text))


def title_words(*titles):
	"""(field words, role words) of job titles: "Senior Process Engineer" ->
	({"process"}, {"engineer"}). Field words bring their FIELD_SYNONYMS."""
	words = set()
	for title in titles:
		words |= {w for w in re.findall(r"[a-z]{3,}", (title or "").lower()) if w not in STOP_WORDS}
	fields = words - ROLE_NOUNS
	for group in FIELD_SYNONYMS:
		if fields & group:
			fields |= group
	return fields, words & ROLE_NOUNS


def job_related(job, field_words, role_words, skills):
	"""Does a job of the work history count for the opening? Its title shares
	the opening's field ("Process Engineer" for a process role), or for an
	opening without one ("Engineer") the role; or its text names one of the
	opening's skills."""
	title = _norm(job.get("designation"))
	if any(_word_in(word, title) for word in (field_words or role_words)):
		return True
	text = _norm(" ".join(p for p in (job.get("designation"), job.get("description")) if p))
	return any(skill_found(skill, text) for skill in skills)


def job_years(job, today):
	start = job.get("from_date")
	end = today if cint(job.get("currently_working")) else job.get("to_date")
	if not start or not end or getdate(end) < getdate(start):
		return 0.0
	return date_diff(end, start) / 365.25


def experience_part(level, minimum, years, jobs, field_words=(), role_words=(), skills=(), today=None):
	"""Experience against the opening (ratio 0-1) and what was found. Against
	the minimum count the total years once and the years in related jobs of
	the work history twice; with no work history only the total counts.
	Lead / Manager openings also count a lead or manager title, once."""
	today = getdate(today or nowdate())
	band = LEVEL_YEARS.get(level or "")
	minimum = flt(minimum) or (band[0] if band else 0)
	years = flt(years)
	parts = [(1.0 if minimum <= 0 else min(1.0, years / minimum), 1)]
	related = [job for job in jobs if job_related(job, field_words, role_words, skills)]
	related_years = sum(job_years(job, today) for job in related)
	if years > 0:
		related_years = min(related_years, years)
	checked = bool(jobs)
	if minimum > 0 and checked:
		parts.append((min(1.0, related_years / minimum), 2))
	lead = None
	if level == "Lead / Manager":
		lead = any(LEAD_TITLE.search(job.get("designation") or "") for job in jobs)
		parts.append((1.0 if lead else 0.0, 1))
	return frappe._dict(
		ratio=sum(ratio * weight for ratio, weight in parts) / sum(weight for _ratio, weight in parts),
		minimum=minimum,
		related_years=round(related_years, 1),
		related=[job.get("designation") for job in related if job.get("designation")],
		checked=checked,
		lead=lead,
		above=bool(band and band[1] is not None and years > band[1]),
		band=band,
	)


def _plain_lines(description):
	text = re.sub(r"<\s*(?:br|/p|/li|/h[1-6]|/div|/tr)\b[^>]*>", "\n", description or "", flags=re.I)
	text = html.unescape(re.sub(r"<[^>]+>", " ", text))
	return [re.sub(r"\s+", " ", part).strip().lower() for part in re.split(r"[\n;]", text) if part.strip()]


def required_education(description):
	"""(level, field words) that a job description asks for: the lowest degree
	it names, leaving out "preferred" and "a plus" ones; (None, []) when it
	names none. "B.E. / B.Tech in Chemical Engineering" -> ("Graduate", ["chemical"])."""
	best = None
	for line in _plain_lines(description):
		line = re.sub(r"\([^)]*\)", lambda m: " " if NOT_REQUIRED.search(m.group()) else m.group(), line)
		line = ",".join(part for part in line.split(",") if not NOT_REQUIRED.search(part))
		for level, pattern in JD_DEGREE_PATTERNS:
			match = pattern.search(line)
			rank = EDUCATION_LEVELS.index(level)
			if match and (best is None or rank < best[0]):
				best = (rank, line[match.start() :])
	if best is None:
		return None, []
	field = FIELD.search(best[1])
	words = [w for w in re.findall(r"[a-z]{3,}", field.group(1)) if w not in FIELD_STOP] if field else []
	return EDUCATION_LEVELS[best[0]], words


def education_level(row):
	"""Rank in EDUCATION_LEVELS of an education row, -1 when unknown."""
	if row.get("level") in EDUCATION_LEVELS:
		return EDUCATION_LEVELS.index(row.get("level"))
	from oerp_careers.cv_parse import DEGREE_PATTERNS  # highest first

	text = " ".join(p for p in (row.get("qualification"), row.get("specialisation")) if p)
	return next((EDUCATION_LEVELS.index(level) for level, pattern in DEGREE_PATTERNS if pattern.search(text)), -1)


def education_part(required, field_words, rows):
	"""(ratio 0-1, highest education row, field found: True / False / None
	when the job asks for no field). One level below the one asked for counts
	40%; the level counts 60% and the field 40% when a field is asked for."""
	if not rows:
		return 0.0, None, None
	best = max(rows, key=education_level)
	if not required:
		return 1.0, best, None
	need, have = EDUCATION_LEVELS.index(required), education_level(best)
	level = 1.0 if have >= need else 0.4 if have == need - 1 else 0.0
	if not field_words:
		return level, best, None
	text = _norm(" ".join(p for row in rows for p in (row.get("qualification"), row.get("specialisation")) if p))
	found = any(_word_in(word, text) for word in field_words)
	return 0.6 * level + 0.4 * found, best, found


def completeness_checks(resume_text, cv, profile=None):
	"""[(check, done)]: what the CV has (cv: cv_parse's reading of it) and,
	when there is a profile, whether it has a summary and every job described."""
	text = resume_text or ""
	cv = cv or {}
	fresher = bool(profile and cint(profile.get("is_fresher")))
	checks = [
		("cv_readable", len(text.strip()) >= CV_READABLE),
		("cv_contact", bool(EMAIL.search(text) or (cv.get("personal") or {}).get("phone"))),
		("cv_work", bool(cv.get("experience")) or fresher),
		("cv_education", bool(cv.get("education"))),
		("cv_skills", len(cv.get("skills") or []) >= 3),
	]
	if profile:
		jobs = profile.get("experience") or []
		checks.append(("summary", bool(profile.get("summary") or profile.get("headline"))))
		checks.append(("jobs_described", all(job.get("description") for job in jobs) if jobs else fresher))
	return checks


def _same_skill(a, b):
	return skill_found(a, _norm(b)) or skill_found(b, _norm(a))


def skills_part(skills, text, rated=(), work_text=""):
	"""(ratio 0-1, matched, missing, counted lower [(skill, level)]) for
	[(skill, weight, importance)]. text: the CV and profile, normalised; rated:
	the profile's [(skill, level, years)]; work_text: the work history, normalised."""
	total = sum(weight for _skill, weight, _imp in skills)
	got, matched, missing, lower = 0.0, [], [], []
	for skill, weight, _imp in skills:
		if not skill_found(skill, text):
			missing.append(skill)
			continue
		level = next((lvl for name, lvl, _years in rated if lvl and _same_skill(skill, name)), None)
		if level in SKILL_CREDIT:
			credit = SKILL_CREDIT[level]
		else:
			credit = 1.0 if skill_found(skill, work_text) else UNRATED_CREDIT
		got += weight * credit
		matched.append(skill)
		if credit < 1:
			lower.append((skill, level))
	return (got / total if total else 0.0), matched, missing, lower


def _weights():
	s = settings()
	weights = {
		"skills": cint(s.skills_weight),
		"experience": cint(s.experience_weight),
		"education": cint(s.get("education_weight")),
		"profile": cint(s.profile_weight),
	}
	return weights if any(weights.values()) else dict(DEFAULT_WEIGHTS)


def ats_skills(opening_doc):
	"""Skills the score looks for, and where they come from (None: the
	opening's Required Skills). Else the Designation's skills, else the skills
	of the Skill list that the description names (all Nice to Have)."""
	skills = _table_skills(opening_doc.name)
	if skills:
		return skills, None
	skills = _designation_skills(opening_doc.designation)
	if skills:
		return skills, _("skills of the designation")
	text = _norm(" ".join(_plain_lines(opening_doc.description)))
	named = [name for name in frappe.get_all("Skill", pluck="name") if skill_found(name, text)]
	return [(name, 1, "Nice to Have") for name in named], (_("skills named in the description") if named else None)


def _read_cv(text):
	"""cv_parse's reading of the CV text: work history, education, skills."""
	if len((text or "").strip()) < 50:
		return {}
	from oerp_careers.cv_parse import parse_text

	try:
		return parse_text(text, skill_names=frappe.get_all("Skill", pluck="name"), today=getdate(nowdate()))
	except Exception:
		frappe.log_error(title="Careers: ATS could not read the CV layout", message=frappe.get_traceback())
		return {}


def _pct(ratio):
	return round(100 * ratio)


def _num(value):
	return f"{flt(value, 1):g}"


def compute_score(opening_doc, resume_text="", profile=None, years=None, applicant=None):
	"""(score, breakdown lines, matched skills, missing skills). years: the
	candidate's total experience; None reads it from the CV's work history."""
	weights = _weights()
	resume_text = resume_text or ""
	text = _norm("\n".join([resume_text, profile_text(profile)]))
	cv = _read_cv(resume_text)
	jobs = (profile.get("experience") if profile else None) or cv.get("experience") or []
	schools = (profile.get("education") if profile else None) or cv.get("education") or []
	rated = [(row.skill, row.level, flt(row.years)) for row in ((profile.get("skills") if profile else None) or [])]
	today = getdate(nowdate())
	if years is None:
		years = round(sum(job_years(job, today) for job in jobs), 1)
	parts, lines = {}, []

	skills, source = ats_skills(opening_doc)
	matched, missing = [], []
	if skills and weights["skills"]:
		work_text = _norm(
			"\n".join(" ".join(p for p in (job.get("designation"), job.get("description")) if p) for job in jobs)
		)
		ratio, matched, missing, lower = skills_part(skills, text, rated, work_text)
		parts["skills"] = (ratio, weights["skills"])
		line = _("Skills {0}%: {1} of {2} found").format(_pct(ratio), len(matched), len(skills))
		if source:
			line += f" ({source})"
		if missing:
			line += "; " + _("missing: {0}").format(", ".join(missing))
		if lower:
			named = ", ".join(f"{name} ({_(level) if level else _('not rated')})" for name, level in lower)
			line += "; " + _("counted lower: {0}").format(named)
		lines.append(line)

	if weights["experience"]:
		level = opening_doc.get("custom_experience_level")
		field_words, role_words = title_words(opening_doc.job_title, opening_doc.designation)
		exp = experience_part(
			level,
			opening_doc.get("custom_min_experience"),
			years,
			jobs,
			field_words,
			role_words,
			[skill for skill, _weight, _imp in skills],
			today,
		)
		parts["experience"] = (exp.ratio, weights["experience"])
		line = _("Experience {0}%: {1} years").format(_pct(exp.ratio), _num(years))
		if exp.minimum > 0:
			line += ", " + _("minimum {0}").format(_num(exp.minimum))
		if level:
			line += f" ({_(level)})"
		if exp.minimum > 0:
			if exp.checked:
				line += "; " + _("related work {0} years").format(_num(exp.related_years))
				if exp.related:
					line += " (" + ", ".join(exp.related[:3]) + ")"
			else:
				line += "; " + _("no work history, so related work was not checked")
		if exp.lead is not None:
			line += "; " + (_("has held a lead or manager role") if exp.lead else _("no lead or manager role found"))
		if exp.above:
			line += "; " + _("more than the usual {0} to {1} years for this level").format(*exp.band)
		lines.append(line)

	required, subjects = required_education(opening_doc.description)
	if weights["education"] and not required:
		# nothing to compare with: left out, like skills when an opening has none
		lines.append(_("Education not scored: the job description names no qualification"))
	elif weights["education"]:
		ratio, best, field_found = education_part(required, subjects, schools)
		parts["education"] = (ratio, weights["education"])
		if best:
			rank = education_level(best)
			line = _("Education {0}%: {1}").format(
				_pct(ratio), best.get("qualification") or best.get("specialisation") or _("listed")
			)
			if rank >= 0:
				line += f" ({_(EDUCATION_LEVELS[rank])})"
		else:
			line = _("Education {0}%: none listed").format(_pct(ratio))
		asked = _(required) + (" " + _("in {0}").format(" / ".join(subjects)) if subjects else "")
		line += "; " + _("the job asks for {0}").format(asked)
		if field_found is not None:
			line += ", " + (_("same field") if field_found else _("different field"))
		lines.append(line)

	if weights["profile"]:
		labels = {
			"cv_readable": _("CV readable"),
			"cv_contact": _("contact details in CV"),
			"cv_work": _("dated work history in CV"),
			"cv_education": _("education in CV"),
			"cv_skills": _("skills in CV"),
			"summary": _("profile summary"),
			"jobs_described": _("jobs described"),
		}
		checks = completeness_checks(resume_text, cv, profile)
		ratio = sum(done for _check, done in checks) / len(checks)
		parts["profile"] = (ratio, weights["profile"])
		done_list = ", ".join(f"{labels[check]} {_('yes') if done else _('no')}" for check, done in checks)
		lines.append(_("CV and profile {0}%: {1}").format(_pct(ratio), done_list))

	if applicant:
		info = _not_scored(opening_doc, applicant)
		if info:
			lines.append(_("Not scored: {0}").format("; ".join(info)))

	total = sum(weight for _ratio, weight in parts.values())
	score = round(100 * sum(ratio * weight for ratio, weight in parts.values()) / total, 1) if total else 0
	return score, lines, matched, missing


def _not_scored(opening_doc, applicant):
	"""Salary, location and notice period, for HR to judge (not scored)."""
	info = []
	expected, currency = flt(applicant.get("lower_range")), applicant.get("currency")
	low, high = flt(opening_doc.get("lower_range")), flt(opening_doc.get("upper_range"))
	if expected and (low or high) and currency == opening_doc.get("currency"):
		if high and expected > high:
			where = _("above the job's range")
		elif expected < low:
			where = _("below the job's range")
		else:
			where = _("within the job's range")
		info.append(_("expected salary {0}, {1}").format(fmt_money(expected, precision=0, currency=currency), where))
	place = applicant.get("custom_current_location")
	if place and opening_doc.get("location"):
		mode = opening_doc.get("custom_work_mode")
		info.append(
			_("lives in {0}, the job is in {1}").format(place, opening_doc.location) + (f" ({_(mode)})" if mode else "")
		)
	if applicant.get("custom_notice_period") not in (None, ""):
		info.append(_("notice period {0} days").format(cint(applicant.get("custom_notice_period"))))
	return info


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

	# None (no profile and no years entered): read from the CV's work history
	years = flt(applicant.get("custom_total_experience")) or (experience_years(profile) if profile else None)
	score, lines, matched, _missing = compute_score(opening, resume_text, profile, years, applicant)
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


def rescore_all(job_opening=None):
	"""Score every application again (or one opening's), for example after
	the scoring rules or the weights changed:

	    bench --site <site> execute oerp_careers.ats.rescore_all
	"""
	frappe.only_for("System Manager")
	filters = {"job_title": job_opening} if job_opening else {"job_title": ["is", "set"]}
	scored = failed = 0
	for name in frappe.get_all("Job Applicant", filters=filters, pluck="name"):
		try:
			score_applicant(frappe.get_doc("Job Applicant", name))
			scored += 1
		except Exception:
			failed += 1
			frappe.log_error(title=f"Careers: ATS score failed for {name}", message=frappe.get_traceback())
	frappe.db.commit()
	return {"scored": scored, "failed": failed}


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
