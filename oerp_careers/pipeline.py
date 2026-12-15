"""Candidate stage on Job Applicant and the candidate's interview response.

Stage (Job Applicant.custom_stage), first rule that applies:

    Hired           an Employee is linked to the application
    Offer Accepted  latest submitted Job Offer is Accepted
    Offer Declined  latest submitted Job Offer is Rejected
    Offer Sent      a submitted Job Offer is awaiting the candidate
    Not Selected    application status Rejected
    On Hold         application status Hold
    Selected        HR marked it Selected (or HRMS status Accepted)
    Interview       an interview exists that is not cancelled
    Shortlisted     shortlisted by HR / ATS
    Applied         otherwise

It is recomputed whenever the application, one of its interviews, its offer
or its employee changes, so HR and the portal always show the same stage.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_time, getdate, now_datetime

STAGES = (
	"Applied",
	"Shortlisted",
	"Interview",
	"Selected",
	"Offer Sent",
	"Offer Accepted",
	"Hired",
	"Offer Declined",
	"Not Selected",
	"On Hold",
)
AWAITING, ACCEPTED, RESCHEDULE = "Awaiting Response", "Accepted", "Reschedule Requested"


def latest_offer(applicant):
	rows = frappe.get_all(
		"Job Offer",
		filters={"job_applicant": applicant, "docstatus": ["!=", 2]},
		fields=["name", "status", "docstatus", "custom_employee"],
		order_by="creation desc",
		limit=1,
	)
	return rows[0] if rows else None


def compute_stage(applicant):
	name = applicant.name
	if name and frappe.db.exists("Employee", {"job_applicant": name}):
		return "Hired"
	offer = latest_offer(name) if name else None
	if offer and offer.docstatus == 1:
		return {"Accepted": "Offer Accepted", "Rejected": "Offer Declined"}.get(offer.status, "Offer Sent")
	if applicant.status == "Rejected":
		return "Not Selected"
	if applicant.status == "Hold":
		return "On Hold"
	if cint(applicant.get("custom_selected")) or applicant.status == "Accepted":
		return "Selected"
	if name and frappe.db.exists(
		"Interview", {"job_applicant": name, "docstatus": ["!=", 2], "status": ["!=", "Cancelled"]}
	):
		return "Interview"
	if cint(applicant.get("custom_shortlisted")):
		return "Shortlisted"
	return "Applied"


def refresh_stage(applicant):
	if not applicant or not frappe.db.exists("Job Applicant", applicant):
		return
	doc = frappe.get_doc("Job Applicant", applicant)
	stage = compute_stage(doc)
	if stage != doc.get("custom_stage"):
		frappe.db.set_value("Job Applicant", applicant, "custom_stage", stage, update_modified=False)


# ------------------------------------------------------------ Job Applicant


def applicant_validate(doc, method=None):
	if cint(doc.get("custom_shortlisted")) and not doc.get("custom_shortlisted_on"):
		doc.custom_shortlisted_on = now_datetime()
	doc.custom_stage = compute_stage(doc)


def _hr_applicant(name):
	doc = frappe.get_doc("Job Applicant", name)
	doc.check_permission("write")
	return doc


@frappe.whitelist(methods=["POST"])
def set_shortlisted(applicant, value=1):
	doc = _hr_applicant(applicant)
	doc.custom_shortlisted = cint(value)
	doc.custom_shortlisted_on = now_datetime() if cint(value) else None
	doc.save()
	return doc.custom_stage


@frappe.whitelist(methods=["POST"])
def set_selected(applicant, value=1):
	"""HR marks the best candidate Selected; the next step is the Job Offer."""
	doc = _hr_applicant(applicant)
	doc.custom_selected = cint(value)
	if cint(value) and doc.status in ("Open", "Replied", "Hold"):
		doc.status = "Accepted"
	elif not cint(value) and doc.status == "Accepted" and not latest_offer(doc.name):
		doc.status = "Open"
	doc.save()
	return doc.custom_stage


# --------------------------------------------------------------- Interview


def _schedule(doc):
	return (
		getdate(doc.get("scheduled_on")) if doc.get("scheduled_on") else None,
		get_time(doc.get("from_time")) if doc.get("from_time") else None,
		get_time(doc.get("to_time")) if doc.get("to_time") else None,
	)


def _rescheduled(doc):
	before = doc.get_doc_before_save()
	return bool(before) and _schedule(before) != _schedule(doc)


def interview_validate(doc, method=None):
	if not doc.get("custom_candidate_response"):
		doc.custom_candidate_response = AWAITING
	if not doc.is_new() and _rescheduled(doc) and doc.custom_candidate_response != AWAITING:
		# new slot: the candidate confirms again
		doc.custom_candidate_response = AWAITING
		doc.custom_response_on = None


def interview_on_change(doc, method=None):
	# HRMS "Reschedule Interview" uses db_set, which skips validate
	if _rescheduled(doc) and doc.get("custom_candidate_response") not in (None, "", AWAITING):
		doc.db_set({"custom_candidate_response": AWAITING, "custom_response_on": None}, update_modified=False)
	refresh_stage(doc.job_applicant)


def interview_after_delete(doc, method=None):
	refresh_stage(doc.job_applicant)


# ---------------------------------------------------------------- Job Offer


def offer_on_change(doc, method=None):
	refresh_stage(doc.job_applicant)


def offer_after_delete(doc, method=None):
	refresh_stage(doc.job_applicant)


# ----------------------------------------------------------------- Employee


def employee_after_insert(doc, method=None):
	if not doc.get("job_applicant"):
		return
	offer = frappe.db.get_value(
		"Job Offer",
		{"job_applicant": doc.job_applicant, "docstatus": 1, "custom_employee": ["is", "not set"]},
		"name",
		order_by="creation desc",
	)
	if offer:
		frappe.db.set_value("Job Offer", offer, "custom_employee", doc.name, update_modified=False)
	refresh_stage(doc.job_applicant)


def employee_after_delete(doc, method=None):
	refresh_stage(doc.get("job_applicant"))
