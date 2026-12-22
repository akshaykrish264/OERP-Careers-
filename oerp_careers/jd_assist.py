"""Job Description Assistant: drafts a Job Opening's details (description,
skills, experience) from its title and a few points HR types.

The text comes from an AI model on the company's own server, through Ollama
(free and open source); nothing is sent to an outside service. The result is
only a draft: HR sees it in a dialog (public/js/job_opening.js), keeps what is
right, and saves the Job Opening as usual. It never fills salary, dates,
vacancies or facts about the company.

A model on a server without a graphics card needs a minute or more, longer
than a web request may take, so the work runs as a background job and the
form asks for the result every few seconds (get_draft).

Settings: Candidate Portal Settings, section "Job Description Assistant".
"""

import json
import re

import frappe
import requests
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, escape_html, flt

from oerp_careers.utils import settings

DEFAULT_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:4b"
DEFAULT_TIMEOUT = 300
EXPERIENCE_LEVELS = ("Entry Level", "Mid Level", "Senior", "Lead / Manager")
MUST, NICE = "Must Have", "Nice to Have"
CACHE_KEY = "careers_jd_draft:{}"
MAX_POINTS = 3000

# work mode only when HR's own words say it, never the model's guess
WORK_MODE_WORDS = (
	("Hybrid", r"\bhybrid\b"),
	("Remote", r"\bremote\b|\bwork from home\b|\bwfh\b"),
	("On-site", r"\bon[\s-]?site\b|\bin[\s-]office\b|\boffshore\b|\bat site\b"),
)
# "5+ years", "3-5 years" (the lower number), "7 yrs"
YEARS = re.compile(r"(\d{1,2}(?:\.\d)?)(?:\s*(?:-|to)\s*\d{1,2}(?:\.\d)?)?\s*\+?\s*(?:years?|yrs?)\b", re.I)

SCHEMA = {
	"type": "object",
	"properties": {
		"summary": {"type": "string"},
		"responsibilities": {"type": "array", "items": {"type": "string"}},
		"requirements": {"type": "array", "items": {"type": "string"}},
		"nice_to_have": {"type": "array", "items": {"type": "string"}},
		"must_have_skills": {"type": "array", "items": {"type": "string"}},
		"nice_to_have_skills": {"type": "array", "items": {"type": "string"}},
		"experience_level": {"type": "string", "enum": list(EXPERIENCE_LEVELS)},
		"min_experience_years": {"type": "number"},
	},
	"required": [
		"summary",
		"responsibilities",
		"requirements",
		"nice_to_have",
		"must_have_skills",
		"nice_to_have_skills",
		"experience_level",
		"min_experience_years",
	],
}

SYSTEM_PROMPT = """You draft job descriptions for a company's HR team, in clear and plain English.
Use the job title and HR's points. You may add the duties, requirements and skills that are standard for this kind of role.
Never invent a salary, benefits, the company's name, a location, dates or legal requirements that HR did not give.
Skills are short keywords as they would appear in a CV: 1 to 4 words each, for example "Python", "HAZOP", "SAP PM", "Well Control". No sentences.
Answer only with JSON in the requested format."""


class AssistantError(frappe.ValidationError):
	pass


# ----------------------------------------------------------------- settings


def _config():
	doc = settings()
	return frappe._dict(
		enabled=cint(doc.get("jd_assist_enabled")),
		url=(doc.get("jd_ai_url") or DEFAULT_URL).strip().rstrip("/"),
		model=(doc.get("jd_ai_model") or DEFAULT_MODEL).strip(),
		timeout=cint(doc.get("jd_ai_timeout")) or DEFAULT_TIMEOUT,
		intro=(doc.get("jd_company_intro") or "").strip(),
	)


def _check_access():
	if not (frappe.has_permission("Job Opening", "write") or frappe.has_permission("Job Opening", "create")):
		raise frappe.PermissionError(_("Only users who can edit Job Openings can use the assistant."))


# ---------------------------------------------------------------- endpoints


@frappe.whitelist()
def is_enabled():
	return _config().enabled


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def generate(job_title, points=None, experience_level=None, designation=None, department=None):
	"""Start a draft in the background; returns the id to ask get_draft with."""
	_check_access()
	conf = _config()
	if not conf.enabled:
		frappe.throw(_("The Job Description Assistant is switched off in Candidate Portal Settings."))
	job_title = (job_title or "").strip()
	if not job_title:
		frappe.throw(_("Enter the job title."))

	request_id = frappe.generate_hash(length=16)
	_store(request_id, {"status": "running"})
	frappe.enqueue(
		"oerp_careers.jd_assist.run",
		queue="long",
		timeout=conf.timeout + 60,
		request_id=request_id,
		job_title=job_title[:140],
		points=(points or "").strip()[:MAX_POINTS],
		experience_level=experience_level if experience_level in EXPERIENCE_LEVELS else None,
		designation=(designation or "").strip()[:140] or None,
		department=(department or "").strip()[:140] or None,
	)
	return {"request_id": request_id, "timeout": conf.timeout}


@frappe.whitelist()
def get_draft(request_id):
	_check_access()
	if not re.fullmatch(r"[0-9a-f]{16}", request_id or ""):
		frappe.throw(_("Invalid request."))
	key = CACHE_KEY.format(request_id)
	# the background job writes it: always read Redis, never this process's copy
	return frappe.cache.get_value(key, user=frappe.session.user, expires=True, use_local_cache=False) or {
		"status": "unknown"
	}


@frappe.whitelist(methods=["POST"])
def prepare_skills(skills):
	"""The Skill record for each name: an existing one (same name in any
	case or spacing), or a new one when the user may create skills."""
	_check_access()
	existing = _skill_index()
	can_create = frappe.has_permission("Skill", "create")
	resolved, skipped = {}, []  # keyed by the text as the dialog sent it
	for text in (frappe.parse_json(skills) or [])[:40]:
		name = _clean_skill(text)
		if not name:
			skipped.append(str(text))
		elif match := existing.get(_key(name)):
			resolved[text] = match
		elif can_create:
			doc = frappe.get_doc({"doctype": "Skill", "skill_name": name}).insert()
			existing[_key(name)] = resolved[text] = doc.name
		else:
			skipped.append(name)
	return {"skills": resolved, "skipped": skipped}


@frappe.whitelist()
def test_connection():
	"""Settings button: is the AI server up, and is the model downloaded?"""
	frappe.only_for(("System Manager", "HR Manager"))
	conf = _config()
	try:
		response = requests.get(f"{conf.url}/api/tags", timeout=10)
		response.raise_for_status()
	except requests.RequestException:
		return {"ok": False, "message": _("No answer from {0}. Is Ollama installed and running there?").format(conf.url)}
	models = [m.get("name") for m in response.json().get("models") or []]
	ready = conf.model in models or f"{conf.model}:latest" in models
	return {"ok": True, "models": models, "model": conf.model, "model_ready": ready}


# ---------------------------------------------------------------- the job


def _store(request_id, value):
	frappe.cache.set_value(CACHE_KEY.format(request_id), value, user=frappe.session.user, expires_in_sec=3600)


def run(request_id, job_title, points=None, experience_level=None, designation=None, department=None):
	"""Background job (as the user who asked): draft, then keep it for get_draft."""
	try:
		draft = build_draft(job_title, points, experience_level, designation, department)
		_store(request_id, {"status": "done", "draft": draft})
	except AssistantError as e:
		_store(request_id, {"status": "error", "message": str(e)})
	except Exception:
		frappe.log_error(title="Careers: job description assistant failed")
		_store(request_id, {"status": "error", "message": _("The draft could not be made. The error is in the Error Log.")})


def build_draft(job_title, points=None, experience_level=None, designation=None, department=None):
	conf = _config()
	lines = [f"Job title: {job_title}"]
	if designation and designation != job_title:
		lines.append(f"Designation: {designation}")
	if department:
		lines.append(f"Department: {department}")
	if experience_level:
		lines.append(f"Experience level chosen by HR: {experience_level}")
	lines.append("HR's points:\n" + (points or "(none)"))
	lines.append(
		"Write: a summary of the role in 2 to 3 sentences; 5 to 8 responsibilities; 4 to 8 requirements "
		"(qualifications and experience); up to 4 nice-to-have items; 5 to 10 must-have skills; up to 6 "
		"nice-to-have skills; the experience level; the minimum years of experience."
	)
	raw = _chat(conf, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": "\n".join(lines)}])
	return clean_draft(raw, job_title, points, experience_level, conf)


def _chat(conf, messages):
	payload = {
		"model": conf.model,
		"messages": messages,
		"stream": False,
		"format": SCHEMA,
		# thinking models (qwen3) would spend minutes reasoning first
		"think": False,
		"options": {"temperature": 0.3},
	}
	url = f"{conf.url}/api/chat"
	try:
		response = requests.post(url, json=payload, timeout=conf.timeout)
		if response.status_code == 400 and "think" in response.text.lower():
			payload.pop("think")  # a model without a thinking switch
			response = requests.post(url, json=payload, timeout=conf.timeout)
	except requests.Timeout:
		raise AssistantError(
			_("The AI model did not finish within {0} seconds. Raise the time limit in Candidate Portal Settings.").format(
				conf.timeout
			)
		) from None
	except requests.RequestException:
		raise AssistantError(
			_("The AI server at {0} is not reachable. Is Ollama installed and running there?").format(conf.url)
		) from None
	if not response.ok:
		error = ""
		try:
			error = response.json().get("error") or ""
		except ValueError:
			pass
		if response.status_code == 404 and "not found" in error:
			raise AssistantError(
				_("The model {0} is not on the AI server. Download it there once: ollama pull {0}").format(conf.model)
			)
		raise AssistantError(_("The AI server answered with an error: {0}").format(error or response.status_code))
	content = (response.json().get("message") or {}).get("content") or ""
	return _parse_json(content)


def _parse_json(content):
	content = re.sub(r"<think>.*?</think>", "", content, flags=re.S)
	start, end = content.find("{"), content.rfind("}")
	try:
		data = json.loads(content[start : end + 1]) if start != -1 and end > start else None
	except ValueError:
		data = None
	if not isinstance(data, dict):
		raise AssistantError(_("The AI model did not give a usable answer. Please try again."))
	return data


# ---------------------------------------------------------------- cleaning


def _key(name):
	return re.sub(r"[^a-z0-9+#]", "", (name or "").lower())


def _skill_index():
	return {_key(name): name for name in frappe.get_all("Skill", pluck="name")}


def _clean_skill(text):
	text = re.sub(r"\s+", " ", str(text or "")).strip(" .,;:-*•")
	if not text or len(text) > 50 or len(text.split()) > 5:
		return None
	return text


def _lines(values, limit):
	out, seen = [], set()
	for value in values if isinstance(values, list) else []:
		text = re.sub(r"\s+", " ", str(value or "")).strip(" -*•")[:300]
		if text and text.lower() not in seen:
			seen.add(text.lower())
			out.append(text)
	return out[:limit]


def _skills(values, limit, taken):
	out = []
	for value in values if isinstance(values, list) else []:
		name = _clean_skill(value)
		if name and _key(name) not in taken:
			taken.add(_key(name))
			out.append(name)
	return out[:limit]


def _work_mode(text):
	for mode, pattern in WORK_MODE_WORDS:
		if re.search(pattern, text, re.I):
			return mode
	return None


def clean_draft(raw, job_title, points, experience_level, conf):
	hr_text = f"{job_title}\n{points or ''}"
	taken = set()
	must = _skills(raw.get("must_have_skills"), 12, taken)
	nice = _skills(raw.get("nice_to_have_skills"), 8, taken)
	index = _skill_index()
	skills = [
		{"skill": index.get(_key(name), name), "exists": _key(name) in index, "importance": importance}
		for names, importance in ((must, MUST), (nice, NICE))
		for name in names
	]

	years = YEARS.search(points or "")
	if years:
		min_experience = flt(years.group(1))
	else:
		min_experience = max(0, min(40, flt(raw.get("min_experience_years"))))
	level = experience_level or raw.get("experience_level")

	draft = frappe._dict(
		summary=re.sub(r"\s+", " ", str(raw.get("summary") or "")).strip()[:800],
		responsibilities=_lines(raw.get("responsibilities"), 10),
		requirements=_lines(raw.get("requirements"), 10),
		nice_to_have=_lines(raw.get("nice_to_have"), 6),
	)
	if not (draft.summary or draft.responsibilities or skills):
		raise AssistantError(_("The AI model gave an empty answer. Please try again."))
	return {
		"description": description_html(draft, conf.intro),
		"skills": skills,
		"experience_level": level if level in EXPERIENCE_LEVELS else None,
		"min_experience": min_experience,
		"work_mode": _work_mode(hr_text),
		"model": conf.model,
	}


def description_html(draft, intro=None):
	def para(text):
		return "<p>" + escape_html(text).replace("\n", "<br>") + "</p>"

	def block(title, items):
		if not items:
			return ""
		return f"<p><strong>{escape_html(title)}</strong></p><ul>" + "".join(
			f"<li>{escape_html(item)}</li>" for item in items
		) + "</ul>"

	parts = []
	if intro:
		parts.append(para(intro))
	if draft.summary:
		parts.append(f"<p><strong>{escape_html(_('About the role'))}</strong></p>" + para(draft.summary))
	parts.append(block(_("Responsibilities"), draft.responsibilities))
	parts.append(block(_("Requirements"), draft.requirements))
	parts.append(block(_("Nice to have"), draft.nice_to_have))
	return "".join(p for p in parts if p)
