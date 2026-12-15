"""Shared helpers for the careers portal."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, nowdate

CANDIDATE_ROLE = "Candidate"
PORTAL_ROUTE = "/careers"
SETTINGS = "Candidate Portal Settings"
PROFILE = "Candidate Profile"

THEME_APP = "oerp_theme"
THEME_FAVICON = "/assets/oerp_theme/images/OERP_THEME-Square.png"

# What a candidate must fill in before applying (the "Complete your profile" card).
CHECKLIST = (
	("contact", "Add your contact information"),
	("basic", "Add your basic information"),
	("location", "Enter your location"),
	("skills", "Enter your skills"),
	("experience", "Enter your work experience"),
	("education", "Enter your education"),
	("id", "Add your ID details"),
	("resume", "Upload your CV"),
)


def settings():
	return frappe.get_cached_doc(SETTINGS)


def is_candidate(user=None):
	"""A Website User with the Candidate role (no Desk role)."""
	user = user or frappe.session.user
	if user in ("Guest", "Administrator"):
		return False
	return CANDIDATE_ROLE in frappe.get_roles(user) and (
		frappe.get_cached_value("User", user, "user_type") == "Website User"
	)


def profile_checklist(profile):
	done = {
		"contact": bool(profile.get("email") and profile.get("phone")),
		"basic": bool(profile.get("first_name") and profile.get("gender") and profile.get("date_of_birth")),
		"location": bool(profile.get("current_city") and profile.get("current_country")),
		"skills": bool(profile.get("skills")),
		"experience": bool(cint(profile.get("is_fresher")) or profile.get("experience")),
		"education": bool(profile.get("education")),
		"id": bool(profile.get("id_type") and profile.get("id_number") and profile.get("id_proof")),
		"resume": bool(profile.get("resume")),
	}
	return [{"key": key, "label": _(label), "done": done[key]} for key, label in CHECKLIST]


def profile_completion(profile):
	items = profile_checklist(profile)
	return round(100 * sum(1 for item in items if item["done"]) / len(items))


def experience_years(profile):
	"""Total experience: the number the candidate entered, else the sum of the
	work history (a current job runs to today)."""
	if flt(profile.get("total_experience")):
		return flt(profile.get("total_experience"))
	days = 0
	for row in profile.get("experience") or []:
		start = row.get("from_date")
		end = nowdate() if cint(row.get("currently_working")) else row.get("to_date")
		if start and end and getdate(end) >= getdate(start):
			days += date_diff(end, start)
	return round(days / 365.25, 1)


def duration_label(start, end, current=False):
	"""'2 yrs 3 mos' between two dates (to today for a current job)."""
	if not start:
		return ""
	end = nowdate() if current or not end else end
	months = max(0, (getdate(end).year - getdate(start).year) * 12 + getdate(end).month - getdate(start).month)
	years, months = divmod(months, 12)
	parts = []
	if years:
		parts.append(f"{years} yr" + ("s" if years > 1 else ""))
	if months:
		parts.append(f"{months} mo" + ("s" if months > 1 else ""))
	return " ".join(parts) or "< 1 mo"


def department_label(department):
	if not department:
		return None
	return frappe.get_cached_value("Department", department, "department_name") or department


def brand_logo():
	"""Portal logo: Candidate Portal Settings, else the site theme's logo
	(oerp_theme) when installed, else Frappe's app logo."""
	logo = frappe.db.get_single_value(SETTINGS, "portal_logo")
	if logo:
		return logo
	if THEME_APP in frappe.get_installed_apps():
		logos = frappe.get_hooks("app_logo_url", app_name=THEME_APP)
		if logos:
			return logos[-1]
	from frappe.core.doctype.navbar_settings.navbar_settings import get_app_logo

	return get_app_logo()


def brand_favicon():
	favicon = frappe.get_website_settings("favicon")
	if favicon:
		return favicon
	if THEME_APP in frappe.get_installed_apps():
		return THEME_FAVICON
	return "/assets/frappe/images/frappe-favicon.svg"
