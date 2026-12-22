# Copyright (c) 2026, Faircode Next and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, flt, getdate, nowdate

from oerp_careers.utils import profile_completion

URL = re.compile(r"^https?://[^\s<>\"']+$", re.I)
PHONE = re.compile(r"^\+?[0-9 ()\-]{7,20}$")


class CandidateProfile(Document):
	"""A candidate's profile on the careers portal (one per portal user).

	Filled in by the candidate on /careers/profile; every application copies
	its key details onto the Job Applicant. HR reads it from the application
	(Candidate Profile link) and verifies the onboarding documents here."""

	def validate(self):
		self.email = self.user
		self.full_name = " ".join(p for p in (self.first_name, self.last_name) if p)
		self.validate_contact()
		self.validate_dates()
		self.validate_tables()
		if self.is_new() or self.has_value_changed("resume"):
			self.update_resume_text()
		self.profile_completion = profile_completion(self)

	def validate_contact(self):
		if self.phone and not PHONE.match(self.phone):
			frappe.throw(_("Enter a valid phone number (digits, spaces, + and - only)."))
		for field in ("linkedin", "portfolio"):
			if self.get(field) and not URL.match(self.get(field)):
				frappe.throw(_("{0} must be a web address starting with https:// or http://").format(self.meta.get_label(field)))

	def validate_dates(self):
		today = getdate(nowdate())
		if self.date_of_birth:
			if getdate(self.date_of_birth) >= today:
				frappe.throw(_("Date of birth must be in the past."))
			if date_diff(today, self.date_of_birth) < 16 * 365:
				frappe.throw(_("Candidates must be at least 16 years old."))
		if flt(self.total_experience) < 0 or flt(self.total_experience) > 60:
			frappe.throw(_("Total experience must be between 0 and 60 years."))
		if cint(self.notice_period_days) < 0 or cint(self.notice_period_days) > 365:
			frappe.throw(_("Notice period must be between 0 and 365 days."))
		for field in ("current_salary", "expected_salary"):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(self.meta.get_label(field)))

	def validate_tables(self):
		seen = set()
		for row in list(self.skills):
			key = (row.skill or "").strip().lower()
			if not key or key in seen:
				self.remove(row)
				continue
			seen.add(key)
			if flt(row.years) < 0:
				row.years = 0
		for row in self.experience:
			if cint(row.currently_working):
				row.to_date = None
			if row.from_date and getdate(row.from_date) > getdate(nowdate()):
				frappe.throw(_("Work experience row {0}: the start date is in the future.").format(row.idx))
			if row.from_date and row.to_date and getdate(row.to_date) < getdate(row.from_date):
				frappe.throw(_("Work experience row {0}: the end date is before the start date.").format(row.idx))
		for row in self.education:
			if row.year_of_passing and not (1950 <= cint(row.year_of_passing) <= getdate(nowdate()).year + 6):
				frappe.throw(_("Education row {0}: enter a valid year of passing.").format(row.idx))
		for index, row in enumerate(self.skills, start=1):
			row.idx = index

	def update_resume_text(self):
		from oerp_careers.ats import extract_text

		self.resume_text = extract_text(self.resume, ocr=True) if self.resume else None
