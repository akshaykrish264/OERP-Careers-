"""Demo data for the careers portal, tagged "Sample Data".

	bench --site <site> execute oerp_careers.sample_data.create
	bench --site <site> execute oerp_careers.sample_data.remove

create() adds branches, skills, interview rounds, offer terms, six job
openings (one closed) and eight fictional candidates (@example.com, no
password) whose applications sit at different stages, so every screen of
the portal and every HR step has something to show. Dates are relative to
the day it runs. The applications go through the same code as the portal
(oerp_careers.api), run as each candidate.

Candidates have no password. To sign in as one:
	bench --site <site> set-password priya.menon@example.com

remove() deletes only careers records it created (tag "Sample Data" or an
@example.com candidate); other "Sample Data" records on the site are left alone.
"""

import frappe
from frappe.utils import add_days, add_to_date, get_datetime, getdate, now_datetime, nowdate

from oerp_careers import api, pipeline
from oerp_careers.utils import CANDIDATE_ROLE, PROFILE

TAG = "Sample Data"
DOMAIN = "example.com"
INTERVIEWER = "Administrator"

BRANCHES = ("Mumbai", "Chennai", "Jamnagar")
DESIGNATIONS = ("HSE Officer", "Procurement Executive")
SKILLS = (
	"Process Design",
	"HAZOP",
	"Aspen HYSYS",
	"Process Simulation",
	"Refinery Operations",
	"Python",
	"Frappe Framework",
	"JavaScript",
	"MariaDB",
	"React",
	"NEBOSH",
	"Permit to Work",
	"Incident Investigation",
	"ISO 45001",
	"Vendor Management",
	"ERPNext",
	"Negotiation",
	"Excel",
	"Communication",
	"Problem Solving",
	"Drilling Operations",
	"Well Control",
)
INTERVIEW_TYPES = ("Technical", "HR", "Managerial")
ROUNDS = (
	("Process Engineering - Technical", "Engineer", "Technical", ("Process Design", "HAZOP", "Aspen HYSYS")),
	("Software - Technical", "Software Developer", "Technical", ("Python", "Frappe Framework", "JavaScript")),
	("HSE - Technical", "HSE Officer", "Technical", ("NEBOSH", "Permit to Work", "Incident Investigation")),
	("Procurement - Technical", "Procurement Executive", "Technical", ("Vendor Management", "ERPNext", "Negotiation")),
	("HR Round", None, "HR", ("Communication", "Problem Solving")),
)
OFFER_TERMS = (
	("Probation period", "6 months from the date of joining."),
	("Notice period", "30 days during probation, 60 days after confirmation."),
	("Working hours", "Monday to Saturday, 9:30 AM to 6:00 PM, or as per site shift roster."),
	("Leave", "As per the company leave policy."),
)
TERMS_TITLE = "Employment Offer - Standard Terms"
TERMS_HTML = (
	"<ol>"
	"<li>This offer is subject to satisfactory background and reference checks.</li>"
	"<li>Please bring the originals of all documents uploaded on the careers portal on your first day.</li>"
	"<li>You will keep company information confidential during and after your employment.</li>"
	"<li>The offer may be withdrawn if any information you gave is found to be incorrect.</li>"
	"</ol>"
)
TEMPLATE = "Standard Offer Terms"


def _jd(about, duties, needs, offer):
	li = lambda items: "".join(f"<li>{i}</li>" for i in items)  # noqa: E731
	return (
		f"<h3>About the role</h3><p>{about}</p>"
		f"<h3>What you will do</h3><ul>{li(duties)}</ul>"
		f"<h3>What you need</h3><ul>{li(needs)}</ul>"
		f"<h3>What we offer</h3><ul>{li(offer)}</ul>"
	)


OFFER_PERKS = (
	"Group medical insurance for you and your family",
	"Provident fund and gratuity as per law",
	"Training budget and certification support",
)

# key, title, designation, department, branch, work mode, level, min yrs, salary (yearly), vacancies, posted/closes (days), skills, description
OPENINGS = (
	(
		"process",
		"Senior Process Engineer",
		"Engineer",
		"Production",
		"Jamnagar",
		"On-site",
		"Senior",
		6,
		(1800000, 2600000),
		2,
		(-20, 25),
		(("Process Design", 1), ("HAZOP", 1), ("Aspen HYSYS", 1), ("Process Simulation", 0), ("Refinery Operations", 0)),
		_jd(
			"Own process design and optimisation for crude and secondary units at our Jamnagar site.",
			(
				"Prepare and review process design packages, PFDs and heat and material balances",
				"Lead HAZOP and other process safety studies",
				"Run steady-state simulations to improve yield and energy use",
				"Support operations during start-ups, shutdowns and troubleshooting",
			),
			(
				"B.E. / B.Tech in Chemical Engineering",
				"6+ years in refinery or petrochemical process engineering",
				"Hands-on Aspen HYSYS and HAZOP experience",
			),
			OFFER_PERKS,
		),
	),
	(
		"developer",
		"ERPNext Software Developer",
		"Software Developer",
		"Research & Development",
		"Mumbai",
		"Hybrid",
		"Mid Level",
		3,
		(900000, 1500000),
		2,
		(-15, 30),
		(("Python", 1), ("Frappe Framework", 1), ("JavaScript", 1), ("MariaDB", 0), ("React", 0)),
		_jd(
			"Build and maintain the ERPNext apps that run our procurement, HR and plant operations.",
			(
				"Develop custom Frappe apps, reports and integrations",
				"Build portal screens in React",
				"Write tests and review code with the team",
				"Support users and fix issues in production",
			),
			(
				"3+ years of Python, including 1+ year on the Frappe Framework or ERPNext",
				"Good JavaScript; React is a plus",
				"Working knowledge of SQL (MariaDB)",
			),
			OFFER_PERKS + ("Two days a week from home",),
		),
	),
	(
		"hse",
		"HSE Officer",
		"HSE Officer",
		"Operations",
		"Jamnagar",
		"On-site",
		"Mid Level",
		3,
		(600000, 900000),
		1,
		(-25, 20),
		(("NEBOSH", 1), ("Permit to Work", 1), ("Incident Investigation", 1), ("ISO 45001", 0)),
		_jd(
			"Keep our people and plant safe by running the site HSE programme day to day.",
			(
				"Run the permit to work system and toolbox talks",
				"Inspect work sites and follow up on unsafe acts and conditions",
				"Investigate incidents and near misses and track actions",
				"Prepare HSE reports for management and audits",
			),
			(
				"NEBOSH IGC or equivalent",
				"3+ years as a safety officer in oil and gas, chemicals or heavy construction",
				"Willing to work in shifts at the plant",
			),
			OFFER_PERKS,
		),
	),
	(
		"procurement",
		"Procurement Executive",
		"Procurement Executive",
		"Purchase",
		"Mumbai",
		"On-site",
		"Entry Level",
		2,
		(500000, 800000),
		1,
		(-12, 18),
		(("Vendor Management", 1), ("ERPNext", 1), ("Negotiation", 1), ("Excel", 0)),
		_jd(
			"Buy the materials and services our plants need, on time and at the right price.",
			(
				"Raise RFQs, compare supplier quotations and place purchase orders",
				"Follow up deliveries with suppliers and stores",
				"Maintain supplier records and ratings in ERPNext",
			),
			(
				"Any graduate; supply chain qualification is a plus",
				"2+ years in purchasing, ideally industrial or MRO items",
				"Good Excel and negotiation skills",
			),
			OFFER_PERKS,
		),
	),
	(
		"instrument",
		"Instrumentation Technician",
		"Engineer",
		"Operations",
		"Chennai",
		"On-site",
		"Entry Level",
		1,
		(350000, 550000),
		3,
		(-4, 35),
		(("Problem Solving", 1), ("Permit to Work", 0)),
		_jd(
			"Maintain and calibrate field instruments and control loops at our Chennai terminal.",
			(
				"Calibrate transmitters, gauges and control valves",
				"Carry out preventive maintenance as per the schedule",
				"Support shift operations with breakdown repairs",
			),
			("Diploma in Instrumentation or Electronics", "1+ year of plant experience (freshers with internships may apply)"),
			OFFER_PERKS,
		),
	),
	(
		"drilling",
		"Drilling Engineer",
		"Engineer",
		"Operations",
		"Mumbai",
		"On-site",
		"Senior",
		5,
		(2000000, 2800000),
		1,
		(-60, -10),
		(("Drilling Operations", 1), ("Well Control", 1)),
		_jd(
			"Plan and supervise offshore drilling campaigns.",
			("Prepare drilling programmes", "Supervise rig operations"),
			("IWCF Level 4", "5+ years offshore"),
			OFFER_PERKS,
		),
	),
)

# email, first, last, gender, dob, phone, city, headline, employer, notice, current, expected, id (type, number, expiry), skills, experience, education, summary, linkedin
CANDIDATES = (
	dict(
		key="priya",
		first="Priya",
		last="Menon",
		gender="Female",
		dob="1991-04-12",
		phone="+91 98470 11223",
		city="Kochi",
		headline="Process Engineer, refinery and petrochemical units",
		employer="Westcoast Refining Co.",
		notice=60,
		current=1850000,
		expected=2400000,
		id=("PAN Card", "ABCPM1234F", None),
		skills=(
			("Process Design", "Expert", 7),
			("HAZOP", "Advanced", 5),
			("Aspen HYSYS", "Advanced", 6),
			("Process Simulation", "Advanced", 6),
			("Refinery Operations", "Expert", 7),
		),
		experience=(
			("Westcoast Refining Co.", "Senior Process Engineer", "2020-06-01", None, "Kochi", "Process design and optimisation for the crude and hydrocracker units; led 4 HAZOP studies."),
			("Sunrise Petrochem Pvt Ltd", "Process Engineer", "2017-07-01", "2020-05-31", "Vadodara", "Simulation and debottlenecking of the aromatics plant in Aspen HYSYS."),
		),
		education=(("B.Tech Chemical Engineering", "Graduate", "State Institute of Technology, Kochi", "Chemical Engineering", 2013, "8.4 CGPA"),),
		summary="Chemical engineer with 7+ years in refinery process design, HAZOP and Aspen HYSYS simulation.",
		linkedin="https://www.linkedin.com/in/priya-menon-sample",
	),
	dict(
		key="arjun",
		first="Arjun",
		last="Nair",
		gender="Male",
		dob="1995-09-03",
		phone="+91 98861 44120",
		city="Bengaluru",
		headline="ERPNext developer (Python, Frappe, React)",
		employer="Nimbus Business Apps Pvt Ltd",
		notice=30,
		current=1000000,
		expected=1350000,
		id=("Aadhaar", "4821 7730 5512", None),
		skills=(("Python", "Advanced", 4), ("Frappe Framework", "Advanced", 3), ("JavaScript", "Advanced", 4), ("MariaDB", "Intermediate", 3), ("React", "Intermediate", 2)),
		experience=(
			("Nimbus Business Apps Pvt Ltd", "Software Engineer", "2021-01-04", None, "Bengaluru", "Custom ERPNext apps for manufacturing clients: stock, quality and HR."),
			("Brightline Software", "Junior Developer", "2019-07-01", "2020-12-31", "Kochi", "Python and Django web apps."),
		),
		education=(("B.E. Computer Science", "Graduate", "City College of Engineering, Bengaluru", "Computer Science", 2017, "7.9 CGPA"),),
		summary="Python developer with 4 years of Frappe/ERPNext customisation and React front ends.",
		linkedin="https://www.linkedin.com/in/arjun-nair-sample",
	),
	dict(
		key="karthik",
		first="Karthik",
		last="Raj",
		gender="Male",
		dob="1997-01-22",
		phone="+91 94440 77310",
		city="Chennai",
		headline="Full-stack developer, Python and JavaScript",
		employer="Kovai Tech Labs",
		notice=45,
		current=750000,
		expected=1100000,
		id=("Aadhaar", "7310 2264 9081", None),
		skills=(("Python", "Advanced", 3), ("JavaScript", "Advanced", 3), ("Frappe Framework", "Intermediate", 1), ("React", "Advanced", 2)),
		experience=(("Kovai Tech Labs", "Developer", "2022-03-01", None, "Chennai", "React dashboards and Python APIs; one ERPNext implementation."),),
		education=(("B.Tech Information Technology", "Graduate", "Anna Nagar Institute of Technology", "Information Technology", 2019, "8.1 CGPA"),),
		summary="Full-stack developer, 3 years, React and Python; growing into ERPNext.",
		linkedin=None,
	),
	dict(
		key="fatima",
		first="Fatima",
		last="Shaikh",
		gender="Female",
		dob="1993-11-30",
		phone="+91 98250 66914",
		city="Vadodara",
		headline="HSE professional, NEBOSH certified",
		employer="Gujarat Chemfab Ltd",
		notice=30,
		current=620000,
		expected=800000,
		id=("Passport", "P4829163", "2031-05-14"),
		skills=(("NEBOSH", "Advanced", 5), ("Permit to Work", "Expert", 6), ("Incident Investigation", "Advanced", 5), ("ISO 45001", "Intermediate", 3)),
		experience=(
			("Gujarat Chemfab Ltd", "Safety Officer", "2019-02-01", None, "Vadodara", "Runs the permit to work system for a 600-person chemical plant."),
			("Apex Infra Projects", "Junior Safety Officer", "2017-06-01", "2019-01-31", "Surat", "Site safety for refinery construction."),
		),
		education=(
			("B.Sc. Chemistry", "Graduate", "Maharaja College, Vadodara", "Chemistry", 2015, "72%"),
			("NEBOSH International General Certificate", "Diploma", "NEBOSH", "Occupational Health and Safety", 2017, "Credit"),
		),
		summary="Safety officer with 7 years in chemical plants and refinery construction. NEBOSH IGC.",
		linkedin="https://www.linkedin.com/in/fatima-shaikh-sample",
	),
	dict(
		key="rahul",
		first="Rahul",
		last="Verma",
		gender="Male",
		dob="1989-07-08",
		phone="+91 98220 31876",
		city="Pune",
		headline="Production engineer, petrochemicals",
		employer="Deccan Polymers",
		notice=90,
		current=1600000,
		expected=2200000,
		id=("PAN Card", "BQRPV5678K", None),
		skills=(("Refinery Operations", "Advanced", 8), ("Process Design", "Intermediate", 3), ("Excel", "Advanced", 8), ("Permit to Work", "Intermediate", 4)),
		experience=(("Deccan Polymers", "Production Engineer", "2015-08-01", None, "Pune", "Shift in-charge for the polymer plant; production planning."),),
		education=(("B.E. Chemical Engineering", "Graduate", "Pune Engineering College", "Chemical Engineering", 2011, "68%"),),
		summary="Production engineer with 9 years of plant operations.",
		linkedin=None,
	),
	dict(
		key="sneha",
		first="Sneha",
		last="Iyer",
		gender="Female",
		dob="1998-02-17",
		phone="+91 99200 45127",
		city="Mumbai",
		headline="Procurement executive, industrial and MRO buying",
		employer="Harbour Engineering Supplies",
		notice=30,
		current=480000,
		expected=650000,
		id=("Aadhaar", "5127 9902 3346", None),
		skills=(("Vendor Management", "Intermediate", 3), ("Negotiation", "Intermediate", 3), ("Excel", "Advanced", 4), ("ERPNext", "Beginner", 1)),
		experience=(("Harbour Engineering Supplies", "Purchase Executive", "2021-06-01", None, "Mumbai", "RFQs, quotation comparison and purchase orders for MRO items."),),
		education=(("B.Com", "Graduate", "Western Suburbs College, Mumbai", "Commerce", 2019, "74%"),),
		summary="Purchase executive, 3 years in industrial and MRO buying.",
		linkedin=None,
	),
	dict(
		key="ananya",
		first="Ananya",
		last="Das",
		gender="Female",
		dob="1996-05-25",
		phone="+91 98300 58214",
		city="Mumbai",
		headline="Procurement and vendor management",
		employer="Eastern Pipes and Fittings",
		notice=30,
		current=560000,
		expected=750000,
		id=("PAN Card", "CKZPD4412M", None),
		skills=(("Vendor Management", "Advanced", 4), ("ERPNext", "Intermediate", 2), ("Negotiation", "Advanced", 4), ("Excel", "Advanced", 4)),
		experience=(("Eastern Pipes and Fittings", "Procurement Officer", "2020-08-01", None, "Kolkata", "Vendor development and purchase orders in ERPNext."),),
		education=(("BBA Supply Chain", "Graduate", "Lake City Business School, Kolkata", "Supply Chain", 2018, "7.6 CGPA"),),
		summary="Procurement officer with 4 years of vendor management in ERPNext.",
		linkedin=None,
	),
	dict(
		key="vikram",
		first="Vikram",
		last="Singh",
		gender="Male",
		dob="1999-12-05",
		phone="+91 98110 22457",
		city=None,
		headline=None,
		employer=None,
		notice=None,
		current=None,
		expected=None,
		id=None,
		skills=(),
		experience=(),
		education=(),
		summary=None,
		linkedin=None,
	),
)


# ---------------------------------------------------------------- helpers


def _email(c):
	return f"{c['first']}.{c['last']}@{DOMAIN}".lower()


def _tag(doctype, name):
	frappe.get_doc(doctype, name).add_tag(TAG)


def _ensure(doctype, name, values=None, newname=None):
	if frappe.db.exists(doctype, name):
		return name
	doc = frappe.get_doc({"doctype": doctype, **(values or {})})
	if newname:
		doc.name = newname
		doc.flags.name_set = True
	doc.insert(ignore_permissions=True)
	_tag(doctype, doc.name)
	return doc.name


def _pdf(html):
	from weasyprint import HTML

	css = "<style>@page{size:A4;margin:16mm}body{font-family:'DejaVu Sans',Arial,sans-serif;font-size:10.5pt;color:#1f2933;line-height:1.45}h1{font-size:20pt;margin:0;color:#0f1e3d}h2{font-size:11pt;text-transform:uppercase;letter-spacing:.06em;color:#1d4ed8;border-bottom:1px solid #dfe5ee;padding-bottom:3px;margin:16px 0 6px}.muted{color:#5f6b7a}ul{margin:4px 0 0 18px;padding:0}</style>"
	return HTML(string=css + html).write_pdf()


def _cv_html(c, email):
	e = frappe.utils.escape_html
	skills = ", ".join(e(s[0]) for s in c["skills"])
	jobs = "".join(
		f"<p><b>{e(x[1])}</b>, {e(x[0])} <span class='muted'>({e(x[2][:7])} to {e(x[3][:7]) if x[3] else 'present'}, {e(x[4])})</span><br>{e(x[5])}</p>"
		for x in c["experience"]
	)
	edu = "".join(f"<p><b>{e(x[0])}</b>, {e(x[2])} ({x[4]}), {e(x[5])}</p>" for x in c["education"])
	return (
		f"<h1>{e(c['first'])} {e(c['last'])}</h1>"
		f"<p class='muted'>{e(c['headline'] or '')}<br>{e(email)} | {e(c['phone'])} | {e(c['city'] or '')}, India</p>"
		f"<h2>Summary</h2><p>{e(c['summary'] or '')}</p>"
		f"<h2>Skills</h2><p>{skills}</p>"
		f"<h2>Experience</h2>{jobs}"
		f"<h2>Education</h2>{edu}"
		"<p class='muted' style='margin-top:24px'>Sample CV generated for the careers portal demo.</p>"
	)


def _attach_private(user, profile, file_name, content, field=None):
	"""A private file on the profile, uploaded as the candidate (as the portal does)."""
	return _as(user, _insert_file, profile, file_name, content, field)


def _insert_file(profile, file_name, content, field=None):
	doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"content": content,
			"is_private": 1,
			"attached_to_doctype": PROFILE,
			"attached_to_name": profile,
			"attached_to_field": field,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.file_url


def _as(user, fn, *args, **kwargs):
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user("Administrator")


def _backdate(doctype, name, days_ago, hour=10):
	when = add_to_date(get_datetime(f"{add_days(nowdate(), -days_ago)} {hour:02d}:15:00"), seconds=0)
	frappe.db.set_value(doctype, name, "creation", when, update_modified=False)


# ---------------------------------------------------------------- masters


def _masters():
	for branch in BRANCHES:
		_ensure("Branch", branch, {"branch": branch})
	for designation in DESIGNATIONS:
		_ensure("Designation", designation, {"designation_name": designation})
	for skill in SKILLS:
		_ensure("Skill", skill, {"skill_name": skill})
	for kind in INTERVIEW_TYPES:
		_ensure("Interview Type", kind, {"description": f"{kind} interview"}, newname=kind)
	for name, designation, kind, skills in ROUNDS:
		_ensure(
			"Interview Round",
			name,
			{
				"round_name": name,
				"designation": designation,
				"interview_type": kind,
				"expected_average_rating": 0.7,
				"expected_skill_set": [{"skill": s} for s in skills],
				"interviewers": [{"user": INTERVIEWER}],
			},
		)
	for term, _value in OFFER_TERMS:
		_ensure("Offer Term", term, {"offer_term": term})
	_ensure("Job Offer Term Template", TEMPLATE, {"title": TEMPLATE, "offer_terms": [{"offer_term": t, "value": v} for t, v in OFFER_TERMS]})
	_ensure("Terms and Conditions", TERMS_TITLE, {"title": TERMS_TITLE, "terms": TERMS_HTML})


def _department(company, label):
	abbr = frappe.get_cached_value("Company", company, "abbr")
	name = f"{label} - {abbr}"
	return name if frappe.db.exists("Department", name) else None


def _openings(company):
	names = {}
	now = now_datetime()
	for key, title, designation, dept, branch, mode, level, years, salary, vacancies, (posted, closes), skills, html in OPENINGS:
		existing = frappe.db.get_value("Job Opening", {"job_title": title, "company": company}, "name")
		if existing:
			names[key] = existing
			continue
		closed = closes < 0
		doc = frappe.get_doc(
			{
				"doctype": "Job Opening",
				"job_title": title,
				"company": company,
				"designation": designation,
				"department": _department(company, dept),
				"location": branch,
				"employment_type": "Full-time",
				"status": "Open",
				"publish": 1,
				"posted_on": add_to_date(now, days=posted),
				"closes_on": add_days(nowdate(), closes) if not closed else add_days(nowdate(), -5),
				"planned_vacancies": vacancies,
				"currency": frappe.get_cached_value("Company", company, "default_currency"),
				"lower_range": salary[0],
				"upper_range": salary[1],
				"salary_per": "Year",
				"publish_salary_range": 1,
				"publish_applications_received": 1 if key == "developer" else 0,
				"description": html,
				"custom_work_mode": mode,
				"custom_experience_level": level,
				"custom_min_experience": years,
				"custom_shortlist_limit": 3,
				"custom_min_ats_score": 40,
				"custom_required_skills": [{"skill": s, "importance": "Must Have" if must else "Nice to Have"} for s, must in skills],
			}
		)
		if closed:
			doc.closes_on = None
		doc.insert(ignore_permissions=True)
		if closed:
			doc.status = "Closed"
			doc.closed_on = add_days(nowdate(), closes)
			doc.save(ignore_permissions=True)
		_tag("Job Opening", doc.name)
		names[key] = doc.name
	return names


# ------------------------------------------------------------- candidates


def _candidate(c):
	email = _email(c)
	if frappe.db.exists("User", email):
		return frappe.db.get_value(PROFILE, {"user": email})
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": c["first"],
			"last_name": c["last"],
			"user_type": "Website User",
			"send_welcome_email": 0,
			"enabled": 1,
			"roles": [{"role": CANDIDATE_ROLE}],
		}
	)
	user.flags.ignore_permissions = True
	user.flags.no_welcome_mail = True
	user.insert()

	profile = frappe.get_doc(
		{
			"doctype": PROFILE,
			"user": email,
			"first_name": c["first"],
			"last_name": c["last"],
			"phone": c["phone"],
			"gender": c["gender"],
			"date_of_birth": c["dob"],
			"nationality": "India",
			"current_city": c["city"],
			"current_country": "India" if c["city"] else None,
			"linkedin": c["linkedin"],
			"headline": c["headline"],
			"current_employer": c["employer"],
			"notice_period_days": c["notice"],
			"salary_currency": "INR" if c["expected"] else None,
			"current_salary": c["current"],
			"expected_salary": c["expected"],
			"summary": c["summary"],
			"id_type": c["id"][0] if c["id"] else None,
			"id_number": c["id"][1] if c["id"] else None,
			"id_expiry": c["id"][2] if c["id"] else None,
			"skills": [{"skill": s, "level": lvl, "years": y} for s, lvl, y in c["skills"]],
			"experience": [
				{"company": x[0], "designation": x[1], "from_date": x[2], "to_date": x[3], "currently_working": 0 if x[3] else 1, "location": x[4], "description": x[5]}
				for x in c["experience"]
			],
			"education": [
				{"qualification": x[0], "level": x[1], "institution": x[2], "specialisation": x[3], "year_of_passing": x[4], "score": x[5]}
				for x in c["education"]
			],
		}
	)
	profile.insert(ignore_permissions=True)
	_tag(PROFILE, profile.name)

	if c["skills"]:
		slug = f"{c['first']}-{c['last']}".lower()
		profile.resume = _attach_private(email, profile.name, f"{slug}-cv.pdf", _pdf(_cv_html(c, email)), "resume")
		profile.resume_updated_on = now_datetime()
		if c["id"]:
			profile.id_proof = _attach_private(
				email,
				profile.name,
				f"{slug}-{c['id'][0].lower().replace(' ', '-')}.pdf",
				_pdf(f"<h1>{c['id'][0]}</h1><p>{c['first']} {c['last']}</p><p>No. {c['id'][1]}</p><p class='muted'>SAMPLE DOCUMENT, NOT A REAL ID</p>"),
				"id_proof",
			)
		profile.save(ignore_permissions=True)
	return profile.name


# -------------------------------------------------------------- pipelines


def _apply(c, opening, days_ago, cover=None):
	result = _as(_email(c), api.apply, opening, cover_letter=cover)
	_backdate("Job Applicant", result["name"], days_ago)
	return result["name"]


def _interview(applicant, round_name, day, start, end, mode, link=None, location=None, instructions=None):
	doc = frappe.get_doc(
		{
			"doctype": "Interview",
			"job_applicant": applicant,
			"interview_round": round_name,
			"scheduled_on": add_days(nowdate(), day),
			"from_time": start,
			"to_time": end,
			"status": "Pending",
			"interview_details": [{"interviewer": INTERVIEWER}],
			"custom_interview_mode": mode,
			"custom_meeting_link": link,
			"custom_location": location,
			"custom_instructions": instructions,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _result(interview, result, ratings, comment, shared_text=None):
	"""Interviewer feedback, then HR records the result (and shares it)."""
	doc = frappe.get_doc("Interview", interview)
	round_skills = [r.skill for r in frappe.get_doc("Interview Round", doc.interview_round).expected_skill_set]
	feedback = frappe.get_doc(
		{
			"doctype": "Interview Feedback",
			"interview": interview,
			"interview_round": doc.interview_round,
			"job_applicant": doc.job_applicant,
			"interviewer": INTERVIEWER,
			"result": result,
			"feedback": comment,
			"skill_assessment": [{"skill": s, "rating": r} for s, r in zip(round_skills, ratings)],
		}
	)
	feedback.insert(ignore_permissions=True)
	feedback.submit()
	doc.reload()
	doc.status = result
	if shared_text:
		doc.custom_share_feedback = 1
		doc.custom_candidate_feedback = shared_text
	doc.save(ignore_permissions=True)
	doc.submit()


def _shortlist(applicant, days_ago):
	"""HR shortlisted the applicant `days_ago` days back (before the interviews)."""
	pipeline.set_shortlisted(applicant, 1)
	when = get_datetime(f"{add_days(nowdate(), -days_ago)} 16:30:00")
	frappe.db.set_value("Job Applicant", applicant, "custom_shortlisted_on", when, update_modified=False)


def _offer(applicant, company, days_ago, joining_in, ctc):
	app = frappe.get_doc("Job Applicant", applicant)
	doc = frappe.get_doc(
		{
			"doctype": "Job Offer",
			"job_applicant": applicant,
			"applicant_name": app.applicant_name,
			"applicant_email": app.email_id,
			"designation": app.designation,
			"company": company,
			"status": "Awaiting Response",
			"offer_date": add_days(nowdate(), -days_ago),
			"custom_joining_date": add_days(nowdate(), joining_in),
			"custom_ctc": ctc,
			"job_offer_term_template": TEMPLATE,
			"offer_terms": [{"offer_term": t, "value": v} for t, v in OFFER_TERMS],
			"select_terms": TERMS_TITLE,
			"terms": TERMS_HTML,
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc.name


def _pipelines(company, op, cand):
	C = {c["key"]: c for c in CANDIDATES}

	# Priya: two rounds cleared (feedback shared), selected, offer waiting for her reply
	priya = _apply(C["priya"], op["process"], 16, "I have led process design and HAZOP studies for crude and hydrocracker units for 7 years.")
	_shortlist(priya, 13)
	iv = _interview(priya, "Process Engineering - Technical", -9, "10:00", "11:00", "Video Call", link="https://meet.example.com/process-tech-1")
	_result(iv, "Cleared", (0.9, 0.8, 0.8), "Strong on design basis and HAZOP facilitation.", "Very good technical depth, especially on HAZOP. Brush up on recent HYSYS dynamic modelling.")
	iv = _interview(priya, "HR Round", -5, "15:00", "15:30", "Phone Call")
	_result(iv, "Cleared", (0.8, 0.8), "Good communication, relocation to Jamnagar confirmed.", "Clear and confident communication. You confirmed you can relocate to Jamnagar.")
	pipeline.set_selected(priya, 1)
	_offer(priya, company, 2, 30, 2400000)

	# Rahul: technical round not cleared (feedback shared); a second application is open
	rahul = _apply(C["rahul"], op["process"], 14)
	_shortlist(rahul, 11)
	iv = _interview(rahul, "Process Engineering - Technical", -7, "11:30", "12:30", "In Person", location="OERP Jamnagar site office, Gate 2")
	_result(iv, "Rejected", (0.5, 0.4, 0.3), "Operations background; limited design and simulation work.", "Good plant operations knowledge. The role needs more hands-on process design and HYSYS simulation.")
	app = frappe.get_doc("Job Applicant", rahul)
	app.status = "Rejected"
	app.save(ignore_permissions=True)
	_apply(C["rahul"], op["hse"], 3)

	# Fatima: hired (offer accepted, documents and joining details submitted, Employee created)
	fatima = _apply(C["fatima"], op["hse"], 20, "NEBOSH certified safety officer with 7 years in chemical plants.")
	_shortlist(fatima, 18)
	iv = _interview(fatima, "HSE - Technical", -15, "10:00", "11:00", "In Person", location="OERP Jamnagar site office, Gate 2")
	_result(iv, "Cleared", (0.9, 0.9, 0.8), "Excellent on permit to work.", "Excellent understanding of permit to work and incident investigation.")
	iv = _interview(fatima, "HR Round", -12, "14:00", "14:30", "Video Call", link="https://meet.example.com/hr-fatima")
	_result(iv, "Cleared", (0.9, 0.8), "Good fit.")
	pipeline.set_selected(fatima, 1)
	offer = _offer(fatima, company, 6, 14, 820000)
	email = _email(C["fatima"])
	_as(email, api.respond_offer, offer, "accept", "Thank you, happy to join on the proposed date.")
	profile = frappe.get_doc(PROFILE, cand["fatima"])
	for row in frappe.get_cached_doc("Candidate Portal Settings").onboarding_documents:
		if not row.mandatory:
			continue
		slug = row.document_type.lower().replace(" ", "-")
		url = _attach_private(email, profile.name, f"fatima-shaikh-{slug}.pdf", _pdf(f"<h1>{row.document_type}</h1><p>Fatima Shaikh</p><p class='muted'>SAMPLE DOCUMENT</p>"))
		profile.append("documents", {"document_type": row.document_type, "file": url, "job_offer": offer, "status": "Verified", "uploaded_on": now_datetime()})
	profile.save(ignore_permissions=True)
	_as(
		email,
		api.submit_joining,
		offer,
		{
			"marital_status": "Single",
			"blood_group": "B+",
			"permanent_address": "14 Alkapuri Society, Vadodara 390007, Gujarat, India",
			"pan_number": "DMQPS7781L",
			"emergency_contact_name": "Ayesha Shaikh",
			"emergency_contact_phone": "+91 98250 11002",
			"emergency_contact_relation": "Sister",
			"bank_name": "Sample Bank",
			"bank_account_no": "000123456789",
			"ifsc_code": "SMPL0001234",
		},
	)

	# Ananya: selected, declined the offer (HR can revise and resend, or pick the next candidate)
	ananya = _apply(C["ananya"], op["procurement"], 11)
	_shortlist(ananya, 10)
	iv = _interview(ananya, "Procurement - Technical", -8, "10:30", "11:30", "Video Call", link="https://meet.example.com/proc-tech")
	_result(iv, "Cleared", (0.8, 0.7, 0.8), "Good vendor development experience.", "Good supplier negotiation examples and ERPNext buying experience.")
	pipeline.set_selected(ananya, 1)
	offer = _offer(ananya, company, 4, 21, 720000)
	_as(_email(C["ananya"]), api.respond_offer, offer, "reject", "I have accepted another offer closer to home. Thank you for the opportunity.")

	# Sneha: just applied
	_apply(C["sneha"], op["procurement"], 1, "Three years of RFQs and purchase orders for MRO items.")

	# Arjun: shortlisted, interview next week waiting for his response
	arjun = _apply(C["arjun"], op["developer"], 9, "I build custom Frappe apps and React portals for manufacturing clients.")
	_shortlist(arjun, 6)
	_interview(
		arjun,
		"Software - Technical",
		3,
		"11:00",
		"12:00",
		"Video Call",
		link="https://meet.example.com/erpnext-dev-tech",
		instructions="Please keep your camera on. We will ask you to walk through a Frappe app you built.",
	)

	# Karthik: shortlisted, asked HR to reschedule his interview
	karthik = _apply(C["karthik"], op["developer"], 7)
	_shortlist(karthik, 5)
	iv = _interview(karthik, "Software - Technical", 2, "15:00", "16:00", "In Person", location="OERP Mumbai office, 4th floor, Andheri East", instructions="Bring a government photo ID for the visitor pass.")
	_as(_email(C["karthik"]), api.respond_interview, iv, "reschedule", reason="I have a certification exam that afternoon.", preferred_date=add_days(nowdate(), 4), preferred_time="11:00")


# ---------------------------------------------------------------- entry


def create():
	"""Load the careers demo data (once)."""
	frappe.only_for("System Manager")
	if frappe.db.exists("User", _email(CANDIDATES[0])):
		print("Careers sample data is already loaded. Run oerp_careers.sample_data.remove first to reload it.")
		return
	company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
	started = now_datetime()
	frappe.flags.mute_emails = True
	try:
		_masters()
		openings = _openings(company)
		candidates = {c["key"]: _candidate(c) for c in CANDIDATES}
		_pipelines(company, openings, candidates)
		for name in frappe.get_all("Job Applicant", filters={"email_id": ["like", f"%@{DOMAIN}"]}, pluck="name"):
			pipeline.refresh_stage(name)
	finally:
		frappe.flags.mute_emails = False
	# notification mails to the fictional candidates (and HR) queued by this run
	queued = frappe.get_all(
		"Email Queue",
		filters={
			"creation": [">=", started],
			"reference_doctype": ["in", ["Job Applicant", "Interview", "Job Offer", "Interview Feedback", "Employee", "User"]],
		},
		pluck="name",
	)
	if queued:
		frappe.db.delete("Email Queue Recipient", {"parent": ["in", queued]})
		frappe.db.delete("Email Queue", {"name": ["in", queued]})
	frappe.db.commit()
	print(f"Careers sample data loaded: {len(openings)} job openings, {len(CANDIDATES)} candidates.")


def _tagged(doctype):
	return frappe.get_all(doctype, filters={"_user_tags": ["like", f"%{TAG}%"]}, pluck="name")


def _drop(doctype, name):
	doc = frappe.get_doc(doctype, name)
	if doc.docstatus == 1:
		doc.flags.ignore_links = True
		doc.cancel()
	frappe.delete_doc(doctype, name, ignore_permissions=True, force=True)


def remove():
	"""Delete the careers demo data created by create()."""
	frappe.only_for("System Manager")
	users = frappe.get_all("User", filters={"name": ["like", f"%@{DOMAIN}"]}, pluck="name")
	users = [u for u in users if CANDIDATE_ROLE in frappe.get_roles(u)]
	profiles = frappe.get_all(PROFILE, filters={"user": ["in", users or [""]]}, pluck="name")
	openings = _tagged("Job Opening")
	# applications of the sample candidates, and any application to a sample opening
	applicants = sorted(
		set(frappe.get_all("Job Applicant", filters={"custom_candidate_profile": ["in", profiles or [""]]}, pluck="name"))
		| set(frappe.get_all("Job Applicant", filters={"job_title": ["in", openings or [""]]}, pluck="name"))
	)

	for name in frappe.get_all("Employee", filters={"job_applicant": ["in", applicants or [""]]}, pluck="name"):
		for f in frappe.get_all("File", filters={"attached_to_doctype": "Employee", "attached_to_name": name}, pluck="name"):
			frappe.delete_doc("File", f, ignore_permissions=True, force=True)
		frappe.delete_doc("Employee", name, ignore_permissions=True, force=True)
	for name in frappe.get_all("Job Offer", filters={"job_applicant": ["in", applicants or [""]]}, pluck="name", order_by="creation desc"):
		_drop("Job Offer", name)
	interviews = frappe.get_all("Interview", filters={"job_applicant": ["in", applicants or [""]]}, pluck="name")
	for name in frappe.get_all("Interview Feedback", filters={"interview": ["in", interviews or [""]]}, pluck="name"):
		_drop("Interview Feedback", name)
	for name in interviews:
		_drop("Interview", name)
	for name in applicants:
		frappe.delete_doc("Job Applicant", name, ignore_permissions=True, force=True)
	for name in profiles:
		for f in frappe.get_all("File", filters={"attached_to_doctype": PROFILE, "attached_to_name": name}, pluck="name"):
			frappe.delete_doc("File", f, ignore_permissions=True, force=True)
		frappe.delete_doc(PROFILE, name, ignore_permissions=True, force=True)
	for name in users:
		frappe.delete_doc("User", name, ignore_permissions=True, force=True)
	for name in openings:
		frappe.delete_doc("Job Opening", name, ignore_permissions=True, force=True)
	for doctype in ("Interview Round", "Interview Type", "Job Offer Term Template", "Offer Term", "Terms and Conditions", "Skill", "Designation", "Branch"):
		for name in _tagged(doctype):
			try:
				frappe.delete_doc(doctype, name, ignore_permissions=True)
			except frappe.LinkExistsError:
				print(f"Kept {doctype} {name}: other records use it.")
	frappe.db.commit()
	print(f"Careers sample data removed: {len(applicants)} applications, {len(users)} candidates, {len(openings)} job openings.")
