"""CV autofill (cv_parse) is on by default. Sites installed before it have no
value stored for the new setting, which reads as off: switch it on once.
HR can switch it off in Candidate Portal Settings, section CV Autofill."""

import frappe

SETTINGS = "Candidate Portal Settings"


def execute():
	# tabSingles has no "creation" column, so not frappe.db.get_value (it orders by creation)
	stored = frappe.db.sql(
		"select value from `tabSingles` where doctype = %s and field = %s", (SETTINGS, "cv_autofill_enabled")
	)
	if not stored:
		frappe.db.set_single_value(SETTINGS, "cv_autofill_enabled", 1)
