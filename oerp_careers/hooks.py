app_name = "oerp_careers"
app_title = "OERP Careers"
app_publisher = "Faircode Next"
app_description = (
	"Candidate job portal (React, /careers) on HRMS recruitment: openings, applications, "
	"ATS shortlisting, interviews, feedback, offers and joining"
)
app_email = "dev@example.com"
app_license = "mit"

required_apps = ["hrms"]

# ---------------------------------------------------------------------------
# CANDIDATE PORTAL (React, built from ../careers, served at /careers)
# ---------------------------------------------------------------------------
#   www/careers.py   renders the built index.html with boot data
#   api.py           JSON API for the portal; every call is scoped to the
#                    signed-in candidate's own Candidate Profile
#   access.py        candidate users stay inside /careers
#   ats.py           CV text, ATS score, "shortlist top N" for HR
#   pipeline.py      candidate stage on Job Applicant, interview responses
#   offer.py         offer letter (print format + PDF), joining, Employee
website_route_rules = [{"from_route": "/careers/<path:app_path>", "to_route": "careers"}]

# HRMS's own job pages (/jobs, /jobs/<company>/<title>, the "Publish on
# Website" links) open the same opening in the portal. 302, not 301, so
# browsers do not cache it if this app is removed.
website_redirects = [
	{"source": "/jobs", "target": "/careers/openings", "redirect_http_status": 302},
	{"source": r"/jobs/(.+)", "target": r"/careers/jobs/\1", "redirect_http_status": 302},
]

# Candidates signing in on Frappe's /login land in the portal too.
role_home_page = {"Candidate": "careers"}

auth_hooks = ["oerp_careers.access.enforce_candidate_access"]

# candidates accept / decline offers on the portal (see overrides.py)
override_doctype_class = {"Job Offer": "oerp_careers.overrides.CareersJobOffer"}

doc_events = {
	"Job Applicant": {
		# candidate stage (Applied, Shortlisted, Interview, ...)
		"validate": "oerp_careers.pipeline.applicant_validate",
		# ATS score as soon as the application exists
		"after_insert": "oerp_careers.ats.applicant_after_insert",
	},
	"Interview": {
		# a new date or time asks the candidate to respond again
		"validate": "oerp_careers.pipeline.interview_validate",
		# also runs after HRMS's "Reschedule Interview" (db_set)
		"on_change": "oerp_careers.pipeline.interview_on_change",
		"after_delete": "oerp_careers.pipeline.interview_after_delete",
	},
	"Job Offer": {
		"validate": "oerp_careers.offer.offer_validate",
		"on_submit": "oerp_careers.offer.offer_on_submit",
		"on_change": "oerp_careers.pipeline.offer_on_change",
		"after_delete": "oerp_careers.pipeline.offer_after_delete",
	},
	"Employee": {
		# links the Job Offer to the Employee, also when HR creates it by hand
		"after_insert": "oerp_careers.pipeline.employee_after_insert",
		"after_delete": "oerp_careers.pipeline.employee_after_delete",
	},
}

doctype_js = {
	"Job Opening": "public/js/job_opening.js",
	"Job Applicant": "public/js/job_applicant.js",
	"Interview": "public/js/interview.js",
	"Job Offer": "public/js/job_offer.js",
}

# offer_letter_context(doc) in the "Candidate Offer Letter" print format
jinja = {"methods": ["oerp_careers.offer.offer_letter_context"]}

# Stops the install when a custom field of this app would replace one the
# site already has (also: bench --site <site> execute oerp_careers.preflight.run)
before_install = "oerp_careers.preflight.before_install"

# Candidate role, portal settings defaults, e-mail notifications (created
# once, HR may edit them afterwards). after_sync, not after_install: on
# install Frappe imports the custom fields (fixtures) after after_install,
# and four notifications need those fields.
after_sync = "oerp_careers.install.after_sync"
after_migrate = "oerp_careers.install.after_migrate"

# Custom fields on Job Opening, Job Applicant, Interview and Job Offer,
# exported with  bench --site <site> export-fixtures --app oerp_careers
fixtures = [
	{"dt": "Custom Field", "filters": [["module", "=", "OERP Careers"]]},
]
