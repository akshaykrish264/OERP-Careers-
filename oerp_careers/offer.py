"""Job Offer: offer letter (print format + PDF), candidate response, joining,
Employee.

    * The letter is the "Candidate Offer Letter" print format (HR prints it in
      Desk; the portal shows the same HTML and a PDF of it). The PDF is made
      with WeasyPrint in this process, reading /files and /assets straight
      from disk, so it does not depend on wkhtmltopdf or the site's URL.
    * The candidate accepts or declines on the portal (api.respond_offer).
      HRMS then sets the Job Applicant to Accepted / Rejected.
    * After accepting, the candidate fills the joining form and uploads the
      onboarding documents (api.submit_joining). That creates the Employee
      (create_employee) with the profile's details and the documents
      attached, and links it on the offer (custom_employee).
    * Declined offer: HR cancels and amends it (a revised offer) or moves to
      the next candidate.
"""

import mimetypes
import os
from urllib.parse import unquote, urlparse

import frappe
from frappe import _
from frappe.utils import (
	add_days,
	cint,
	cstr,
	escape_html,
	flt,
	fmt_money,
	formatdate,
	get_url,
	money_in_words,
	nowdate,
)
from frappe.utils.html_utils import sanitize_html

from oerp_careers.utils import PROFILE, brand_logo, department_label, duration_label, settings

DEFAULT_PRINT_FORMAT = "Candidate Offer Letter"
EDUCATION_LEVELS = {"Under Graduate", "Graduate", "Post Graduate"}


# -------------------------------------------------------------- doc events


def offer_validate(doc, method=None):
	"""Department, branch and employment type from the Job Opening when HR left
	them empty; a reply-by date from the settings."""
	opening = frappe.db.get_value("Job Applicant", doc.job_applicant, "job_title") if doc.job_applicant else None
	if opening:
		values = frappe.db.get_value("Job Opening", opening, ["department", "location", "employment_type"], as_dict=True) or {}
		for field, source in (
			("custom_department", "department"),
			("custom_branch", "location"),
			("custom_employment_type", "employment_type"),
		):
			if not doc.get(field) and values.get(source):
				doc.set(field, values.get(source))
	if not doc.get("custom_valid_till") and doc.offer_date and cint(settings().offer_validity_days):
		doc.custom_valid_till = add_days(doc.offer_date, cint(settings().offer_validity_days))


def offer_on_submit(doc, method=None):
	"""A revised offer after a declined one: the application is in process
	again (HRMS left it Rejected)."""
	if doc.job_applicant and frappe.db.get_value("Job Applicant", doc.job_applicant, "status") == "Rejected":
		frappe.db.set_value("Job Applicant", doc.job_applicant, "status", "Open")


# ------------------------------------------------------------ letter data


def _company_address(company):
	names = frappe.get_all(
		"Dynamic Link",
		filters={"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
		pluck="parent",
	)
	if not names:
		return []
	address = frappe.db.get_value(
		"Address",
		names[0],
		["address_line1", "address_line2", "city", "state", "pincode", "country"],
		as_dict=True,
	)
	if not address:
		return []
	city = ", ".join(p for p in (address.city, address.state) if p)
	return [p for p in (address.address_line1, address.address_line2, " ".join(p for p in (city, address.pincode) if p), address.country) if p]


def offer_letter_context(doc):
	"""Everything the offer letter shows (Jinja method, see hooks.jinja)."""
	s = settings()
	company = frappe.get_cached_doc("Company", doc.company)
	currency = company.default_currency
	applicant = (
		frappe.db.get_value(
			"Job Applicant",
			doc.job_applicant,
			["applicant_name", "email_id", "phone_number", "custom_candidate_profile", "job_title"],
			as_dict=True,
		)
		or frappe._dict()
	)
	profile = (
		frappe.db.get_value(
			PROFILE,
			applicant.custom_candidate_profile,
			["first_name", "address", "current_city", "current_country"],
			as_dict=True,
		)
		if applicant.custom_candidate_profile
		else None
	) or frappe._dict()

	candidate_address = [line.strip() for line in (profile.address or "").splitlines() if line.strip()]
	place = ", ".join(p for p in (profile.current_city, profile.current_country) if p)
	if place and place not in " ".join(candidate_address):
		candidate_address.append(place)

	ctc = flt(doc.get("custom_ctc"))
	# the advertised title ("Senior Process Engineer"), else the HR designation ("Engineer")
	position = (frappe.db.get_value("Job Opening", applicant.job_title, "job_title") if applicant.job_title else None) or doc.designation

	# Candidate- and HR-typed text is escaped here; the template prints it as is.
	def e(value):
		return escape_html(cstr(value)) if value not in (None, "") else ""

	return frappe._dict(
		company=e(company.company_name),
		logo=company.company_logo or brand_logo(),
		company_address=[e(line) for line in _company_address(doc.company)],
		company_email=e(company.email),
		company_phone=e(company.phone_no),
		company_website=e(company.website),
		candidate_name=e(doc.applicant_name or applicant.applicant_name),
		first_name=e(profile.first_name or (doc.applicant_name or "").split(" ")[0]),
		candidate_email=e(doc.applicant_email or applicant.email_id),
		candidate_address=[e(line) for line in candidate_address],
		designation=e(doc.designation),
		position=e(position),
		department=e(department_label(doc.get("custom_department"))),
		branch=e(doc.get("custom_branch")),
		employment_type=e(doc.get("custom_employment_type")),
		offer_date=formatdate(doc.offer_date, "d MMMM yyyy") if doc.offer_date else "",
		joining_date=formatdate(doc.custom_joining_date, "d MMMM yyyy") if doc.get("custom_joining_date") else "",
		valid_till=formatdate(doc.custom_valid_till, "d MMMM yyyy") if doc.get("custom_valid_till") else "",
		ctc=e(fmt_money(ctc, currency=currency)) if ctc else "",
		ctc_words=e(money_in_words(ctc, currency)) if ctc else "",
		terms=[(e(row.offer_term), e(row.value)) for row in doc.get("offer_terms") or []],
		terms_html=sanitize_html(doc.terms or ""),
		signatory_name=e(s.offer_signatory_name),
		signatory_designation=e(s.offer_signatory_designation or _("Human Resources")),
		status=doc.status,
		accepted=doc.status == "Accepted" and doc.docstatus == 1,
		declined=doc.status == "Rejected" and doc.docstatus == 1,
		responded_on=formatdate(doc.custom_responded_on, "d MMMM yyyy") if doc.get("custom_responded_on") else "",
		is_draft=doc.docstatus == 0,
	)


# --------------------------------------------------------------- HTML / PDF


def offer_letter_body(doc):
	"""The print format's HTML for this offer (no page wrapper)."""
	name = settings().offer_print_format or DEFAULT_PRINT_FORMAT
	print_format = frappe.get_cached_doc("Print Format", name)
	body = frappe.render_template(print_format.html or "", {"doc": doc})
	if print_format.css:
		body = f"<style>{print_format.css}</style>{body}"
	return body


def _local_path(url_path):
	"""Disk path of /files/..., /private/files/... or /assets/... (None otherwise)."""
	site = frappe.get_site_path()
	roots = (
		("/files/", os.path.join(site, "public", "files")),
		("/private/files/", os.path.join(site, "private", "files")),
		("/assets/", os.path.join(frappe.local.sites_path, "assets")),
	)
	for prefix, root in roots:
		if url_path.startswith(prefix):
			root = os.path.realpath(root)
			path = os.path.realpath(os.path.join(root, url_path[len(prefix) :]))
			if (path == root or path.startswith(root + os.sep)) and os.path.isfile(path):
				return path
			# /assets/<app> are symlinks into apps/<app>/<app>/public
			if prefix == "/assets/":
				link = os.path.join(frappe.local.sites_path, "assets", url_path[len(prefix) :])
				if os.path.isfile(link):
					return link
	return None


def _pdf_fetcher():
	from weasyprint.urls import URLFetcher, URLFetcherResponse, URLFetchingError

	site_host = urlparse(get_url()).hostname

	class LocalFetcher(URLFetcher):
		"""Images / fonts / CSS only from this site's files on disk, never the network."""

		def fetch(self, url, headers=None):
			if url.startswith("data:"):
				return super().fetch(url, headers)
			parsed = urlparse(url)
			if parsed.hostname and parsed.hostname not in (site_host, "localhost", "127.0.0.1"):
				raise URLFetchingError(f"external resource skipped: {url}")
			path = _local_path(unquote(parsed.path))
			if not path:
				raise URLFetchingError(f"not found: {url}")
			with open(path, "rb") as handle:
				body = handle.read()
			mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
			return URLFetcherResponse(url, body, {"Content-Type": mime}, 200)

	return LocalFetcher()


PDF_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<style>
@font-face { font-family: "Inter"; font-weight: 400; src: url("/assets/frappe/css/fonts/inter/Inter-Regular.woff2"); }
@font-face { font-family: "Inter"; font-weight: 500; src: url("/assets/frappe/css/fonts/inter/Inter-Medium.woff2"); }
@font-face { font-family: "Inter"; font-weight: 600; src: url("/assets/frappe/css/fonts/inter/Inter-SemiBold.woff2"); }
@font-face { font-family: "Inter"; font-weight: 700; src: url("/assets/frappe/css/fonts/inter/Inter-Bold.woff2"); }
@page { size: A4; margin: 16mm 17mm 18mm 17mm;
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8pt "Inter", sans-serif; color: #8a94a6; } }
html, body { margin: 0; padding: 0; }
body { font-family: "Inter", "DejaVu Sans", Arial, sans-serif; }
</style></head><body>{body}</body></html>"""


def offer_letter_pdf(doc):
	from weasyprint import HTML

	html = PDF_PAGE.replace("{body}", offer_letter_body(doc))
	return HTML(string=html, base_url=get_url(), url_fetcher=_pdf_fetcher()).write_pdf()


@frappe.whitelist(methods=["GET"])
def download_offer_letter(name, download=0):
	"""Offer letter PDF for HR (Desk button)."""
	doc = frappe.get_doc("Job Offer", name)
	doc.check_permission("read")
	send_pdf(doc, download)


def send_pdf(doc, download=0):
	frappe.local.response.filename = f"Offer Letter {doc.name}.pdf"
	frappe.local.response.filecontent = offer_letter_pdf(doc)
	frappe.local.response.type = "download" if cint(download) else "pdf"
	if cint(download):
		frappe.local.response.content_type = "application/pdf"


# --------------------------------------------------------------- Employee


def _attach(file_url, doctype, name, file_name=None):
	if not file_url or frappe.db.exists(
		"File", {"file_url": file_url, "attached_to_doctype": doctype, "attached_to_name": name}
	):
		return
	source = frappe.db.get_value("File", {"file_url": file_url}, ["file_name", "folder"], as_dict=True) or {}
	try:
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": file_url,
				"file_name": file_name or source.get("file_name"),
				"attached_to_doctype": doctype,
				"attached_to_name": name,
				"folder": source.get("folder") or "Home/Attachments",
			}
		).insert(ignore_permissions=True)
	except frappe.PermissionError:
		# Frappe lets only a private file's owner re-attach it; a file HR
		# uploaded for the candidate stays on the Candidate Profile instead.
		frappe.clear_last_message()
		frappe.log_error(
			title=f"Careers: could not attach {file_url} to {doctype} {name}", message=frappe.get_traceback()
		)


def create_employee(offer, profile):
	"""Employee from the accepted offer and the candidate's profile, with the
	CV, ID proof and onboarding documents attached."""
	existing = frappe.db.get_value("Employee", {"job_applicant": offer.job_applicant}, "name")
	if existing:
		return existing

	opening = frappe.db.get_value("Job Applicant", offer.job_applicant, "job_title")
	opening_values = (
		frappe.db.get_value("Job Opening", opening, ["department", "location", "employment_type"], as_dict=True)
		if opening
		else None
	) or frappe._dict()
	currency = frappe.get_cached_value("Company", offer.company, "default_currency")

	emp = frappe.new_doc("Employee")
	emp.update(
		{
			"first_name": profile.first_name,
			"last_name": profile.last_name,
			"gender": profile.gender,
			"date_of_birth": profile.date_of_birth,
			"date_of_joining": offer.get("custom_joining_date") or nowdate(),
			"status": "Active",
			"company": offer.company,
			"designation": offer.designation,
			"department": offer.get("custom_department") or opening_values.department,
			"branch": offer.get("custom_branch") or opening_values.location,
			"employment_type": offer.get("custom_employment_type") or opening_values.employment_type,
			"job_applicant": offer.job_applicant,
			"cell_number": profile.phone,
			"personal_email": profile.email,
			"prefered_contact_email": "Personal Email",
			"current_address": "\n".join(
				p for p in (profile.address, ", ".join(x for x in (profile.current_city, profile.current_country) if x)) if p
			),
			"permanent_address": profile.permanent_address,
			"marital_status": profile.marital_status,
			"blood_group": profile.blood_group,
			"person_to_be_contacted": profile.emergency_contact_name,
			"emergency_phone_number": profile.emergency_contact_phone,
			"relation": profile.emergency_contact_relation,
			"bank_name": profile.bank_name,
			"bank_ac_no": profile.bank_account_no,
			"iban": profile.iban,
			"ctc": flt(offer.get("custom_ctc")) or None,
			"salary_currency": currency,
			"bio": profile.summary,
			"image": profile.photo,
		}
	)
	if profile.bank_account_no:
		emp.salary_mode = "Bank"
	if emp.meta.has_field("ifsc_code"):
		emp.ifsc_code = profile.ifsc_code
	if emp.meta.has_field("pan_number"):
		emp.pan_number = profile.pan_number or (profile.id_number if profile.id_type == "PAN Card" else None)
	if profile.id_type == "Passport":
		emp.passport_number = profile.id_number
		emp.valid_upto = profile.id_expiry

	for row in profile.get("education") or []:
		emp.append(
			"education",
			{
				"school_univ": row.institution,
				"qualification": row.qualification,
				"level": row.level if row.level in EDUCATION_LEVELS else None,
				"year_of_passing": row.year_of_passing,
				"class_per": row.score,
				"maj_opt_subj": row.specialisation,
			},
		)
	for row in profile.get("experience") or []:
		emp.append(
			"external_work_history",
			{
				"company_name": row.company,
				"designation": row.designation,
				"address": row.location,
				"total_experience": duration_label(row.from_date, row.to_date, cint(row.currently_working)),
			},
		)

	emp.flags.ignore_permissions = True
	emp.insert()

	_attach(profile.resume, "Employee", emp.name)
	_attach(profile.id_proof, "Employee", emp.name)
	for row in profile.get("documents") or []:
		if row.job_offer == offer.name:
			_attach(row.file, "Employee", emp.name)
	return emp.name
