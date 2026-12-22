"""Pre-install check for a site that already has its own customisations.

Read-only: it changes nothing. Run it on the target bench after
`bench get-app`, before installing the app on the site:

    bench --site SITE execute oerp_careers.preflight.run

It is also the app's before_install hook. `bench install-app` stops, before
anything is written, when one of the app's custom fields would replace a
field the site already has. Frappe's fixture import would otherwise delete
that field and insert the app's own in its place, without a warning, and
uninstalling the app later would delete it. Everything else is printed as a
warning or a note for someone to review.
"""

import json
import shutil

import frappe

APP = "oerp_careers"
MODULE = "OERP Careers"
CANDIDATE_ROLE = "Candidate"
# doctypes whose own logic (hooks, server scripts, mandatory fields) the
# portal's actions run into: register (User), apply (Job Applicant),
# respond (Interview, Job Offer), joining (Employee)
TOUCHED = ("User", "Job Applicant", "Interview", "Job Offer", "Employee")
WORKFLOW_DOCTYPES = ("Job Applicant", "Interview", "Job Offer")
CORE_APPS = ("frappe", "erpnext", "hrms", APP)
LAYOUT = ("Section Break", "Column Break", "Tab Break")


def _fixture_fields():
	with open(frappe.get_app_path(APP, "fixtures", "custom_field.json")) as f:
		return json.load(f)


def _app_installed():
	return APP in frappe.get_installed_apps()


def field_conflicts():
	"""The app's custom fields that would replace a field the site has."""
	problems = []
	for field in _fixture_fields():
		dt, fieldname = field["dt"], field["fieldname"]
		existing = frappe.db.get_value(
			"Custom Field", {"dt": dt, "fieldname": fieldname}, ["module", "fieldtype", "label"], as_dict=True
		)
		if existing:
			if existing.module != MODULE:
				problems.append(
					f"{dt}: the site already has a custom field '{fieldname}' "
					f"({existing.label or 'no label'}, {existing.fieldtype}, module {existing.module or 'none'}). "
					"Installing would replace it."
				)
		elif frappe.db.exists("DocField", {"parent": dt, "parenttype": "DocType", "fieldname": fieldname}):
			problems.append(f"{dt}: a standard field '{fieldname}' already exists. The app cannot add its own.")
	return problems


def similar_fields():
	"""Site fields with the same label as one of the app's, under another name:
	possibly the same data twice."""
	ours = {}
	for field in _fixture_fields():
		if field.get("label") and field.get("fieldtype") not in LAYOUT:
			ours.setdefault((field["dt"], field["label"].strip().lower()), field["fieldname"])
	notes = []
	for dt in sorted({dt for dt, _label in ours}):
		for row in frappe.get_all(
			"Custom Field", filters={"dt": dt}, fields=["fieldname", "label", "fieldtype", "module"]
		):
			if row.module == MODULE or row.fieldtype in LAYOUT or not row.label:
				continue
			mine = ours.get((dt, row.label.strip().lower()))
			if mine and mine != row.fieldname:
				notes.append(
					f"{dt}: the site's field '{row.fieldname}' has the same label as the app's '{mine}' "
					f"('{row.label}'). Check they are not the same data twice."
				)
	return notes


def _mandatory_site_fields(dt):
	fields = [
		f"{row.fieldname} ({row.label or 'no label'})"
		for row in frappe.get_all(
			"Custom Field", filters={"dt": dt, "reqd": 1}, fields=["fieldname", "label", "default", "module"]
		)
		if row.module != MODULE and not row.default
	]
	meta = frappe.get_meta(dt)
	for name in frappe.get_all(
		"Property Setter", filters={"doc_type": dt, "property": "reqd", "value": "1"}, pluck="field_name"
	):
		df = meta.get_field(name)
		# Frappe fills a naming series (ERPNext marks it mandatory) and any field with a default
		if name == "naming_series" or (df and df.default):
			continue
		fields.append(f"{name} (made mandatory with Customize Form)")
	return fields


def warning_items():
	out = []

	# Job Offer class: only one override wins (the app installed last)
	for app in frappe.get_installed_apps():
		if app == APP:
			continue
		value = (frappe.get_hooks("override_doctype_class", app_name=app) or {}).get("Job Offer")
		if value:
			value = value[-1] if isinstance(value, list) else value
			out.append(
				f"App '{app}' overrides the Job Offer class ({value}). Only one override works; the other "
				"app's (or this app's) Job Offer logic stops. Merge them into one class before installing."
			)

	# mandatory fields the portal does not fill
	for dt, action in (
		("User", "Registration on the portal"),
		("Job Applicant", "Applying for a job on the portal"),
		("Employee", "Creating the Employee when a candidate submits joining documents"),
	):
		fields = _mandatory_site_fields(dt)
		if fields:
			out.append(f"{dt} has extra mandatory fields: {', '.join(fields)}. {action} will fail until they are filled.")

	# Employee naming
	naming = frappe.db.get_single_value("HR Settings", "emp_created_by")
	if naming == "Employee Number":
		out.append(
			"HR Settings names employees by Employee Number, which the portal cannot set. Creating the Employee "
			"from the joining step will fail: turn off 'Auto create employee' in Candidate Portal Settings "
			"after install, or switch the naming to Naming Series or Full Name."
		)

	# workflows
	for wf in frappe.get_all(
		"Workflow",
		filters={"document_type": ["in", WORKFLOW_DOCTYPES], "is_active": 1},
		fields=["name", "document_type", "workflow_state_field"],
	):
		out.append(
			f"Active workflow '{wf.name}' on {wf.document_type} (state field '{wf.workflow_state_field}'). "
			"Candidates' accept, decline and interview responses save the document and may be refused by it."
		)

	# an existing Candidate role
	if not _app_installed() and frappe.db.exists("Role", CANDIDATE_ROLE):
		website_users = frappe.db.sql(
			"""select count(distinct u.name) from `tabUser` u
			join `tabHas Role` r on r.parent = u.name and r.parenttype = 'User'
			where r.role = %s and u.user_type = 'Website User'""",
			CANDIDATE_ROLE,
		)[0][0]
		out.append(
			f"A role named '{CANDIDATE_ROLE}' already exists ({website_users} website users hold it). The app "
			"uses this role: those users will be sent to the careers portal and kept out of everything else."
		)

	# PDF CVs
	try:
		import pdfminer.high_level  # noqa: F401
	except ImportError:
		out.append(
			"pdfminer.six is not installed in this bench, so PDF CVs get no skills score. "
			"Run: bench setup requirements --python"
		)
	return out


def note_items():
	out = []

	# other apps' Python hooks and the site's server scripts on the same doctypes
	for app in frappe.get_installed_apps():
		if app in CORE_APPS:
			continue
		events = frappe.get_hooks("doc_events", app_name=app) or {}
		hooked = [dt for dt in TOUCHED if dt in events] + (["all doctypes (*)"] if "*" in events else [])
		if hooked:
			out.append(f"App '{app}' has document hooks on {', '.join(hooked)}. Test the portal steps that save them.")
	for script in frappe.get_all(
		"Server Script",
		filters={"script_type": "DocType Event", "reference_doctype": ["in", TOUCHED], "disabled": 0},
		fields=["name", "reference_doctype", "doctype_event"],
	):
		out.append(
			f"Server script '{script.name}' runs on {script.reference_doctype} ({script.doctype_event}). "
			"Test the portal steps that save it."
		)

	# e-mail
	if frappe.db.get_value("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}):
		out.append(
			"This site has a default outgoing email account, so the seven 'Careers: ...' notifications "
			"will send real emails to portal candidates and to HR User role holders."
		)
	else:
		out.append("No default outgoing email account: careers emails will not be sent until one is set up.")

	out.append("Website: /jobs and /jobs/<name> will redirect to the careers portal, replacing HRMS's job pages.")

	# OCR for scanned CVs (ats.ocr_pdf); without it CV autofill still reads digital PDF and DOCX CVs
	if not shutil.which("tesseract"):
		out.append(
			"OCR: Tesseract is not installed, so scanned PDF CVs cannot be read (for CV autofill and the ATS "
			"score). Digital PDF and Word CVs are not affected. To add it: sudo apt install tesseract-ocr"
		)
	return out


def collect():
	return {"block": field_conflicts(), "warn": warning_items(), "note": similar_fields() + note_items()}


def _print_report(report):
	print(f"\nOERP Careers pre-install check for site {frappe.local.site}")
	for key, title in (
		("block", "STOPS THE INSTALL"),
		("warn", "Review before installing"),
		("note", "Notes"),
	):
		if report[key]:
			print(f"\n{title}:")
			for line in report[key]:
				print(f"  - {line}")
	if not any(report.values()):
		print("\nNothing found.")
	print()


def run():
	"""bench --site SITE execute oerp_careers.preflight.run"""
	_print_report(collect())


def before_install():
	report = collect()
	_print_report(report)
	if report["block"]:
		frappe.throw(
			"OERP Careers was not installed: some of its custom fields would replace fields this site "
			"already has. Rename or remove those fields, then install again. If one really is the same "
			"field, set its module to OERP Careers instead (uninstalling the app then removes it).\n" + "\n".join(report["block"])
		)
