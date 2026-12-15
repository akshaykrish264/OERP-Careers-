# Copyright (c) 2026, Faircode Next and contributors
# For license information, please see license.txt

"""Candidates of an opening ranked by performance: average interview rating
first, then interviews cleared, then ATS score. HR picks the best candidate
from here, marks them Selected and makes the Job Offer."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt

CLOSED = ("Not Selected", "Offer Declined")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return columns(), data(filters)


def columns():
	return [
		{"fieldname": "rank", "label": _("Rank"), "fieldtype": "Int", "width": 70},
		{"fieldname": "job_applicant", "label": _("Job Applicant"), "fieldtype": "Link", "options": "Job Applicant", "width": 190},
		{"fieldname": "applicant_name", "label": _("Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "job_opening", "label": _("Job Opening"), "fieldtype": "Link", "options": "Job Opening", "width": 150},
		{"fieldname": "stage", "label": _("Stage"), "fieldtype": "Data", "width": 120},
		{"fieldname": "avg_rating", "label": _("Interview Rating (of 5)"), "fieldtype": "Float", "precision": 2, "width": 150},
		{"fieldname": "interviews", "label": _("Interviews Cleared"), "fieldtype": "Data", "width": 135},
		{"fieldname": "last_result", "label": _("Last Result"), "fieldtype": "Data", "width": 110},
		{"fieldname": "ats_score", "label": _("ATS Score"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "experience", "label": _("Experience (Yrs)"), "fieldtype": "Float", "precision": 1, "width": 120},
		{"fieldname": "job_offer", "label": _("Job Offer"), "fieldtype": "Link", "options": "Job Offer", "width": 150},
		{"fieldname": "offer_status", "label": _("Offer Status"), "fieldtype": "Data", "width": 130},
		{"fieldname": "applied_on", "label": _("Applied On"), "fieldtype": "Date", "width": 100},
	]


def data(filters):
	conditions = {}
	if filters.job_opening:
		conditions["job_title"] = filters.job_opening
	if filters.stage:
		conditions["custom_stage"] = filters.stage
	elif not cint(filters.include_closed):
		conditions["custom_stage"] = ["not in", list(CLOSED)]

	applicants = frappe.get_list(
		"Job Applicant",
		filters=conditions,
		fields=[
			"name",
			"applicant_name",
			"job_title",
			"custom_stage",
			"custom_ats_score",
			"custom_total_experience",
			"creation",
		],
	)
	if not applicants:
		return []
	names = [row.name for row in applicants]

	ratings, cleared, total, last = defaultdict(list), defaultdict(int), defaultdict(int), {}
	for row in frappe.get_all(
		"Interview",
		filters={"job_applicant": ["in", names], "docstatus": ["!=", 2], "status": ["!=", "Cancelled"]},
		fields=["job_applicant", "status", "average_rating", "scheduled_on"],
		order_by="scheduled_on asc",
	):
		total[row.job_applicant] += 1
		if row.status == "Cleared":
			cleared[row.job_applicant] += 1
		if row.average_rating:
			ratings[row.job_applicant].append(flt(row.average_rating) * 5)
		if row.status in ("Cleared", "Rejected", "Under Review"):
			last[row.job_applicant] = row.status

	offers = {}
	for row in frappe.get_all(
		"Job Offer",
		filters={"job_applicant": ["in", names], "docstatus": ["!=", 2]},
		fields=["name", "job_applicant", "status", "docstatus"],
		order_by="creation asc",
	):
		offers[row.job_applicant] = row

	rows = []
	for app in applicants:
		scores = ratings.get(app.name) or []
		offer = offers.get(app.name)
		rows.append(
			{
				"job_applicant": app.name,
				"applicant_name": app.applicant_name,
				"job_opening": app.job_title,
				"stage": app.custom_stage,
				"avg_rating": round(sum(scores) / len(scores), 2) if scores else None,
				"interviews": f"{cleared.get(app.name, 0)} / {total.get(app.name, 0)}" if total.get(app.name) else "-",
				"_cleared": cleared.get(app.name, 0),
				"last_result": last.get(app.name),
				"ats_score": flt(app.custom_ats_score),
				"experience": flt(app.custom_total_experience),
				"job_offer": offer.name if offer else None,
				"offer_status": (offer.status if offer.docstatus == 1 else _("Draft")) if offer else None,
				"applied_on": app.creation.date() if app.creation else None,
			}
		)

	rows.sort(key=lambda r: (-(r["avg_rating"] or 0), -r["_cleared"], -r["ats_score"], str(r["applied_on"] or "")))
	for index, row in enumerate(rows, start=1):
		row["rank"] = index
		row.pop("_cleared")
	return rows
