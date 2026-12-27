"""ATS test set: nine made-up candidates whose CVs range from a strong match
to an unrelated field. They apply to three of the careers sample job openings
(Senior Process Engineer, HSE Officer, Instrumentation Technician), so that
the ATS score can be checked against what a recruiter would expect.

	bench --site <site> execute oerp_careers.sample_data.create    (first, once)
	bench --site <site> execute oerp_careers.ats_samples.create
	bench --site <site> execute oerp_careers.ats_samples.report
	bench --site <site> execute oerp_careers.ats_samples.remove

create() applies through the portal's own code (api.apply, run as each
candidate), so the first score is the one the Job Applicant's after_insert
hook stores. report() scores every application of the three openings again,
prints the ranking with each breakdown, and checks EXPECTED. export_cvs()
writes the nine CVs as PDF files, to upload by hand on the portal:

	bench --site <site> execute oerp_careers.ats_samples.export_cvs --args "['/path/to/folder']"

The candidates are @example.com users with no password, tagged "Sample Data",
so sample_data.remove deletes them as well.
"""

import os

import frappe
from frappe.utils import flt, now_datetime

from oerp_careers import api, ats
from oerp_careers.sample_data import DOMAIN, TAG, _as, _attach_private, _cv_html, _pdf
from oerp_careers.utils import CANDIDATE_ROLE, PROFILE

PROCESS = "Senior Process Engineer"
HSE = "HSE Officer"
INSTRUMENT = "Instrumentation Technician"

# skills: (skill, level, years); experience: (company, designation, from, to or None, place, description);
# education: (qualification, level, institution, specialisation, year, score)
CANDIDATES = (
	dict(
		key="deepak",
		case="Strong match: every skill, 10 years as a process engineer, B.Tech Chemical",
		opening=PROCESS,
		first="Deepak",
		last="Kulkarni",
		gender="Male",
		dob="1988-03-14",
		phone="+91 98200 41733",
		city="Mumbai",
		headline="Lead Process Engineer, refinery units",
		employer="Konkan Refinery Ltd",
		notice=90,
		current=2300000,
		expected=2500000,
		id=("Passport", "Z4417730", "2032-02-10"),
		skills=(
			("Process Design", "Expert", 10),
			("HAZOP", "Expert", 8),
			("Aspen HYSYS", "Advanced", 9),
			("Process Simulation", "Advanced", 9),
			("Refinery Operations", "Advanced", 10),
		),
		experience=(
			("Konkan Refinery Ltd", "Lead Process Engineer", "2020-01-01", None, "Mumbai", "Leads process design for the crude, vacuum and hydrotreater units; chairs HAZOP studies; builds Aspen HYSYS models for revamps."),
			("Gulf Petrochem Services", "Process Engineer", "2017-01-02", "2019-12-31", "Vadodara", "Process simulation in Aspen HYSYS and debottlenecking studies for refinery clients."),
		),
		education=(("B.Tech Chemical Engineering", "Graduate", "Institute of Chemical Technology, Mumbai", "Chemical Engineering", 2013, "8.7 CGPA"),),
		summary="Chemical engineer with 10 years in refinery process design, HAZOP leadership and Aspen HYSYS simulation.",
	),
	dict(
		key="meera",
		case="Good skills, 4 years: fewer than the 6 the opening asks for",
		opening=PROCESS,
		first="Meera",
		last="Pillai",
		gender="Female",
		dob="1999-08-21",
		phone="+91 94470 21856",
		city="Kochi",
		headline="Process Engineer, petrochemicals",
		employer="Saurashtra Petrochemicals",
		notice=60,
		current=1100000,
		expected=1600000,
		id=("National ID", "MP-4471-2209", None),
		skills=(
			("Process Design", "Advanced", 4),
			("HAZOP", "Intermediate", 3),
			("Aspen HYSYS", "Advanced", 4),
			("Process Simulation", "Advanced", 4),
		),
		experience=(
			("Saurashtra Petrochemicals", "Process Engineer", "2022-08-01", None, "Jamnagar", "Process design and HAZOP follow-up for the aromatics and polymer units; Aspen HYSYS models for energy savings."),
		),
		education=(("B.E. Chemical Engineering", "Graduate", "Government Engineering College, Thrissur", "Chemical Engineering", 2022, "8.2 CGPA"),),
		summary="Process engineer with 4 years in petrochemical process design, HAZOP and Aspen HYSYS.",
	),
	dict(
		key="sanjay",
		case="Enough years, partial skills: no HAZOP, no Aspen HYSYS",
		opening=PROCESS,
		first="Sanjay",
		last="Rao",
		gender="Male",
		dob="1990-11-02",
		phone="+91 98450 66120",
		city="Bengaluru",
		headline="Process Engineer, gas processing",
		employer="Deccan Gas Processing Ltd",
		notice=60,
		current=1700000,
		expected=2100000,
		id=("Passport", "T7720914", "2030-09-01"),
		skills=(("Process Design", "Advanced", 7), ("Process Simulation", "Intermediate", 5), ("Refinery Operations", "Intermediate", 3)),
		experience=(
			("Deccan Gas Processing Ltd", "Process Engineer", "2019-02-01", None, "Bengaluru", "Process design of gas sweetening and dehydration units; PRO/II simulations."),
			("Southern Fertilisers", "Production Engineer", "2015-06-01", "2019-01-31", "Mangaluru", "Ammonia plant operations and shift supervision."),
		),
		education=(("B.E. Chemical Engineering", "Graduate", "National Institute of Engineering, Mysuru", "Chemical Engineering", 2015, "7.4 CGPA"),),
		summary="Process engineer with 11 years in gas processing and fertiliser plants.",
	),
	dict(
		key="rohit",
		case="Strong profile, thin CV: no dates, education or contact details in the CV",
		opening=PROCESS,
		thin_cv=True,
		first="Rohit",
		last="Bansal",
		gender="Male",
		dob="1993-06-30",
		phone="+91 98110 57724",
		city="New Delhi",
		headline=None,
		employer="Northern Refineries Ltd",
		notice=60,
		current=1500000,
		expected=2000000,
		id=("Passport", "S9912047", "2031-11-20"),
		skills=(("Process Design", "Advanced", 7), ("HAZOP", "Advanced", 6), ("Aspen HYSYS", "Advanced", 7), ("Refinery Operations", "Advanced", 7)),
		experience=(
			("Northern Refineries Ltd", "Process Engineer", "2019-07-01", None, "Panipat", None),
			("Indo Petro Consultants", "Graduate Engineer", "2017-07-01", "2019-06-30", "Noida", None),
		),
		education=(("B.Tech Chemical Engineering", "Graduate", "Delhi College of Engineering", "Chemical Engineering", 2017, "7.8 CGPA"),),
		summary=None,
	),
	dict(
		key="nikita",
		case="Fresher: right degree, beginner skills, one internship",
		opening=PROCESS,
		fresher=1,
		first="Nikita",
		last="Joshi",
		gender="Female",
		dob="2003-01-09",
		phone="+91 99870 14502",
		city="Pune",
		headline="Chemical engineering graduate (2025)",
		employer=None,
		notice=0,
		current=None,
		expected=700000,
		id=("National ID", "NJ-5521-0093", None),
		skills=(("Aspen HYSYS", "Beginner", 1), ("Process Simulation", "Beginner", 1), ("Process Design", "Beginner", 0.5)),
		experience=(
			("Western India Refinery", "Process Engineering Intern", "2024-05-15", "2024-07-15", "Mumbai", "Summer internship: updated heat and material balances and ran Aspen HYSYS cases for the crude unit."),
		),
		education=(("B.Tech Chemical Engineering", "Graduate", "College of Engineering, Pune", "Chemical Engineering", 2025, "8.9 CGPA"),),
		summary="2025 chemical engineering graduate with a refinery process engineering internship.",
	),
	dict(
		key="imran",
		case="Unrelated field: 12 years of mechanical maintenance, B.E. Mechanical",
		opening=PROCESS,
		first="Imran",
		last="Qureshi",
		gender="Male",
		dob="1987-05-19",
		phone="+91 98790 33418",
		city="Surat",
		headline="Mechanical maintenance engineer",
		employer="Coastal Fertilisers Ltd",
		notice=30,
		current=1300000,
		expected=1800000,
		id=("Passport", "R2284711", "2029-07-15"),
		skills=(("Preventive Maintenance", "Expert", 12), ("Permit to Work", "Advanced", 8), ("Pumps and Compressors", "Expert", 12), ("SAP PM", "Advanced", 6)),
		experience=(
			("Coastal Fertilisers Ltd", "Mechanical Maintenance Engineer", "2014-03-01", None, "Surat", "Preventive and breakdown maintenance of pumps, compressors and turbines; SAP PM work orders."),
		),
		education=(("B.E. Mechanical Engineering", "Graduate", "Sardar Patel College of Engineering", "Mechanical Engineering", 2009, "68%"),),
		summary="Mechanical maintenance engineer with 12 years in fertiliser plants.",
	),
	dict(
		key="lakshmi",
		case="Strong match: NEBOSH, permit to work, 8 years in offshore and refinery safety",
		opening=HSE,
		first="Lakshmi",
		last="Narayanan",
		gender="Female",
		dob="1994-10-11",
		phone="+91 94450 72216",
		city="Chennai",
		headline="HSE Engineer, offshore and refinery",
		employer="Bay of Bengal Offshore Services",
		notice=30,
		current=900000,
		expected=1000000,
		id=("Passport", "U3381925", "2033-04-30"),
		skills=(("NEBOSH", "Advanced", 6), ("Permit to Work", "Expert", 6), ("Incident Investigation", "Advanced", 5), ("ISO 45001", "Advanced", 4)),
		experience=(
			("Bay of Bengal Offshore Services", "HSE Engineer", "2020-09-01", None, "Chennai", "Permit to work and incident investigation on two offshore platforms; ISO 45001 internal audits."),
			("Coromandel Refinery Projects", "Safety Officer", "2018-06-01", "2020-08-31", "Chennai", "Site safety inspections, toolbox talks and permit to work for refinery shutdown work."),
		),
		education=(
			("B.Sc. Physics", "Graduate", "Loyola College, Chennai", "Physics", 2016, "78%"),
			("NEBOSH International General Certificate", "Diploma", "NEBOSH", "Occupational Health and Safety", 2018, "Distinction"),
		),
		summary="HSE engineer with 8 years on offshore platforms and refinery projects. NEBOSH IGC.",
	),
	dict(
		key="arun",
		case="Strong entry-level match: diploma in instrumentation, 2 years as an instrument technician",
		opening=INSTRUMENT,
		first="Arun",
		last="Kumar",
		gender="Male",
		dob="2003-04-27",
		phone="+91 98400 63391",
		city="Chennai",
		headline="Instrument technician",
		employer="Ennore Tank Terminals",
		notice=30,
		current=320000,
		expected=420000,
		id=("National ID", "AK-7702-1184", None),
		skills=(("Problem Solving", "Advanced", 2), ("Permit to Work", "Intermediate", 2), ("Calibration", "Advanced", 2), ("Control Valves", "Intermediate", 2)),
		experience=(
			("Ennore Tank Terminals", "Instrument Technician", "2025-08-01", None, "Chennai", "Calibrates pressure and level transmitters and control valves; fault finding on control loops; works under permit to work."),
			("Ennore Tank Terminals", "Apprentice Instrument Technician", "2024-07-01", "2025-07-31", "Chennai", "One-year apprenticeship in instrument maintenance."),
		),
		education=(("Diploma in Instrumentation and Control Engineering", "Diploma", "Central Polytechnic College, Chennai", "Instrumentation and Control", 2024, "82%"),),
		summary="Instrument technician with 2.5 years in tank terminal instrumentation.",
	),
	dict(
		key="pooja",
		case="Unrelated field: accounts assistant, B.Com; shares only the soft skill",
		opening=INSTRUMENT,
		first="Pooja",
		last="Reddy",
		gender="Female",
		dob="1997-12-03",
		phone="+91 99490 22751",
		city="Hyderabad",
		headline="Accounts assistant",
		employer="Sri Lakshmi Traders",
		notice=30,
		current=300000,
		expected=400000,
		id=("National ID", "PR-3319-6620", None),
		skills=(("Excel", "Advanced", 4), ("Tally", "Advanced", 4), ("Communication", "Advanced", 4), ("Problem Solving", "Intermediate", 3)),
		experience=(
			("Sri Lakshmi Traders", "Accounts Assistant", "2021-04-01", None, "Hyderabad", "Invoices, GST returns and bank reconciliation in Tally."),
		),
		education=(("B.Com", "Graduate", "Osmania University", "Commerce", 2019, "71%"),),
		summary="Accounts assistant with 5 years in trading companies.",
	),
)

# (higher, lower): the first should score above the second
EXPECTED_ORDER = (
	("deepak", "meera"),
	("deepak", "rohit"),
	("meera", "sanjay"),
	("rohit", "sanjay"),
	("sanjay", "nikita"),
	("nikita", "imran"),
	("arun", "pooja"),
)
# key: (lowest, highest) score
EXPECTED_RANGE = {"deepak": (90, 100), "lakshmi": (85, 100), "arun": (85, 100), "imran": (0, 40), "pooja": (0, 65)}


def _email(c):
	return f"{c['first']}.{c['last']}@{DOMAIN}".lower()


def _cv(c, email):
	"""The CV's HTML: the sample layout, or for thin_cv only a name, a title and skills."""
	if c.get("thin_cv"):
		e = frappe.utils.escape_html
		return f"<h1>{e(c['first'])} {e(c['last'])}</h1><p>Process Engineer</p><p>{e(', '.join(s[0] for s in c['skills']))}</p>"
	return _cv_html(c, email)


def _opening(title):
	name = frappe.db.get_value("Job Opening", {"job_title": title, "status": "Open", "publish": 1}, "name")
	if not name:
		frappe.throw(f"No open, published job opening '{title}'. Load the careers sample data first: oerp_careers.sample_data.create")
	return name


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
			"current_country": "India",
			"headline": c["headline"],
			"current_employer": c["employer"],
			"is_fresher": c.get("fresher", 0),
			"notice_period_days": c["notice"],
			"salary_currency": "INR",
			"current_salary": c["current"],
			"expected_salary": c["expected"],
			"summary": c["summary"],
			"id_type": c["id"][0],
			"id_number": c["id"][1],
			"id_expiry": c["id"][2],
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
	profile.add_tag(TAG)

	slug = f"{c['first']}-{c['last']}".lower()
	profile.resume = _attach_private(email, profile.name, f"{slug}-cv.pdf", _pdf(_cv(c, email)), "resume")
	profile.resume_updated_on = now_datetime()
	profile.id_proof = _attach_private(
		email,
		profile.name,
		f"{slug}-id.pdf",
		_pdf(f"<h1>{c['id'][0]}</h1><p>{c['first']} {c['last']}</p><p>No. {c['id'][1]}</p><p class='muted'>SAMPLE DOCUMENT, NOT A REAL ID</p>"),
		"id_proof",
	)
	profile.save(ignore_permissions=True)  # reads the CV text (Candidate Profile.update_resume_text)
	return profile.name


def create():
	"""Create the nine candidates and their applications, then print the report."""
	frappe.only_for("System Manager")
	openings = {title: _opening(title) for title in (PROCESS, HSE, INSTRUMENT)}
	started = now_datetime()
	frappe.flags.mute_emails = True
	try:
		for c in CANDIDATES:
			profile = _candidate(c)
			opening = openings[c["opening"]]
			if not frappe.db.exists("Job Applicant", {"custom_candidate_profile": profile, "job_title": opening}):
				_as(_email(c), api.apply, opening)
	finally:
		frappe.flags.mute_emails = False
	# notification mails to the made-up candidates (and HR) queued by this run
	queued = frappe.get_all(
		"Email Queue",
		filters={"creation": [">=", started], "reference_doctype": ["in", ["Job Applicant", "User", PROFILE]]},
		pluck="name",
	)
	if queued:
		frappe.db.delete("Email Queue Recipient", {"parent": ["in", queued]})
		frappe.db.delete("Email Queue", {"name": ["in", queued]})
	frappe.db.commit()
	print(f"ATS test set: {len(CANDIDATES)} candidates applied.")
	return report()


def report():
	"""Score every application of the three openings again, print the ranking
	with each breakdown, and check EXPECTED_ORDER and EXPECTED_RANGE."""
	frappe.only_for("System Manager")
	keys = {frappe.db.get_value(PROFILE, {"user": _email(c)}): c for c in CANDIDATES}
	scores = {}
	for title in (PROCESS, HSE, INSTRUMENT):
		opening = _opening(title)
		rows = []
		for name in frappe.get_all("Job Applicant", filters={"job_title": opening}, pluck="name"):
			doc = frappe.get_doc("Job Applicant", name)
			values = ats.score_applicant(doc) or {}
			c = keys.get(doc.custom_candidate_profile)
			rows.append((flt(values.get("custom_ats_score")), doc.applicant_name, c, values.get("custom_ats_breakdown") or ""))
			if c:
				scores[c["key"]] = flt(values.get("custom_ats_score"))
		print(f"\n=== {title} ({opening})")
		for score, applicant, c, breakdown in sorted(rows, key=lambda r: -r[0]):
			print(f"{score:5.1f}  {applicant}  [{c['case'] if c else 'not in the test set'}]")
			for line in breakdown.splitlines():
				print(f"         {line}")
	frappe.db.commit()

	results = []
	for high, low in EXPECTED_ORDER:
		if high in scores and low in scores:
			ok = scores[high] > scores[low]
			results.append(ok)
			print(f"{'PASS' if ok else 'FAIL'}  {high} ({scores[high]}) above {low} ({scores[low]})")
	for key, (lowest, highest) in EXPECTED_RANGE.items():
		if key in scores:
			ok = lowest <= scores[key] <= highest
			results.append(ok)
			print(f"{'PASS' if ok else 'FAIL'}  {key} {scores[key]} within {lowest} to {highest}")
	print(f"\n{sum(results)} of {len(results)} checks passed.")
	return {"passed": sum(results), "checks": len(results), "scores": scores}


def export_cvs(folder):
	"""Write the nine CVs as PDF files into folder, to upload by hand."""
	os.makedirs(folder, exist_ok=True)
	for c in CANDIDATES:
		path = os.path.join(folder, f"{c['first']}-{c['last']}-cv.pdf".lower())
		with open(path, "wb") as f:
			f.write(_pdf(_cv(c, _email(c))))
	print(f"{len(CANDIDATES)} CVs written to {folder}")


def remove():
	"""Delete the candidates of the test set, their applications and files."""
	frappe.only_for("System Manager")
	emails = [_email(c) for c in CANDIDATES]
	users = [email for email in emails if frappe.db.exists("User", email)]
	profiles = frappe.get_all(PROFILE, filters={"user": ["in", users or [""]]}, pluck="name")
	applicants = frappe.get_all("Job Applicant", filters={"custom_candidate_profile": ["in", profiles or [""]]}, pluck="name")
	for name in applicants:
		frappe.delete_doc("Job Applicant", name, ignore_permissions=True, force=True)
	for name in profiles:
		for f in frappe.get_all("File", filters={"attached_to_doctype": PROFILE, "attached_to_name": name}, pluck="name"):
			frappe.delete_doc("File", f, ignore_permissions=True, force=True)
		frappe.delete_doc(PROFILE, name, ignore_permissions=True, force=True)
	for name in frappe.get_all("Contact", filters={"email_id": ["in", emails]}, pluck="name"):
		frappe.delete_doc("Contact", name, ignore_permissions=True, force=True)
	for name in users:
		frappe.delete_doc("User", name, ignore_permissions=True, force=True)
	frappe.db.commit()
	print(f"ATS test set removed: {len(applicants)} applications, {len(users)} candidates.")
