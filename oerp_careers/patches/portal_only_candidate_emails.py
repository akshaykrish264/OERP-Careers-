"""The "Interview Scheduled" and "Job Offer Issued" emails now go only to
applicants who applied on the careers portal. Updates sites installed
before that change, unless HR has already edited the condition."""

import frappe

from oerp_careers.install import NOTIFICATIONS, PORTAL_APPLICANT

OLD_CONDITIONS = {
	"Careers: Interview Scheduled": "doc.custom_candidate_email",
	"Careers: Job Offer Issued": "doc.applicant_email",
}


def execute():
	specs = {spec["name"]: spec for spec in NOTIFICATIONS}
	for name, old in OLD_CONDITIONS.items():
		if frappe.db.get_value("Notification", name, "condition") != old:
			continue
		new = specs[name]["condition"].replace("%(portal_applicant)s", PORTAL_APPLICANT)
		frappe.db.set_value("Notification", name, "condition", new, update_modified=False)
