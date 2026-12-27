"""JSON API for the React careers portal (route /careers).

Guests may list and read published job openings and register. Everything
else needs a signed-in candidate: a Website User with the Candidate role and
a Candidate Profile (see access.py). Each call works only on that
candidate's own profile, applications (Job Applicant with
custom_candidate_profile = the profile), interviews, feedback and offers.
Records are found through the profile, never through an id from the
browser alone.

Candidates hold no DocType permissions, so records are read with
frappe.get_all / frappe.get_doc after these checks and written with
ignore_permissions. The checks in this module are what decide visibility.
"""

import os
import re
from collections import Counter
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import (
	cint,
	flt,
	get_datetime,
	get_fullname,
	get_system_timezone,
	get_time,
	getdate,
	now_datetime,
	nowdate,
	strip_html_tags,
	validate_email_address,
)
from frappe.utils.html_utils import sanitize_html

from oerp_careers import ats, cv_parse
from oerp_careers import offer as offers
from oerp_careers.pipeline import ACCEPTED, AWAITING, RESCHEDULE
from oerp_careers.utils import (
	CANDIDATE_ROLE,
	PROFILE,
	brand_favicon,
	brand_logo,
	department_label,
	experience_years,
	is_candidate,
	profile_checklist,
	profile_completion,
	settings,
)

# ----------------------------------------------------------------- fields

PERSONAL_FIELDS = (
	"first_name",
	"last_name",
	"phone",
	"gender",
	"date_of_birth",
	"nationality",
	"current_city",
	"current_country",
	"address",
	"linkedin",
	"portfolio",
)
PROFESSIONAL_FIELDS = (
	"headline",
	"current_employer",
	"total_experience",
	"is_fresher",
	"notice_period_days",
	"salary_currency",
	"current_salary",
	"expected_salary",
	"summary",
)
ID_FIELDS = ("id_type", "id_number", "id_expiry")
JOINING_FIELDS = (
	"marital_status",
	"blood_group",
	"permanent_address",
	"pan_number",
	"emergency_contact_name",
	"emergency_contact_phone",
	"emergency_contact_relation",
	"bank_name",
	"bank_account_no",
	"ifsc_code",
	"iban",
)
REQUIRED_JOINING = (
	"permanent_address",
	"emergency_contact_name",
	"emergency_contact_phone",
	"bank_name",
	"bank_account_no",
)
SECTIONS = {"personal": PERSONAL_FIELDS, "professional": PROFESSIONAL_FIELDS, "id": ID_FIELDS}
# what the CV preview may fill (cv_parse): never gender, salary, ID or bank details
CV_FIELDS = {
	"personal": tuple(f for f in PERSONAL_FIELDS if f != "gender"),
	"professional": ("headline", "current_employer", "summary"),
}
TABLES = {
	"skills": ("skill", "level", "years"),
	"experience": ("company", "designation", "from_date", "to_date", "currently_working", "location", "description"),
	"education": ("qualification", "level", "institution", "specialisation", "year_of_passing", "score"),
}

OPENING_FIELDS = [
	"name",
	"job_title",
	"designation",
	"department",
	"location",
	"employment_type",
	"company",
	"status",
	"publish",
	"currency",
	"lower_range",
	"upper_range",
	"salary_per",
	"publish_salary_range",
	"publish_applications_received",
	"posted_on",
	"closes_on",
	"planned_vacancies",
	"description",
	"custom_work_mode",
	"custom_experience_level",
	"custom_min_experience",
]
APPLICANT_FIELDS = [
	"name",
	"job_title",
	"designation",
	"status",
	"custom_stage",
	"creation",
	"custom_shortlisted",
	"custom_shortlisted_on",
	"custom_selected",
	"custom_opening_title",
]
INTERVIEW_FIELDS = [
	"name",
	"job_applicant",
	"job_opening",
	"interview_round",
	"designation",
	"scheduled_on",
	"from_time",
	"to_time",
	"status",
	"docstatus",
	"average_rating",
	"custom_interview_mode",
	"custom_location",
	"custom_meeting_link",
	"custom_instructions",
	"custom_candidate_response",
	"custom_response_on",
	"custom_reschedule_reason",
	"custom_preferred_date",
	"custom_preferred_time",
	"custom_share_feedback",
	"custom_candidate_feedback",
	"custom_opening_title",
]
OFFER_FIELDS = [
	"name",
	"job_applicant",
	"designation",
	"company",
	"status",
	"docstatus",
	"offer_date",
	"custom_joining_date",
	"custom_valid_till",
	"custom_ctc",
	"custom_department",
	"custom_branch",
	"custom_employment_type",
	"custom_responded_on",
	"custom_candidate_remarks",
	"custom_documents_submitted",
	"custom_employee",
]

NEXT_STEP = {
	"Applied": "HR is reviewing your application.",
	"Shortlisted": "You are shortlisted. HR will schedule your interview.",
	"Interview": "Check your interview schedule and respond to each slot.",
	"Selected": "You have been selected. Your offer letter is being prepared.",
	"Offer Sent": "An offer letter is waiting for your response.",
	"Offer Accepted": "Complete your joining formalities.",
	"Hired": "Welcome aboard! HR will contact you before your joining date.",
	"Offer Declined": "You declined this offer.",
	"Not Selected": "Not taken forward this time. Thank you for applying.",
	"On Hold": "Your application is on hold. HR will get back to you.",
}
CLOSED_STAGES = ("Hired", "Offer Declined", "Not Selected")

UPLOAD_RULES = {
	"resume": ({"pdf", "docx"}, "resume"),
	"id_proof": ({"pdf", "jpg", "jpeg", "png"}, "id_proof"),
	"photo": ({"jpg", "jpeg", "png", "webp"}, "photo"),
	"document": ({"pdf", "jpg", "jpeg", "png", "doc", "docx"}, None),
}
MAGIC = {
	"pdf": (b"%PDF",),
	"png": (b"\x89PNG",),
	"jpg": (b"\xff\xd8\xff",),
	"jpeg": (b"\xff\xd8\xff",),
	"webp": (b"RIFF",),
	"docx": (b"PK\x03\x04",),
	"doc": (b"\xd0\xcf\x11\xe0",),
}
INLINE_TYPES = {"pdf", "png", "jpg", "jpeg", "webp"}


# ---------------------------------------------------------------- helpers


def _dt(value):
	return str(value) if value not in (None, "") else None


def _hm(value):
	"""'10:00' from a Time value (timedelta or string)."""
	if value in (None, ""):
		return None
	return get_time(value).strftime("%H:%M")


def _clean(value):
	if isinstance(value, str):
		value = value.strip()
		return value or None
	return value


def _summary(html, length=220):
	# headings ("About the role") are not part of the summary; block ends become spaces
	# so "...role.</p><p>Next" does not run together
	html = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", " ", html or "", flags=re.S | re.I)
	html = re.sub(r"</(p|li|div|ul|ol|tr|td|th)>|<br\s*/?>", " ", html, flags=re.I)
	text = re.sub(r"\s+", " ", strip_html_tags(html)).strip()
	return text if len(text) <= length else text[:length].rsplit(" ", 1)[0] + "..."


def _profile():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please sign in to continue."), frappe.AuthenticationError)
	name = frappe.db.get_value(PROFILE, {"user": user})
	if not name or not is_candidate(user):
		frappe.throw(_("This account is not a candidate account."), frappe.PermissionError)
	return frappe.get_doc(PROFILE, name)


def _profile_or_none():
	user = frappe.session.user
	if user == "Guest" or not is_candidate(user):
		return None
	name = frappe.db.get_value(PROFILE, {"user": user})
	return frappe.get_doc(PROFILE, name) if name else None


def _applicant_names(profile):
	return frappe.get_all("Job Applicant", filters={"custom_candidate_profile": profile.name}, pluck="name")


def _my_applicant(profile, name):
	if not name or name not in _applicant_names(profile):
		frappe.throw(_("This application was not found."), frappe.DoesNotExistError)
	return frappe.get_doc("Job Applicant", name)


def _file_ref(file_url, doctype, docname):
	"""{name, url, size} of a file attached to doctype/docname, served by file()."""
	if not file_url:
		return None
	row = frappe.db.get_value(
		"File",
		{"file_url": file_url, "attached_to_doctype": doctype, "attached_to_name": docname},
		["name", "file_name", "file_size"],
		as_dict=True,
	)
	if not row:
		return {"name": file_url.rsplit("/", 1)[-1], "url": None, "size": None}
	return {
		"name": row.file_name or file_url.rsplit("/", 1)[-1],
		"url": f"/api/method/oerp_careers.api.file?fid={row.name}",
		"size": row.file_size,
		"fid": row.name,
	}


def _company():
	return frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")


# ---------------------------------------------------------------- session


SOCIAL_LINKS = (
	("linkedin_url", "LinkedIn"),
	("facebook_url", "Facebook"),
	("instagram_url", "Instagram"),
	("x_url", "X"),
	("youtube_url", "YouTube"),
)


def _web_link(url):
	"""A footer link as entered in the settings, only if it is a web address."""
	url = (url or "").strip()
	return url if url.lower().startswith(("http://", "https://")) else None


def _footer(s):
	"""Portal footer from Candidate Portal Settings (Portal Footer); empty parts are left out."""
	return {
		"text": (s.footer_text or "").strip().replace("{year}", str(getdate().year)) or None,
		"address": (s.footer_address or "").strip() or None,
		"email": (s.footer_email or "").strip() or None,
		"phone": (s.footer_phone or "").strip() or None,
		"website": _web_link(s.footer_website),
		"privacy_url": _web_link(s.privacy_policy_url),
		"social": [
			{"label": label, "url": url}
			for fieldname, label in SOCIAL_LINKS
			if (url := _web_link(s.get(fieldname)))
		],
	}


def session_payload():
	"""Boot data for www/careers.py."""
	user = frappe.session.user
	guest = user == "Guest"
	s = settings()
	profile = None if guest else frappe.db.get_value(PROFILE, {"user": user}, ["name", "photo"], as_dict=True)
	company = _company()
	company_name = frappe.get_cached_value("Company", company, "company_name") if company else None
	portal_title = s.portal_title or _("Careers")
	return {
		"user": user,
		"full_name": None if guest else get_fullname(user),
		"email": None if guest else user,
		"is_candidate": bool(profile) and is_candidate(user),
		"profile": profile.name if profile else None,
		"photo": (_file_ref(profile.photo, PROFILE, profile.name) or {}).get("url") if profile and profile.photo else None,
		"portal_title": portal_title,
		"tagline": s.tagline,
		"allow_registration": cint(s.allow_registration),
		"registration_note": s.registration_note,
		"max_file_size_mb": cint(s.max_file_size_mb) or 5,
		"cv_autofill": cint(s.cv_autofill_enabled),
		# a camera scan is a picture-only PDF: offered only when OCR can read it
		"cv_scan": 1 if ats.ocr_available() else 0,
		"company": company,
		"company_name": company_name,
		"currency": frappe.get_cached_value("Company", company, "default_currency") if company else None,
		"currency_symbols": {
			row.name: row.symbol for row in frappe.get_all("Currency", filters={"enabled": 1}, fields=["name", "symbol"])
		},
		"date_format": frappe.db.get_default("date_format") or "dd-mm-yyyy",
		"time_format": frappe.db.get_default("time_format") or "HH:mm:ss",
		"number_format": frappe.db.get_default("number_format") or "#,###.##",
		"now": str(now_datetime()),
		"system_timezone": get_system_timezone(),
		"logo": brand_logo(),
		"logo_height": cint(s.logo_height) or 36,
		"brand_color": s.brand_color or None,
		"banner_image": s.banner_image or None,
		"footer": _footer(s),
		"favicon": brand_favicon(),
		"app_title": f"{portal_title} | {company_name}" if company_name else portal_title,
		"is_system_user": not guest and frappe.get_cached_value("User", user, "user_type") == "System User",
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def register(full_name, email, password, phone=None, consent=None):
	"""Create a candidate account (Website User + Candidate Profile) and sign in."""
	if frappe.session.user != "Guest":
		frappe.throw(_("You are already signed in."))
	if not cint(settings().allow_registration):
		frappe.throw(_("Registration is closed. Please contact the HR team."), frappe.PermissionError)
	if str(consent).strip().lower() not in ("1", "true"):
		frappe.throw(_("Please confirm the consent statement."))

	email = (email or "").strip().lower()
	if not validate_email_address(email):
		frappe.throw(_("Enter a valid email address."))
	full_name = re.sub(r"\s+", " ", strip_html_tags(full_name or "")).strip()
	if not full_name:
		frappe.throw(_("Enter your full name."))
	if len(password or "") < 8:
		frappe.throw(_("Use a password of at least 8 characters."))
	if frappe.db.exists("User", email):
		frappe.throw(_("An account with this email already exists. Please sign in instead."))

	first_name, _sep, last_name = full_name.partition(" ")
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": first_name,
			"last_name": last_name or None,
			"user_type": "Website User",
			"send_welcome_email": 0,
			"enabled": 1,
			"new_password": password,
			"roles": [{"role": CANDIDATE_ROLE}],
		}
	)
	user.flags.ignore_permissions = True
	user.insert()

	frappe.get_doc(
		{
			"doctype": PROFILE,
			"user": email,
			"first_name": first_name,
			"last_name": last_name or None,
			"phone": _clean(phone),
		}
	).insert(ignore_permissions=True)

	frappe.local.login_manager.login_as(email)
	return {"user": email}


# --------------------------------------------------------------- openings


def _open_openings():
	rows = frappe.get_all(
		"Job Opening", filters={"publish": 1, "status": "Open"}, fields=OPENING_FIELDS, order_by="posted_on desc"
	)
	today = getdate(nowdate())
	return [row for row in rows if not row.closes_on or getdate(row.closes_on) >= today]


def _skills_map(names):
	skills = {}
	if not names:
		return skills
	for row in frappe.get_all(
		"Job Opening Skill",
		filters={"parent": ["in", names], "parenttype": "Job Opening"},
		fields=["parent", "skill", "importance"],
		order_by="idx asc",
	):
		skills.setdefault(row.parent, []).append({"skill": row.skill, "importance": row.importance or "Must Have"})
	return skills


def _applied_map(profile):
	if not profile:
		return {}
	return {
		row.job_title: {"name": row.name, "stage": row.custom_stage or "Applied"}
		for row in frappe.get_all(
			"Job Applicant",
			filters={"custom_candidate_profile": profile.name},
			fields=["name", "job_title", "custom_stage"],
		)
	}


def _match_text(profile):
	if not profile:
		return None
	return "\n".join([ats.profile_text(profile), profile.resume_text or ""])


def _opening_card(row, skills, applied, text):
	salary = None
	if cint(row.publish_salary_range) and (flt(row.lower_range) or flt(row.upper_range)):
		salary = {
			"currency": row.currency,
			"lower": flt(row.lower_range),
			"upper": flt(row.upper_range),
			"per": row.salary_per or "Month",
		}
	match = None
	if text is not None:
		match, _matched, _missing = ats.skill_match(row.name, text)
	return {
		"name": row.name,
		"job_title": row.job_title,
		"designation": row.designation,
		"department": department_label(row.department),
		"location": row.location,
		"employment_type": row.employment_type,
		"work_mode": row.custom_work_mode,
		"experience_level": row.custom_experience_level,
		"min_experience": flt(row.custom_min_experience),
		"salary": salary,
		"posted_on": _dt(row.posted_on),
		"closes_on": _dt(row.closes_on),
		"summary": _summary(row.description),
		"skills": skills.get(row.name, []),
		"vacancies": cint(row.planned_vacancies) or None,
		"company": row.company,
		"application": applied.get(row.name),
		"match": match,
	}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_openings(search=None, department=None, location=None, employment_type=None, work_mode=None):
	rows = _open_openings()
	facets = {
		"departments": sorted({department_label(r.department) for r in rows if r.department}),
		"locations": sorted({r.location for r in rows if r.location}),
		"employment_types": sorted({r.employment_type for r in rows if r.employment_type}),
		"work_modes": sorted({r.custom_work_mode for r in rows if r.custom_work_mode}),
	}
	words = [w for w in re.split(r"\s+", (search or "").lower()) if w]

	def keep(row):
		if department and department_label(row.department) != department:
			return False
		if location and row.location != location:
			return False
		if employment_type and row.employment_type != employment_type:
			return False
		if work_mode and row.custom_work_mode != work_mode:
			return False
		if words:
			haystack = " ".join(
				str(v or "")
				for v in (row.job_title, row.designation, department_label(row.department), row.location, strip_html_tags(row.description or ""))
			).lower()
			return all(w in haystack for w in words)
		return True

	shown = [row for row in rows if keep(row)]
	profile = _profile_or_none()
	skills = _skills_map([row.name for row in shown])
	applied, text = _applied_map(profile), _match_text(profile)
	return {
		"openings": [_opening_card(row, skills, applied, text) for row in shown],
		"facets": facets,
		"total": len(rows),
	}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_opening(name):
	profile = _profile_or_none()
	applied = _applied_map(profile)
	row = frappe.db.get_value("Job Opening", name, OPENING_FIELDS, as_dict=True) if name else None
	is_open = bool(
		row
		and cint(row.publish)
		and row.status == "Open"
		and (not row.closes_on or getdate(row.closes_on) >= getdate(nowdate()))
	)
	if not row or (not is_open and name not in applied):
		frappe.throw(_("This job opening is not available."), frappe.DoesNotExistError)

	text = _match_text(profile)
	card = _opening_card(row, _skills_map([name]), applied, text)
	card.update(
		{
			"description": sanitize_html(row.description or ""),
			"is_open": is_open,
			"company_name": frappe.get_cached_value("Company", row.company, "company_name") if row.company else None,
			"applications_received": frappe.db.count("Job Applicant", {"job_title": name})
			if cint(row.publish_applications_received)
			else None,
		}
	)
	if profile:
		missing = [item for item in profile_checklist(profile) if not item["done"]]
		_share, matched, missing_skills = ats.skill_match(name, text or "")
		card.update(
			{
				"missing": missing,
				"can_apply": is_open and not card["application"] and not missing,
				"matched_skills": matched,
				"missing_skills": missing_skills,
				"profile_defaults": {
					"expected_salary": flt(profile.expected_salary) or None,
					"notice_period_days": profile.notice_period_days,
					"salary_currency": profile.salary_currency or row.currency,
					"resume": _file_ref(profile.resume, PROFILE, profile.name),
					"id_type": profile.id_type,
					"id_number": profile.id_number,
					"phone": profile.phone,
					"total_experience": experience_years(profile),
				},
			}
		)
	return card


@frappe.whitelist(allow_guest=True, methods=["GET"])
def resolve_job_route(route):
	"""Job Opening name for an HRMS website route (jobs/<company>/<title>)."""
	route = (route or "").strip("/")
	for candidate in (route, f"jobs/{route}"):
		name = frappe.db.get_value("Job Opening", {"route": candidate, "publish": 1}, "name")
		if name:
			return name
	return None


# ---------------------------------------------------------------- profile


def _select_options(doctype, field):
	return [o for o in (frappe.get_meta(doctype).get_field(field).options or "").split("\n") if o]


@frappe.whitelist(methods=["GET"])
def get_form_options():
	"""Choices for the profile forms."""
	_profile()
	return {
		"genders": frappe.get_all("Gender", pluck="name", order_by="name asc"),
		"countries": frappe.get_all("Country", pluck="name", order_by="name asc"),
		"currencies": frappe.get_all("Currency", filters={"enabled": 1}, pluck="name", order_by="name asc"),
		"skills": frappe.get_all("Skill", pluck="name", order_by="name asc"),
		"id_types": _select_options(PROFILE, "id_type"),
		"education_levels": _select_options("Candidate Education", "level"),
		"skill_levels": _select_options("Candidate Skill", "level"),
		"marital_status": _select_options(PROFILE, "marital_status"),
		"blood_groups": _select_options(PROFILE, "blood_group"),
	}


def _profile_payload(profile):
	data = {field: profile.get(field) for field in PERSONAL_FIELDS + PROFESSIONAL_FIELDS + ID_FIELDS + JOINING_FIELDS}
	for field in ("date_of_birth", "id_expiry"):
		data[field] = _dt(data[field])
	data.update(
		{
			"name": profile.name,
			"email": profile.email,
			"full_name": profile.full_name,
			"completion": profile_completion(profile),
			"checklist": profile_checklist(profile),
			"years": experience_years(profile),
			"resume": _file_ref(profile.resume, PROFILE, profile.name),
			"resume_updated_on": _dt(profile.resume_updated_on),
			"id_proof": _file_ref(profile.id_proof, PROFILE, profile.name),
			"photo": _file_ref(profile.photo, PROFILE, profile.name),
			"skills": [{f: row.get(f) for f in TABLES["skills"]} for row in profile.skills],
			"experience": [
				{**{f: row.get(f) for f in TABLES["experience"]}, "from_date": _dt(row.from_date), "to_date": _dt(row.to_date)}
				for row in profile.experience
			],
			"education": [{f: row.get(f) for f in TABLES["education"]} for row in profile.education],
			"documents": [
				{
					"name": row.name,
					"document_type": row.document_type,
					"job_offer": row.job_offer,
					"status": row.status,
					"uploaded_on": _dt(row.uploaded_on),
					"remarks": row.remarks,
					"file": _file_ref(row.file, PROFILE, profile.name),
				}
				for row in profile.documents
			],
		}
	)
	return data


@frappe.whitelist(methods=["GET"])
def get_profile():
	return _profile_payload(_profile())


@frappe.whitelist(methods=["POST"])
def save_profile(section, data):
	profile = _profile()
	data = frappe.parse_json(data) if isinstance(data, str) else (data or {})
	if section in SECTIONS:
		for field in SECTIONS[section]:
			if field in data:
				profile.set(field, _clean(data.get(field)))
	elif section in TABLES:
		rows = data.get("rows") if isinstance(data, dict) else data
		if not isinstance(rows, list):
			frappe.throw(_("Nothing to save."))
		profile.set(section, [])
		for row in rows[:50]:
			if isinstance(row, dict):
				profile.append(section, {field: _clean(row.get(field)) for field in TABLES[section]})
	else:
		frappe.throw(_("Unknown profile section."))
	profile.save(ignore_permissions=True)

	# keep the account name in step with the profile
	if section == "personal":
		frappe.db.set_value(
			"User", profile.user, {"first_name": profile.first_name, "last_name": profile.last_name}, update_modified=False
		)
	return _profile_payload(profile)


def _read_upload(kind):
	allowed, _field = UPLOAD_RULES[kind]
	upload = frappe.request.files.get("file") if getattr(frappe, "request", None) and frappe.request.files else None
	if not upload or not upload.filename:
		frappe.throw(_("Choose a file to upload."))
	filename = re.sub(r"[^\w.\- ]+", "_", os.path.basename(upload.filename)).strip(" ._") or "upload"
	ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
	if ext not in allowed:
		frappe.throw(_("Allowed file types: {0}").format(", ".join(sorted(t.upper() for t in allowed))))
	limit_mb = cint(settings().max_file_size_mb) or 5
	content = upload.stream.read(limit_mb * 1024 * 1024 + 1)
	if len(content) > limit_mb * 1024 * 1024:
		frappe.throw(_("The file is larger than {0} MB.").format(limit_mb))
	if not content or not content.startswith(MAGIC[ext]):
		frappe.throw(_("This file does not look like a valid {0} file.").format(ext.upper()))
	return filename[-120:], content


@frappe.whitelist(methods=["POST"])
def upload(kind, document_type=None, job_offer=None):
	"""Upload the CV, ID proof, photo or an onboarding document (multipart field 'file')."""
	profile = _profile()
	if kind not in UPLOAD_RULES:
		frappe.throw(_("Unknown upload."))

	if kind == "document":
		offer_doc = _my_offer(profile, job_offer)
		if offer_doc.status != "Accepted" or cint(offer_doc.custom_documents_submitted):
			frappe.throw(_("Documents can be uploaded after accepting an offer, until you submit them."))
		required = {row.document_type for row in settings().onboarding_documents}
		if document_type not in required:
			frappe.throw(_("Unknown document type."))

	filename, content = _read_upload(kind)
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": filename,
			"content": content,
			"is_private": 1,
			"attached_to_doctype": PROFILE,
			"attached_to_name": profile.name,
			"attached_to_field": UPLOAD_RULES[kind][1],
		}
	)
	file_doc.insert(ignore_permissions=True)

	if kind == "document":
		row = next(
			(r for r in profile.documents if r.document_type == document_type and r.job_offer == job_offer), None
		)
		if not row:
			row = profile.append("documents", {"document_type": document_type, "job_offer": job_offer})
		row.file = file_doc.file_url
		row.uploaded_on = now_datetime()
		row.status = "Pending Review"
		row.remarks = None
	else:
		profile.set(UPLOAD_RULES[kind][1], file_doc.file_url)
		if kind == "resume":
			profile.resume_updated_on = now_datetime()
	profile.save(ignore_permissions=True)
	return _profile_payload(profile)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def parse_cv():
	"""The details read from the candidate's CV (cv_parse), for the preview
	shown after an upload. Nothing is saved: see apply_cv_draft."""
	profile = _profile()
	if not cint(settings().cv_autofill_enabled):
		frappe.throw(_("Filling the profile from the CV is switched off."))
	if not profile.resume:
		frappe.throw(_("Upload your CV first."))
	return cv_parse.draft_for(profile)


def _row_key(section, row):
	"""Rows the profile already has are not added twice."""
	if section == "skills":  # as the preview (CvPreview skillKey): C, C++ and C# stay apart
		return re.sub(r"[^a-z0-9+#]", "", (row.get("skill") or "").lower())
	if section == "experience":
		return ((row.get("company") or "").strip().lower(), str(row.get("from_date") or "")[:7])
	return re.sub(r"\W", "", (row.get("qualification") or "").lower())


@frappe.whitelist(methods=["POST"])
def apply_cv_draft(data):
	"""Save what the candidate kept in the CV preview, in one save. Fields are
	only set, never cleared; rows are added to the ones already there."""
	profile = _profile()
	if not cint(settings().cv_autofill_enabled):
		frappe.throw(_("Filling the profile from the CV is switched off."))
	data = frappe.parse_json(data) if isinstance(data, str) else (data or {})
	if not isinstance(data, dict):
		frappe.throw(_("Nothing to save."))

	for section, fields in CV_FIELDS.items():
		values = data.get(section)
		if isinstance(values, dict):
			for field in fields:
				value = _clean(values.get(field))
				if value not in (None, ""):
					profile.set(field, value)

	for section, fields in TABLES.items():
		rows = data.get(section)
		if not isinstance(rows, list):
			continue
		have = {_row_key(section, row) for row in profile.get(section)}
		for row in rows:
			if not isinstance(row, dict) or len(profile.get(section)) >= 50:
				continue
			values = {field: _clean(row.get(field)) for field in fields}
			if _row_key(section, values) in have:
				continue
			have.add(_row_key(section, values))
			profile.append(section, values)

	profile.save(ignore_permissions=True)
	if isinstance(data.get("personal"), dict):  # keep the account name in step, as save_profile does
		frappe.db.set_value(
			"User", profile.user, {"first_name": profile.first_name, "last_name": profile.last_name}, update_modified=False
		)
	return _profile_payload(profile)


@frappe.whitelist(methods=["POST"])
def remove_document(row):
	profile = _profile()
	target = next((r for r in profile.documents if r.name == row), None)
	if not target:
		frappe.throw(_("Document not found."), frappe.DoesNotExistError)
	if target.job_offer and cint(frappe.db.get_value("Job Offer", target.job_offer, "custom_documents_submitted")):
		frappe.throw(_("Submitted documents cannot be removed. Please contact HR."))
	profile.remove(target)
	profile.save(ignore_permissions=True)
	return _profile_payload(profile)


@frappe.whitelist(methods=["GET"])
def file(fid, inline=0):
	"""A file of the candidate's own profile or applications."""
	profile = _profile()
	row = frappe.db.get_value(
		"File",
		fid,
		["name", "file_url", "file_name", "attached_to_doctype", "attached_to_name", "is_folder"],
		as_dict=True,
	)
	if not row or row.is_folder:
		frappe.throw(_("File not found."), frappe.DoesNotExistError)
	mine = (row.attached_to_doctype == PROFILE and row.attached_to_name == profile.name) or (
		row.attached_to_doctype == "Job Applicant" and row.attached_to_name in _applicant_names(profile)
	)
	if not mine:
		frappe.throw(_("You cannot open this file."), frappe.PermissionError)
	filename = row.file_name or row.file_url.rsplit("/", 1)[-1]
	frappe.local.response.filename = filename
	frappe.local.response.filecontent = frappe.get_doc("File", row.name).get_content()
	frappe.local.response.type = "download"
	ext = filename.rsplit(".", 1)[-1].lower()
	if cint(inline) and ext in INLINE_TYPES:
		frappe.local.response.display_content_as = "inline"


# ------------------------------------------------------------ applications


def _opening_map(names):
	if not names:
		return {}
	return {
		row.name: row
		for row in frappe.get_all(
			"Job Opening",
			filters={"name": ["in", list(names)]},
			fields=["name", "job_title", "department", "location", "employment_type", "custom_work_mode"],
		)
	}


def _application_row(app, openings):
	opening = openings.get(app.job_title) or frappe._dict()
	stage = app.custom_stage or "Applied"
	return {
		"name": app.name,
		"opening": app.job_title,
		"job_title": opening.job_title or app.custom_opening_title or app.designation,
		"designation": app.designation,
		"department": department_label(opening.department),
		"location": opening.location,
		"employment_type": opening.employment_type,
		"work_mode": opening.custom_work_mode,
		"applied_on": _dt(app.creation),
		"stage": stage,
		"next_step": _(NEXT_STEP.get(stage, "")),
	}


def _applications(profile):
	names = _applicant_names(profile)
	if not names:
		return [], {}
	apps = frappe.get_all(
		"Job Applicant", filters={"name": ["in", names]}, fields=APPLICANT_FIELDS, order_by="creation desc"
	)
	return apps, _opening_map({app.job_title for app in apps if app.job_title})


@frappe.whitelist(methods=["GET"])
def get_applications():
	profile = _profile()
	apps, openings = _applications(profile)
	rows = [_application_row(app, openings) for app in apps]
	return {"applications": rows, "stages": Counter(row["stage"] for row in rows)}


def _timeline(app, interviews, offer_row, employee):
	stage = app.custom_stage or "Applied"
	labels = [_("Applied"), _("Shortlisted"), _("Interview"), _("Selected"), _("Offer"), _("Joined")]
	reached = {
		"Applied": 0,
		"Shortlisted": 1,
		"Interview": 1,
		"Selected": 3,
		"Offer Sent": 3,
		"Offer Accepted": 4,
		"Hired": 5,
		"Offer Declined": 3,
	}
	stopped = stage in ("Not Selected", "On Hold")
	if stopped:
		reached_at = 2 if any(i["status"] in ("Cleared",) for i in interviews) else (1 if interviews or cint(app.custom_shortlisted) else 0)
	else:
		reached_at = reached.get(stage, 0)
	if stage == "Interview" and interviews and all(i["status"] == "Cleared" for i in interviews):
		reached_at = 2

	first_interview = min((i["date"] for i in interviews if i["date"]), default=None)
	shortlisted = _dt(app.custom_shortlisted_on)
	# being interviewed means being shortlisted: if HR ticked Shortlisted only afterwards,
	# show the interview date so the steps never run backwards
	if shortlisted and first_interview and shortlisted[:10] > first_interview[:10]:
		shortlisted = first_interview
	joining = employee.date_of_joining if employee else None
	if joining and getdate(joining) > getdate(nowdate()):
		labels[5] = _("Joining")
	dates = [
		_dt(app.creation),
		shortlisted,
		first_interview,
		None,
		_dt(offer_row.offer_date) if offer_row else None,
		_dt(joining),
	]
	steps = []
	for index, label in enumerate(labels):
		if index <= reached_at:
			state = "done"
		elif index == reached_at + 1:
			if stage == "Offer Declined" or stage == "Not Selected":
				state = "failed"
			elif stage == "On Hold":
				state = "hold"
			else:
				state = "current"
		else:
			state = "upcoming"
		steps.append({"label": label, "state": state, "date": dates[index] if state != "upcoming" else None})
	return steps


@frappe.whitelist(methods=["GET"])
def get_application(name):
	profile = _profile()
	app = _my_applicant(profile, name)
	openings = _opening_map({app.job_title} if app.job_title else set())
	row = _application_row(app, openings)
	interviews = _interviews_for([app.name])
	offer_rows = frappe.get_all(
		"Job Offer",
		filters={"job_applicant": app.name, "docstatus": 1},
		fields=OFFER_FIELDS,
		order_by="creation desc",
		limit=1,
	)
	offer_row = offer_rows[0] if offer_rows else None
	employee = frappe.db.get_value("Employee", {"job_applicant": app.name}, ["name", "date_of_joining"], as_dict=True)
	row.update(
		{
			"cover_letter": app.cover_letter,
			"resume": _file_ref(app.resume_attachment, "Job Applicant", app.name)
			or _file_ref(app.resume_attachment, PROFILE, profile.name),
			"expected_salary": flt(app.upper_range) or None,
			"currency": app.currency,
			"notice_period_days": app.get("custom_notice_period"),
			"interviews": interviews,
			"offer": _offer_payload(frappe.get_doc("Job Offer", offer_row.name), profile) if offer_row else None,
			"timeline": _timeline(app, interviews, offer_row, employee),
			"opening_open": bool(app.job_title)
			and frappe.db.get_value("Job Opening", app.job_title, "status") == "Open",
		}
	)
	return row


@frappe.whitelist(methods=["POST"])
def apply(opening, cover_letter=None, expected_salary=None, notice_period_days=None):
	"""Apply to a published opening with the profile's details and CV."""
	profile = _profile()
	row = frappe.db.get_value("Job Opening", opening, OPENING_FIELDS, as_dict=True) if opening else None
	if (
		not row
		or not cint(row.publish)
		or row.status != "Open"
		or (row.closes_on and getdate(row.closes_on) < getdate(nowdate()))
	):
		frappe.throw(_("This job opening is no longer accepting applications."))
	missing = [item["label"] for item in profile_checklist(profile) if not item["done"]]
	if missing:
		frappe.throw(_("Complete your profile before applying: {0}").format(", ".join(missing)))
	if frappe.db.exists("Job Applicant", {"custom_candidate_profile": profile.name, "job_title": opening}):
		frappe.throw(_("You have already applied for this job."))

	expected = flt(expected_salary) if expected_salary not in (None, "") else flt(profile.expected_salary)
	notice = cint(notice_period_days) if notice_period_days not in (None, "") else cint(profile.notice_period_days)
	if expected < 0 or notice < 0 or notice > 365:
		frappe.throw(_("Check the expected salary and notice period."))
	changed = False
	if expected and expected != flt(profile.expected_salary):
		profile.expected_salary, changed = expected, True
	if notice != cint(profile.notice_period_days):
		profile.notice_period_days, changed = notice, True
	if changed:
		profile.save(ignore_permissions=True)

	source = "Website Listing" if frappe.db.exists("Job Applicant Source", "Website Listing") else None
	applicant = frappe.get_doc(
		{
			"doctype": "Job Applicant",
			"applicant_name": profile.full_name,
			"email_id": profile.email,
			"phone_number": profile.phone,
			"country": profile.current_country or profile.nationality,
			"job_title": opening,
			"designation": row.designation,
			"status": "Open",
			"source": source,
			"cover_letter": (cover_letter or "").strip()[:5000] or None,
			"resume_attachment": profile.resume,
			"currency": profile.salary_currency or row.currency,
			"lower_range": expected or None,
			"upper_range": expected or None,
			"custom_candidate_profile": profile.name,
			"custom_total_experience": experience_years(profile),
			"custom_notice_period": notice,
			"custom_current_location": ", ".join(p for p in (profile.current_city, profile.current_country) if p),
			"custom_id_type": profile.id_type,
			"custom_id_number": profile.id_number,
		}
	)
	applicant.insert(ignore_permissions=True)
	return {"name": applicant.name, "stage": applicant.custom_stage}


# -------------------------------------------------------------- interviews


def _interview_status(row):
	if row.docstatus == 2 or row.status == "Cancelled":
		return "Cancelled"
	return {"Pending": "Scheduled", "Under Review": "Under Review", "Cleared": "Cleared", "Rejected": "Not Cleared"}.get(
		row.status, row.status
	)


def _start(row):
	if not row.scheduled_on:
		return None
	return datetime.combine(getdate(row.scheduled_on), get_time(row.from_time or "00:00:00"))


def _interviews_for(applicants):
	if not applicants:
		return []
	rows = frappe.get_all(
		"Interview",
		filters={"job_applicant": ["in", applicants]},
		fields=INTERVIEW_FIELDS,
		order_by="scheduled_on desc, from_time desc",
	)
	if not rows:
		return []
	rounds = {
		r.name: r.interview_type
		for r in frappe.get_all(
			"Interview Round", filters={"name": ["in", list({r.interview_round for r in rows})]}, fields=["name", "interview_type"]
		)
	}
	panel = Counter(
		frappe.get_all("Interview Detail", filters={"parent": ["in", [r.name for r in rows]], "parenttype": "Interview"}, pluck="parent")
	)
	now = now_datetime()
	out = []
	for row in rows:
		start = _start(row)
		status = _interview_status(row)
		active = row.docstatus == 0 and row.status == "Pending"
		out.append(
			{
				"name": row.name,
				"application": row.job_applicant,
				"opening": row.job_opening,
				"job_title": row.custom_opening_title or row.designation,
				"round": row.interview_round,
				"round_type": rounds.get(row.interview_round),
				"date": _dt(row.scheduled_on),
				"from_time": _hm(row.from_time),
				"to_time": _hm(row.to_time),
				"status": status,
				"mode": row.custom_interview_mode,
				"location": row.custom_location,
				"meeting_link": row.custom_meeting_link if re.match(r"^https?://", row.custom_meeting_link or "") else None,
				"instructions": row.custom_instructions,
				"response": row.custom_candidate_response or AWAITING,
				"responded_on": _dt(row.custom_response_on),
				"reschedule_reason": row.custom_reschedule_reason,
				"preferred_date": _dt(row.custom_preferred_date),
				"preferred_time": _hm(row.custom_preferred_time),
				"panel_size": panel.get(row.name, 0),
				"upcoming": bool(active and start and start >= now),
				"can_respond": bool(active and start and start > now),
				"shared": cint(row.custom_share_feedback),
				"_row": row,
			}
		)
	return [{k: v for k, v in item.items() if k != "_row"} for item in out]


@frappe.whitelist(methods=["GET"])
def get_interviews():
	profile = _profile()
	items = _interviews_for(_applicant_names(profile))
	upcoming = sorted([i for i in items if i["upcoming"]], key=lambda i: (i["date"], i["from_time"] or ""))
	past = [i for i in items if not i["upcoming"]]
	return {"upcoming": upcoming, "past": past}


@frappe.whitelist(methods=["POST"])
def respond_interview(name, action, reason=None, preferred_date=None, preferred_time=None):
	"""Accept the interview slot or ask HR for another time."""
	profile = _profile()
	doc = frappe.get_doc("Interview", name) if name and frappe.db.exists("Interview", name) else None
	if not doc or doc.job_applicant not in _applicant_names(profile):
		frappe.throw(_("Interview not found."), frappe.DoesNotExistError)
	if doc.docstatus != 0 or doc.status != "Pending":
		frappe.throw(_("This interview can no longer be changed. Please contact HR."))
	start = _start(doc)
	if not start or start <= now_datetime():
		frappe.throw(_("This interview has already started."))

	if action == "accept":
		doc.custom_candidate_response = ACCEPTED
		doc.custom_reschedule_reason = None
		doc.custom_preferred_date = None
		doc.custom_preferred_time = None
	elif action == "reschedule":
		reason = re.sub(r"\s+", " ", strip_html_tags(reason or "")).strip()
		if len(reason) < 5:
			frappe.throw(_("Tell HR why you need another time."))
		if preferred_date and getdate(preferred_date) < getdate(nowdate()):
			frappe.throw(_("The preferred date cannot be in the past."))
		doc.custom_candidate_response = RESCHEDULE
		doc.custom_reschedule_reason = reason[:1000]
		doc.custom_preferred_date = preferred_date or None
		doc.custom_preferred_time = preferred_time or None
	else:
		frappe.throw(_("Unknown action."))
	doc.custom_response_on = now_datetime()
	doc.flags.ignore_permissions = True
	doc.save()
	return next(i for i in _interviews_for([doc.job_applicant]) if i["name"] == doc.name)


# ---------------------------------------------------------------- feedback


@frappe.whitelist(methods=["GET"])
def get_feedback():
	"""Interview results. Ratings, skill scores and interviewer comments only
	when HR ticked "Share feedback with candidate" on the interview;
	interviewers are never named."""
	from hrms.hr.doctype.interview.interview import get_skill_wise_average_rating

	profile = _profile()
	items = []
	for interview in _interviews_for(_applicant_names(profile)):
		if interview["status"] not in ("Under Review", "Cleared", "Not Cleared") and not interview["shared"]:
			continue
		entry = dict(interview)
		if interview["shared"]:
			values = frappe.db.get_value(
				"Interview", interview["name"], ["average_rating", "custom_candidate_feedback"], as_dict=True
			)
			entry["feedback"] = values.custom_candidate_feedback
			entry["rating"] = round(flt(values.average_rating) * 5, 1) if values.average_rating else None
			entry["skills"] = [
				{"skill": row.skill, "rating": round(flt(row.rating) * 5, 1)}
				for row in get_skill_wise_average_rating(interview["name"])
			]
			entry["comments"] = [
				{
					"label": _("Interviewer {0}").format(index + 1),
					"result": row.result,
					"feedback": row.feedback,
					"rating": round(flt(row.average_rating) * 5, 1) if row.average_rating else None,
				}
				for index, row in enumerate(
					frappe.get_all(
						"Interview Feedback",
						filters={"interview": interview["name"], "docstatus": 1},
						fields=["result", "feedback", "average_rating"],
						order_by="creation asc",
					)
				)
			]
		items.append(entry)

	apps, openings = _applications(profile)
	decisions = [
		_application_row(app, openings)
		for app in apps
		if (app.custom_stage or "Applied") in ("Selected", "Not Selected", "Offer Sent", "Offer Accepted", "Hired", "Offer Declined", "On Hold")
	]
	return {"items": items, "decisions": decisions}


# ------------------------------------------------------------------ offers


def _my_offer(profile, name):
	doc = frappe.get_doc("Job Offer", name) if name and frappe.db.exists("Job Offer", name) else None
	if not doc or doc.docstatus != 1 or doc.job_applicant not in _applicant_names(profile):
		frappe.throw(_("Offer not found."), frappe.DoesNotExistError)
	return doc


def _offer_payload(doc, profile, full=False):
	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	today = getdate(nowdate())
	expired = bool(
		doc.status == "Awaiting Response" and doc.get("custom_valid_till") and getdate(doc.custom_valid_till) < today
	)
	opening = frappe.db.get_value("Job Applicant", doc.job_applicant, "job_title")
	payload = {
		"name": doc.name,
		"application": doc.job_applicant,
		"job_title": frappe.db.get_value("Job Opening", opening, "job_title") if opening else doc.designation,
		"designation": doc.designation,
		"company": frappe.get_cached_value("Company", doc.company, "company_name"),
		"department": department_label(doc.get("custom_department")),
		"branch": doc.get("custom_branch"),
		"employment_type": doc.get("custom_employment_type"),
		"offer_date": _dt(doc.offer_date),
		"joining_date": _dt(doc.get("custom_joining_date")),
		"valid_till": _dt(doc.get("custom_valid_till")),
		"ctc": flt(doc.get("custom_ctc")) or None,
		"currency": currency,
		"status": doc.status,
		"responded_on": _dt(doc.get("custom_responded_on")),
		"remarks": doc.get("custom_candidate_remarks"),
		"documents_submitted": cint(doc.get("custom_documents_submitted")),
		"employee": doc.get("custom_employee"),
		"expired": expired,
		"can_respond": doc.status == "Awaiting Response" and not expired,
		"needs_joining": doc.status == "Accepted" and not cint(doc.get("custom_documents_submitted")),
		"pdf_url": f"/api/method/oerp_careers.api.offer_pdf?name={doc.name}",
	}
	if full:
		uploaded = {row.document_type: row for row in profile.documents if row.job_offer == doc.name}
		payload.update(
			{
				"terms": [{"term": row.offer_term, "value": row.value} for row in doc.offer_terms],
				"letter_html": offers.offer_letter_body(doc),
				"required_documents": [
					{
						"document_type": row.document_type,
						"mandatory": cint(row.mandatory),
						"description": row.description,
						"uploaded": {
							"name": uploaded[row.document_type].name,
							"status": uploaded[row.document_type].status,
							"uploaded_on": _dt(uploaded[row.document_type].uploaded_on),
							"remarks": uploaded[row.document_type].remarks,
							"file": _file_ref(uploaded[row.document_type].file, PROFILE, profile.name),
						}
						if row.document_type in uploaded
						else None,
					}
					for row in settings().onboarding_documents
				],
				"joining": {field: profile.get(field) for field in JOINING_FIELDS},
				"required_joining": list(REQUIRED_JOINING),
			}
		)
	return payload


def _my_offer_docs(profile):
	names = _applicant_names(profile)
	if not names:
		return []
	return [
		frappe.get_doc("Job Offer", name)
		for name in frappe.get_all(
			"Job Offer",
			filters={"job_applicant": ["in", names], "docstatus": 1},
			pluck="name",
			order_by="offer_date desc, creation desc",
		)
	]


@frappe.whitelist(methods=["GET"])
def get_offers():
	profile = _profile()
	return [_offer_payload(doc, profile) for doc in _my_offer_docs(profile)]


@frappe.whitelist(methods=["GET"])
def get_offer(name):
	profile = _profile()
	return _offer_payload(_my_offer(profile, name), profile, full=True)


@frappe.whitelist(methods=["GET"])
def offer_pdf(name, download=0):
	profile = _profile()
	offers.send_pdf(_my_offer(profile, name), download)


@frappe.whitelist(methods=["POST"])
def respond_offer(name, action, remarks=None):
	"""Accept or decline an offer. HRMS sets the Job Applicant status; HR is
	notified (Notification "Careers: Offer Response")."""
	profile = _profile()
	doc = _my_offer(profile, name)
	if doc.status != "Awaiting Response":
		frappe.throw(_("You have already responded to this offer."))
	if doc.get("custom_valid_till") and getdate(doc.custom_valid_till) < getdate(nowdate()):
		frappe.throw(_("This offer expired on {0}. Please contact HR.").format(frappe.format(doc.custom_valid_till, "Date")))
	remarks = re.sub(r"\s+", " ", strip_html_tags(remarks or "")).strip()[:1000] or None
	if action == "accept":
		doc.status = "Accepted"
	elif action == "reject":
		doc.status = "Rejected"
	else:
		frappe.throw(_("Unknown action."))
	doc.custom_responded_on = now_datetime()
	doc.custom_candidate_remarks = remarks
	doc.flags.ignore_permissions = True
	doc.save()
	return _offer_payload(doc, profile, full=True)


@frappe.whitelist(methods=["POST"])
def submit_joining(name, details=None):
	"""Joining details + onboarding documents for an accepted offer. Creates
	the Employee (Candidate Portal Settings > Create Employee on joining)."""
	profile = _profile()
	doc = _my_offer(profile, name)
	if doc.status != "Accepted":
		frappe.throw(_("Accept the offer first."))
	if cint(doc.get("custom_documents_submitted")):
		frappe.throw(_("Your joining details were already submitted."))

	details = frappe.parse_json(details) if isinstance(details, str) else (details or {})
	for field in JOINING_FIELDS:
		if field in details:
			profile.set(field, _clean(details.get(field)))
	missing = [profile.meta.get_label(field) for field in REQUIRED_JOINING if not profile.get(field)]
	if missing:
		frappe.throw(_("Please fill in: {0}").format(", ".join(missing)))

	uploaded = {row.document_type for row in profile.documents if row.job_offer == doc.name and row.file}
	missing_docs = [
		row.document_type for row in settings().onboarding_documents if cint(row.mandatory) and row.document_type not in uploaded
	]
	if missing_docs:
		frappe.throw(_("Please upload: {0}").format(", ".join(missing_docs)))
	profile.save(ignore_permissions=True)

	employee = None
	if cint(settings().auto_create_employee):
		employee = offers.create_employee(doc, profile)

	doc.reload()
	doc.custom_documents_submitted = 1
	if employee:
		doc.custom_employee = employee
	doc.flags.ignore_permissions = True
	doc.save()
	return _offer_payload(doc, profile, full=True)


# --------------------------------------------------------------- dashboard


@frappe.whitelist(methods=["GET"])
def get_dashboard():
	profile = _profile()
	apps, openings = _applications(profile)
	rows = [_application_row(app, openings) for app in apps]
	interviews = _interviews_for([app.name for app in apps])
	upcoming = sorted([i for i in interviews if i["upcoming"]], key=lambda i: (i["date"], i["from_time"] or ""))
	offer_payloads = [_offer_payload(doc, profile) for doc in _my_offer_docs(profile)]
	active_offer = next((o for o in offer_payloads if o["can_respond"] or o["needs_joining"]), None)
	recent_results = [i for i in interviews if i["status"] in ("Under Review", "Cleared", "Not Cleared")][:3]

	applied = {app.job_title for app in apps}
	text = _match_text(profile)
	open_rows = [row for row in _open_openings() if row.name not in applied]
	skills = _skills_map([row.name for row in open_rows])
	cards = [_opening_card(row, skills, {}, text) for row in open_rows]
	# best matches first; with no skill overlap at all, fall back to the newest openings
	# (open_rows is newest first) instead of a row of "0% match" cards
	matched = sorted((c for c in cards if c["match"]), key=lambda c: -c["match"])
	recommended = (matched or cards)[:3]

	return {
		"profile": {
			"completion": profile_completion(profile),
			"checklist": profile_checklist(profile),
			"full_name": profile.full_name,
			"headline": profile.headline,
			"photo": (_file_ref(profile.photo, PROFILE, profile.name) or {}).get("url"),
		},
		"counts": {
			"applications": len(rows),
			"active": sum(1 for row in rows if row["stage"] not in CLOSED_STAGES),
			"interviews": len(upcoming),
			"awaiting_response": sum(1 for i in upcoming if i["response"] == AWAITING),
			"offers": sum(1 for o in offer_payloads if o["can_respond"]),
			"open_jobs": len(open_rows),
		},
		"applications": rows[:5],
		"interviews": upcoming[:3],
		"results": recent_results,
		"offer": active_offer,
		"stages": Counter(row["stage"] for row in rows),
		"recommended": recommended,
	}
