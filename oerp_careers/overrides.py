"""DocType class overrides (hooks.override_doctype_class)."""

import frappe
from hrms.hr.doctype.job_offer.job_offer import JobOffer

from oerp_careers.utils import is_candidate


class CareersJobOffer(JobOffer):
	"""HRMS Job Offer. On accept / decline HRMS copies the status to the Job
	Applicant with frappe.set_value, which checks the current user's
	permission. A candidate answering on the careers portal holds no Job
	Applicant permission, so for them the same update is saved with
	ignore_permissions (api.respond_offer has already checked that the offer
	is theirs). For Desk users it behaves exactly like HRMS."""

	def on_change(self):
		if not is_candidate(frappe.session.user):
			return super().on_change()
		if self.status not in ("Accepted", "Rejected") or not self.job_applicant:
			return
		applicant = frappe.get_doc("Job Applicant", self.job_applicant)
		if applicant.status != self.status:
			applicant.status = self.status
			applicant.flags.ignore_permissions = True
			applicant.save()
