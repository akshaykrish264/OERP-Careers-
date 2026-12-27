"""Install / migrate: Candidate role, portal settings defaults and e-mail
notifications. Each is created only when missing, so HR's later edits to
the settings or the notification texts are kept.

Runs as after_sync (on install, after Frappe has imported the custom field
fixtures) and after_migrate."""

import frappe
from frappe.utils import cint

from oerp_careers.utils import CANDIDATE_ROLE, SETTINGS

PORTAL = '{{ frappe.utils.get_url("/careers") }}'
# a Job Offer only has the designation ("Engineer"); the candidate knows the job by
# its opening title ("Senior Process Engineer")
OFFER_TITLE = '(frappe.db.get_value("Job Applicant", doc.job_applicant, "custom_opening_title") or doc.designation)'
# candidate emails only for applicants who applied on the portal: HR's own
# applicants have no portal account to open the link with
PORTAL_APPLICANT = 'frappe.db.get_value("Job Applicant", doc.job_applicant, "custom_candidate_profile")'

NOTIFICATIONS = [
	{
		"name": "Careers: Application Received",
		"document_type": "Job Applicant",
		"event": "New",
		"condition": "doc.custom_candidate_profile",
		"recipients": [{"receiver_by_document_field": "email_id"}],
		"subject": "We received your application for {{ doc.custom_opening_title or doc.designation }}",
		"message": """<p>Dear {{ doc.applicant_name }},</p>
<p>Thank you for applying for <b>{{ doc.custom_opening_title or doc.designation }}</b>. Our HR team is reviewing your profile.</p>
<p>You can follow your application on the careers portal: <a href="%(portal)s/applications">%(portal)s/applications</a></p>
<p>Regards,<br>HR Team</p>""",
	},
	{
		"name": "Careers: Shortlisted",
		"document_type": "Job Applicant",
		"event": "Value Change",
		"value_changed": "custom_shortlisted",
		"condition": "doc.custom_shortlisted and doc.custom_candidate_profile",
		"recipients": [{"receiver_by_document_field": "email_id"}],
		"subject": "You are shortlisted for {{ doc.custom_opening_title or doc.designation }}",
		"message": """<p>Dear {{ doc.applicant_name }},</p>
<p>Good news: your application for <b>{{ doc.custom_opening_title or doc.designation }}</b> has been shortlisted.
HR will schedule your interview and you will see the details on the careers portal.</p>
<p><a href="%(portal)s/applications">%(portal)s/applications</a></p>
<p>Regards,<br>HR Team</p>""",
	},
	{
		"name": "Careers: Interview Scheduled",
		"document_type": "Interview",
		"event": "New",
		"condition": "doc.custom_candidate_email and %(portal_applicant)s",
		"recipients": [{"receiver_by_document_field": "custom_candidate_email"}],
		"subject": "Interview scheduled: {{ doc.interview_round }} on {{ frappe.utils.formatdate(doc.scheduled_on) }}",
		"message": """<p>Dear {{ doc.custom_candidate_name }},</p>
<p>Your <b>{{ doc.interview_round }}</b> interview for <b>{{ doc.custom_opening_title or doc.designation }}</b> is scheduled on
<b>{{ frappe.utils.formatdate(doc.scheduled_on) }}</b>, {{ doc.from_time }} to {{ doc.to_time }}.</p>
<p>Mode: {{ doc.custom_interview_mode or "To be confirmed" }}{% if doc.custom_location %}<br>Venue: {{ doc.custom_location }}{% endif %}</p>
<p>Please sign in to accept the slot or ask for another time: <a href="%(portal)s/interviews">%(portal)s/interviews</a></p>
<p>Regards,<br>HR Team</p>""",
	},
	{
		"name": "Careers: Reschedule Requested",
		"document_type": "Interview",
		"event": "Value Change",
		"value_changed": "custom_candidate_response",
		"condition": 'doc.custom_candidate_response == "Reschedule Requested"',
		"recipients": [{"receiver_by_role": "HR User"}],
		"subject": "{{ doc.custom_candidate_name }} asked to reschedule {{ doc.name }}",
		"message": """<p><b>{{ doc.custom_candidate_name }}</b> asked to reschedule the <b>{{ doc.interview_round }}</b> interview
({{ frappe.utils.formatdate(doc.scheduled_on) }}, {{ doc.from_time }}).</p>
<p>Reason: {{ doc.custom_reschedule_reason }}<br>
Preferred: {{ frappe.utils.formatdate(doc.custom_preferred_date) if doc.custom_preferred_date else "-" }} {{ doc.custom_preferred_time or "" }}</p>
<p>Open the interview and use <b>Reschedule Interview</b>: {{ frappe.utils.get_url_to_form("Interview", doc.name) }}</p>""",
	},
	{
		"name": "Careers: Job Offer Issued",
		"document_type": "Job Offer",
		"event": "Submit",
		"condition": "doc.applicant_email and %(portal_applicant)s",
		"recipients": [{"receiver_by_document_field": "applicant_email"}],
		"subject": "Your offer letter for {{ %(title)s }}",
		"message": """<p>Dear {{ doc.applicant_name }},</p>
<p>We are pleased to offer you the position of <b>{{ %(title)s }}</b>.
{% if doc.custom_valid_till %}Please respond by <b>{{ frappe.utils.formatdate(doc.custom_valid_till) }}</b>.{% endif %}</p>
<p>Read the offer letter, download the PDF and accept or decline it on the careers portal:
<a href="%(portal)s/offers/{{ doc.name }}">%(portal)s/offers/{{ doc.name }}</a></p>
<p>Regards,<br>HR Team</p>""",
	},
	{
		"name": "Careers: Offer Response",
		"document_type": "Job Offer",
		"event": "Value Change",
		"value_changed": "status",
		"condition": 'doc.docstatus == 1 and doc.status in ("Accepted", "Rejected")',
		"recipients": [{"receiver_by_role": "HR User"}],
		"subject": "{{ doc.applicant_name }} {{ 'accepted' if doc.status == 'Accepted' else 'declined' }} offer {{ doc.name }}",
		"message": """<p><b>{{ doc.applicant_name }}</b> has <b>{{ "accepted" if doc.status == "Accepted" else "declined" }}</b> the offer for {{ %(title)s }}.</p>
{% if doc.custom_candidate_remarks %}<p>Remarks: {{ doc.custom_candidate_remarks }}</p>{% endif %}
{% if doc.status == "Rejected" %}<p>To send a revised offer, cancel and amend {{ doc.name }}; or offer the role to the next candidate.</p>{% endif %}
<p>{{ frappe.utils.get_url_to_form("Job Offer", doc.name) }}</p>""",
	},
	{
		"name": "Careers: Joining Documents Submitted",
		"document_type": "Job Offer",
		"event": "Value Change",
		"value_changed": "custom_documents_submitted",
		"condition": "doc.custom_documents_submitted",
		"recipients": [{"receiver_by_role": "HR User"}],
		"subject": "{{ doc.applicant_name }} submitted joining documents",
		"message": """<p><b>{{ doc.applicant_name }}</b> submitted the joining details and documents for offer {{ doc.name }}.</p>
{% if doc.custom_employee %}<p>Employee created: {{ frappe.utils.get_url_to_form("Employee", doc.custom_employee) }}</p>{% endif %}
<p>Please verify the documents on the candidate's profile.</p>""",
	},
]

ONBOARDING_DOCUMENTS = [
	("Educational Certificates", 1, "Degree / diploma certificates and mark sheets, in one PDF."),
	("Address Proof", 1, "Utility bill, rent agreement, passport or Aadhaar."),
	("PAN Card", 1, "Copy of your PAN card."),
	("Bank Account Proof", 1, "Cancelled cheque or the first page of your passbook."),
	("Relieving Letter", 0, "From your last employer, if any."),
	("Last 3 Months Payslips", 0, "From your current employer, if any."),
]


def after_sync():
	setup()


def after_migrate():
	setup()


def setup():
	ensure_role()
	ensure_settings()
	ensure_notifications()


def ensure_role():
	if not frappe.db.exists("Role", CANDIDATE_ROLE):
		frappe.get_doc(
			{"doctype": "Role", "role_name": CANDIDATE_ROLE, "desk_access": 0, "home_page": "/careers"}
		).insert(ignore_permissions=True)


SETTINGS_DEFAULTS = {
	"portal_title": "Careers",
	"tagline": "Find your next role with us",
	"allow_registration": 1,
	"max_file_size_mb": 5,
	"logo_height": 36,
	"default_shortlist_limit": 5,
	"default_min_ats_score": 40,
	"skills_weight": 45,
	"experience_weight": 30,
	"education_weight": 10,
	"profile_weight": 15,
	"auto_create_employee": 1,
	"cv_autofill_enabled": 1,
	"offer_validity_days": 7,
	"offer_print_format": "Candidate Offer Letter",
	"offer_signatory_designation": "Head - Human Resources",
}


def ensure_settings():
	"""Defaults once (flag defaults_applied); later HR changes are kept."""
	settings = frappe.get_single(SETTINGS)
	if cint(settings.get("defaults_applied")):
		return
	for field, value in SETTINGS_DEFAULTS.items():
		if settings.get(field) in (None, ""):
			settings.set(field, value)
	if not settings.onboarding_documents:
		for document_type, mandatory, description in ONBOARDING_DOCUMENTS:
			settings.append(
				"onboarding_documents",
				{"document_type": document_type, "mandatory": mandatory, "description": description},
			)
	settings.defaults_applied = 1
	settings.flags.ignore_permissions = True
	settings.save()


def ensure_notifications():
	sender = frappe.db.get_value("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}, "name")
	for spec in NOTIFICATIONS:
		if frappe.db.exists("Notification", spec["name"]):
			continue
		# only when the fields it uses exist (a fixture that failed to import)
		meta = frappe.get_meta(spec["document_type"])
		fields = [spec.get("value_changed")] + [r.get("receiver_by_document_field") for r in spec["recipients"]]
		if any(field and not meta.has_field(field) for field in fields):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Notification",
				"enabled": 1,
				"is_standard": 0,
				"channel": "Email",
				"message_type": "HTML",
				"document_type": spec["document_type"],
				"event": spec["event"],
				"value_changed": spec.get("value_changed"),
				"condition": spec["condition"].replace("%(portal_applicant)s", PORTAL_APPLICANT),
				"subject": spec["subject"].replace("%(title)s", OFFER_TITLE),
				"message": spec["message"].replace("%(portal)s", PORTAL).replace("%(title)s", OFFER_TITLE),
				"recipients": spec["recipients"],
				"sender": sender,
			}
		)
		doc.insert(ignore_permissions=True, set_name=spec["name"])
