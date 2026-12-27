"""ATS score in four parts (skills, experience, education, CV and profile).
Sites that still have the old default weights (60 / 25 / 15) get the new ones
(45 / 30 / 10 / 15). Weights HR changed are kept, and education then starts at
0, so their scores stay as balanced as they chose; HR can give it a weight in
Candidate Portal Settings. Stored scores change only when an application is
scored again (Recalculate ATS Score, Shortlist, or ats.rescore_all)."""

import frappe
from frappe.utils import cint

SETTINGS = "Candidate Portal Settings"
FIELDS = ("skills_weight", "experience_weight", "education_weight", "profile_weight")


def execute():
	# tabSingles has no "creation" column, so not frappe.db.get_value (it orders by creation)
	stored = dict(
		frappe.db.sql(
			"select field, value from `tabSingles` where doctype = %s and field in %s", (SETTINGS, FIELDS)
		)
	)
	if "education_weight" in stored:
		return
	old = tuple(cint(stored.get(field)) for field in ("skills_weight", "experience_weight", "profile_weight"))
	if old in ((60, 25, 15), (0, 0, 0)):
		for field, value in zip(FIELDS, (45, 30, 10, 15)):
			frappe.db.set_single_value(SETTINGS, field, value)
	else:
		frappe.db.set_single_value(SETTINGS, "education_weight", 0)
