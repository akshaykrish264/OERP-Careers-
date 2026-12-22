# Copyright (c) 2026, Faircode Next and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class CandidatePortalSettings(Document):
	def validate(self):
		weights = [cint(self.skills_weight), cint(self.experience_weight), cint(self.profile_weight)]
		if any(w < 0 for w in weights) or not sum(weights):
			frappe.throw(_("ATS weights must be zero or more, and at least one above zero."))
		if not 0 <= flt(self.default_min_ats_score) <= 100:
			frappe.throw(_("Minimum ATS score must be between 0 and 100."))
		if cint(self.max_file_size_mb) < 1 or cint(self.max_file_size_mb) > 25:
			frappe.throw(_("Maximum file size must be between 1 and 25 MB."))
		names = [row.document_type.strip() for row in self.onboarding_documents if row.document_type]
		if len(names) != len({n.lower() for n in names}):
			frappe.throw(_("Each onboarding document type can be listed only once."))
		self.validate_assistant()

	def validate_assistant(self):
		if not cint(self.jd_assist_enabled):
			return
		url = (self.jd_ai_url or "").strip()
		if not url.startswith(("http://", "https://")):
			frappe.throw(_("The AI server URL must start with http:// or https://"))
		if not (self.jd_ai_model or "").strip():
			frappe.throw(_("Enter the AI model name, for example qwen3:4b"))
		if self.jd_ai_timeout and not 30 <= cint(self.jd_ai_timeout) <= 1800:
			frappe.throw(_("The time limit must be between 30 and 1800 seconds."))

	def on_update(self):
		frappe.clear_document_cache(self.doctype, self.name)
