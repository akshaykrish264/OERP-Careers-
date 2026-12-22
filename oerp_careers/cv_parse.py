"""CV autofill: the details in a candidate's CV, read for the profile.

After a CV upload the portal calls api.parse_cv. It reads the CV's text
(Candidate Profile.resume_text: pdfminer for a PDF, the XML of a DOCX, or
Tesseract OCR for a scanned PDF, see ats.extract_text) and returns what it
finds. The candidate checks and edits it in a preview and saves it with
api.apply_cv_draft. Nothing is saved here.

Rules only, no AI, nothing sent outside: patterns for the phone number,
links and dates, the site's Skill list, degree keywords and the CV's own
section headings ("Work Experience", "Education", ...). Contact details and
skills come out well. Work history and education depend on the CV's layout,
so rows are often only partly filled; the candidate completes them in the
preview. Never read: the e-mail (it is the login), gender, salary, ID and
bank details.
"""

import re
from datetime import date

import frappe
from frappe.utils import getdate, nowdate

from oerp_careers.ats import ocr_available, skill_found

MIN_TEXT = 50  # less than this: the CV could not be read
MAX_SKILLS = 30
MAX_ROWS = 10
DATA_LEN = 140  # Data fields
TEXT_LEN = 1000  # Small Text fields

# ------------------------------------------------------------- headings

HEADINGS = {
	"summary": (
		"summary", "profile", "professional summary", "profile summary", "career summary",
		"executive summary", "professional profile", "career profile", "career objective",
		"objective", "about me", "about", "personal statement", "overview",
	),
	"experience": (
		"experience", "work experience", "professional experience", "employment history",
		"employment", "work history", "career history", "experience summary",
		"professional background", "relevant experience", "employment details",
		"experience details", "internship", "internships", "industrial experience",
		"work experience and internships", "organisational experience", "organizational experience",
	),
	"education": (
		"education", "educational qualification", "educational qualifications",
		"academic qualification", "academic qualifications", "qualification", "qualifications",
		"academic background", "academics", "academic details", "educational background",
		"education and training", "academic profile", "education details", "scholastic record",
	),
	"skills": (
		"skills", "technical skills", "key skills", "core skills", "core competencies",
		"competencies", "areas of expertise", "expertise", "it skills", "software skills",
		"computer skills", "skill set", "skillset", "skills summary", "technical expertise",
		"technical proficiency", "tools and technologies", "technologies", "professional skills",
		"functional skills", "software proficiency", "key competencies", "technical competencies",
	),
	"personal": (
		"personal details", "personal information", "personal profile", "personal data",
		"personal particulars", "contact", "contact details", "contact information",
	),
	"other": (
		"projects", "academic projects", "key projects", "certifications", "certification",
		"certificates", "courses", "trainings", "training", "awards", "honors", "honours",
		"languages", "languages known", "hobbies", "interests", "hobbies and interests",
		"declaration", "references", "publications", "extra curricular activities",
		"extracurricular activities", "co curricular activities", "activities", "strengths",
		"volunteering", "volunteer experience", "memberships", "professional memberships",
		"additional information",
	),
}
# keys without spaces, so "W O R K  E X P E R I E N C E" finds "work experience"
HEADING_INDEX = {name.replace(" ", ""): section for section, names in HEADINGS.items() for name in names}

BULLET = re.compile(r"^[\s\u2022\u25cf\u25aa\u25a0\u25e6\u25cb\u25c6\u25ba\u25b8\u27a2\u27a4\u2713\u2714\u00b7*>\uf0b7\uf0a7\uf0d8\-\u2013\u2014]+")

# ---------------------------------------------------------------- dates

MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
MONTH_NUMBERS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
YEAR = r"(?:19[4-9]\d|20\d\d)"
DAY = r"(?:[0-3]?\d)(?:st|nd|rd|th)?"
POINT = (
	rf"(?:{DAY}\s+{MONTH}\.?,?\s*{YEAR}"  # 12 March 2019
	rf"|{MONTH}\.?\s+{DAY},\s*{YEAR}"  # March 12, 2019
	rf"|{MONTH}\.?\s*[',\-/]?\s*{YEAR}"  # Mar 2019, Mar-2019
	rf"|{MONTH}\.?\s*'\d\d"  # Mar '19
	rf"|\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]{YEAR}"  # 12/03/2019
	rf"|\d{{1,2}}\s*[/.\-]\s*{YEAR}"  # 03/2019
	rf"|{YEAR}\s*[/.\-]\s*\d{{1,2}}(?!\d)"  # 2019-03
	rf"|{YEAR})"
)
CURRENT = r"(?:present|current(?:ly)?|now|till\s+(?:date|now)|to\s+date|ongoing|today|date)"
DASH = r"(?:-|\u2010|\u2011|\u2012|\u2013|\u2014|\u2015|~|\bto\b|\btill\b|\buntil\b|\bthrough\b|\u2192)"
RANGE = re.compile(rf"(?<![\w/])({POINT})\s*{DASH}\s*({POINT}|{CURRENT})(?![\w/])", re.I)
SINCE = re.compile(rf"(?:\bsince\s+({POINT})|(?<![\w/])({POINT})\s+onwards?\b)", re.I)

# ------------------------------------------------------------ people, places

TITLE = re.compile(
	r"\b(?:engineer|developer|manager|analyst|consultant|executive|officer|intern|internship|trainee|lead|head|"
	r"director|associate|assistant|specialist|designer|architect|administrator|admin|technician|supervisor|"
	r"coordinator|co-ordinator|accountant|scientist|programmer|tester|teacher|lecturer|professor|nurse|operator|"
	r"representative|advisor|adviser|president|vp|founder|co-founder|owner|inspector|foreman|chemist|planner|"
	r"surveyor|auditor|clerk|secretary|agent|controller|superintendent|draughtsman|draftsman|fitter|welder|"
	r"electrician|mechanic|driver|helper|apprentice|fellow|researcher|editor|writer|counsellor|counselor|"
	r"pharmacist|physician|doctor|recruiter|instructor|trainer|incharge|in-charge|cashier|storekeeper|buyer|"
	r"merchandiser|chef)s?\b",
	re.I,
)
COMPANY = re.compile(
	r"\b(?:ltd|limited|pvt|private|inc|llc|llp|plc|corp|corporation|company|gmbh|technologies|solutions|"
	r"services|systems|group|industries|bank|hospital|university|college|school|institute|infotech|software|"
	r"softwares|consultancy|consultants|consulting|enterprises|international|global|labs|laboratories|"
	r"holdings|ventures|refinery|refineries|petroleum|petrochemicals|energy|pharma|pharmaceuticals|motors|steel|"
	r"cement|chemicals|fertilizers|fertilisers|constructions|construction|builders|infra|infrastructure|logistics|"
	r"airlines|airways|telecom|communications|media|foundation|trust|society|agency|organisation|organization|"
	r"council|ministry|authority|government|govt)\b",
	re.I,
)
NOT_NAME = {"curriculumvitae", "resume", "cv", "biodata", "profile", "contact", "contactdetails", "page"}
HONORIFIC = re.compile(r"^(?:mr|mrs|ms|miss|dr|er|prof|shri|smt|sri)\.?\s+", re.I)

COUNTRY_ALIASES = {
	"uae": "United Arab Emirates",
	"usa": "United States",
	"us": "United States",
	"unitedstatesofamerica": "United States",
	"uk": "United Kingdom",
	"greatbritain": "United Kingdom",
	"england": "United Kingdom",
	"ksa": "Saudi Arabia",
	"kingdomofsaudiarabia": "Saudi Arabia",
}
DEMONYMS = {
	"indian": "India", "american": "United States", "british": "United Kingdom",
	"emirati": "United Arab Emirates", "saudi": "Saudi Arabia", "filipino": "Philippines",
	"pakistani": "Pakistan", "nepali": "Nepal", "nepalese": "Nepal", "srilankan": "Sri Lanka",
	"bangladeshi": "Bangladesh", "omani": "Oman", "qatari": "Qatar", "kuwaiti": "Kuwait",
	"bahraini": "Bahrain", "egyptian": "Egypt", "malaysian": "Malaysia", "singaporean": "Singapore",
	"canadian": "Canada", "australian": "Australia", "german": "Germany", "french": "France",
	"chinese": "China", "japanese": "Japan", "indonesian": "Indonesia", "jordanian": "Jordan",
	"lebanese": "Lebanon", "kenyan": "Kenya", "nigerian": "Nigeria", "southafrican": "South Africa",
}
INDIAN_STATES = {
	"andhrapradesh", "arunachalpradesh", "assam", "bihar", "chhattisgarh", "goa", "gujarat", "haryana",
	"himachalpradesh", "jharkhand", "karnataka", "kerala", "madhyapradesh", "maharashtra", "manipur",
	"meghalaya", "mizoram", "nagaland", "odisha", "orissa", "punjab", "rajasthan", "sikkim", "tamilnadu",
	"telangana", "tripura", "uttarpradesh", "uttarakhand", "westbengal", "delhi", "newdelhi", "puducherry",
	"pondicherry", "jammuandkashmir", "ladakh", "chandigarh",
}

# "Label: value" lines (several on one line are fine)
LABELS = {
	"name": r"(?:full\s+)?name",
	"dob": r"d\.?\s?o\.?\s?b\.?|date\s+of\s+birth|birth\s*date|born\s+on",
	"nationality": r"nationality|citizenship",
	"address": r"(?:permanent\s+|current\s+|present\s+|residential\s+|postal\s+|communication\s+)?address",
	"location": r"(?:current\s+|present\s+)?location|current\s+city|city|place|based\s+in",
	"phone": r"phone(?:\s+no\.?)?|mobile(?:\s+no\.?)?|mob\.?|cell|tel(?:ephone)?|contact\s+(?:no\.?|number)|ph\.?|whatsapp",
}
ANY_LABEL = "|".join(f"(?:{pattern})" for pattern in LABELS.values())
LABELLED = re.compile(
	rf"(?:^|(?<=[\s|]))({ANY_LABEL})\s*[:\-\u2013]\s*(.+?)(?=\s+(?:{ANY_LABEL})\s*[:\-\u2013]|\s*\||$)", re.I
)
# a label preceded by one of these words is about someone or something else
NOT_MINE = re.compile(
	r"(?:father'?s?|mother'?s?|husband'?s?|wife'?s?|spouse'?s?|guardian'?s?|birth|office|company|project|"
	r"institute|college|school|reference|manager'?s?|supervisor'?s?)\s*$",
	re.I,
)

PHONE = re.compile(r"(?<![\w+])\+?\(?\d[\d \-().]{6,18}\d(?!\w)")
PHONE_OK = re.compile(r"^\+?[0-9 ()\-]{7,20}$")  # CandidateProfile.validate_contact
URL_OK = re.compile(r"^https?://[^\s<>\"']+$", re.I)
LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/(?:in|pub)/([A-Za-z0-9\-_%.]+)", re.I)
URL = re.compile(r"(?:https?://|www\.)[^\s<>\"'|,;()]+", re.I)
PORTFOLIO_HOST = re.compile(
	r"(?<![@\w.])(?:github\.com|gitlab\.com|bitbucket\.org|behance\.net|dribbble\.com|kaggle\.com)/[^\s<>\"'|,;()]+", re.I
)

# ------------------------------------------------------------- education

DEGREES = (
	("Doctorate", r"\bph\.?\s?d\b|\bdoctorate\b|\bd\.?\s?phil\b"),
	(
		"Post Graduate",
		r"\bm\.?\s?tech\b|\bm\.\s?e\b|\bmba\b|\bpgdm\b|\bpgdba\b|\bm\.?\s?sc\b|\bm\.?\s?com\b|\bmca\b|\bm\.\s?a\b|"
		r"\bmasters?\b|\bmaster'?s\b|\bm\.\s?s\b|\bll\.?\s?m\b|\bm\.?\s?phil\b|\bm\.?\s?arch\b|\bm\.?\s?pharm\b|"
		r"\bpost[\s-]?graduat\w*|\bpg\s+diploma\b|\b(?:me|ms|ma)\b(?=\s*(?:in\b|\(|-))",
	),
	(
		"Graduate",
		r"\bb\.?\s?tech\b|\bb\.\s?e\b|\bb\.?\s?sc\b|\bb\.?\s?com\b|\bbca\b|\bbba\b|\bb\.\s?a\b|\bbachelors?\b|"
		r"\bbachelor'?s\b|\bll\.?\s?b\b|\bmbbs\b|\bb\.?\s?arch\b|\bb\.?\s?pharm\b|\bb\.?\s?ed\b|\bbds\b|"
		r"\bundergraduate\b|\b(?:be|ba)\b(?=\s*(?:in\b|\(|-))",
	),
	("Diploma", r"\bdiploma\b|\bpolytechnic\b|\biti\b|\bnebosh\b"),
	(
		"School",
		r"\bsslc\b|\bssc\b|\bhsc\b|\bhse\b|\b(?:10|12)\s?th\b|\bclass\s+(?:x|xii|10|12)\b|\bhigher\s+secondary\b|"
		r"\bsecondary\b|\bmatricul\w*|\bcbse\b|\bicse\b|\bplus\s+two\b|\bintermediate\b|\bpre[\s-]?degree\b|"
		r"\bpuc\b|\baisse\w*|\bisc\b|\bhigh\s+school\b",
	),
)
DEGREE_PATTERNS = [(level, re.compile(pattern, re.I)) for level, pattern in DEGREES]
# "BE Mechanical Engineering" at the start of a line (capitals only)
DEGREE_START = re.compile(r"^(?:BE|ME|BA|MA|MS|BS)\b(?=\s+[A-Z(])")
INSTITUTION = re.compile(
	r"\b(?:university|college|institute|institution|school|academy|vidyalaya|vidyapeeth|vidyapith|iit|nit|iim|"
	r"iiit|bits|polytechnic|campus|nebosh)\b",
	re.I,
)
SCORE = re.compile(
	r"(?:cgpa|cpi|gpa|sgpa|ogpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)(?:\s*/\s*(?:10|4))?"
	r"|(\d{1,2}(?:\.\d{1,2})?)\s*(?:/\s*(?:10|4)\s*)?(?:cgpa|cpi|gpa|sgpa|ogpa)"
	r"|(\d{2}(?:\.\d{1,2})?)\s*%",
	re.I,
)
IN_PROGRESS = re.compile(r"\b(?:pursuing|currently|ongoing|expected|appearing)\b", re.I)

SKILL_STOP = {
	"and", "etc", "others", "other", "basic", "basics", "advanced", "intermediate", "beginner", "expert",
	"proficient", "good", "excellent", "knowledge", "skills", "tools", "languages", "software", "na", "nil",
}
SKILL_PREFIX = re.compile(
	r"^(?:proficient\s+(?:in|with)|knowledge\s+of|working\s+knowledge\s+of|good\s+knowledge\s+of|"
	r"experience\s+(?:in|with)|hands[\s-]on\s+experience\s+(?:in|with)|familiar\s+with|expertise\s+in|"
	r"skilled\s+in|strong\s+in)\s+",
	re.I,
)


# ------------------------------------------------------------- helpers


def _letters(text):
	return re.sub(r"[^a-z]", "", (text or "").lower())


def _key(name):
	return re.sub(r"[^a-z0-9+#]", "", (name or "").lower())


def _cap(text, length=DATA_LEN):
	text = re.sub(r"\s+", " ", str(text or "")).strip(" ,;|-")
	if len(text) <= length:
		return text
	return text[:length].rsplit(" ", 1)[0]


def _cap_block(text, length=TEXT_LEN):
	text = (text or "").strip()
	return text if len(text) <= length else text[:length].rsplit(" ", 1)[0] + "..."


def _unbullet(line):
	return BULLET.sub("", line).strip()


def _heading(line):
	"""(section, text after "Heading:") when the line is a section heading."""
	head, sep, rest = line.partition(":")
	head = re.sub(r"\(.*?\)", "", head).replace("&", " and ")
	if len(head) > 50 or (not sep and len(line) > 50):
		return None, ""
	return HEADING_INDEX.get(_letters(head)), rest.strip()


def _sections(lines):
	sections, current = {"header": []}, "header"
	for line in lines:
		section, rest = _heading(line)
		if section:
			current = section
			sections.setdefault(current, [])
			if rest:
				sections[current].append(rest)
		else:
			sections.setdefault(current, []).append(line)
	return sections


def _labels(lines):
	"""{label: [values]} from "Label: value" text, in CV order."""
	found = {}
	for index, line in enumerate(lines):
		for match in LABELLED.finditer(line):
			if NOT_MINE.search(line[: match.start()]):
				continue
			label = next(key for key, pattern in LABELS.items() if re.fullmatch(pattern, match.group(1), re.I))
			value = match.group(2).strip(" :-")
			if label == "name" and line[: match.start()].strip(" |"):
				continue  # "Company Name:", "Project name:" ...
			if label == "location":  # "Place: Kochi Date: 18/12/2026" (declaration)
				value = re.split(r"\s+(?:date|signature)\b", value, flags=re.I)[0]
			if label == "address":
				# an address may go on over the next lines
				nxt = index + 1
				while value.endswith(",") and nxt < len(lines) and nxt <= index + 2 and not LABELLED.search(lines[nxt]):
					value = f"{value} {lines[nxt]}"
					nxt += 1
				if re.match(r"permanent", match.group(1), re.I):
					label = "permanent_address"
			if value:
				found.setdefault(label, []).append(value)
	return found


class Places:
	"""Country names as the site has them (Country doctype)."""

	def __init__(self, countries):
		self.countries = {_letters(name): name for name in countries}

	def country(self, text):
		key = _letters(text)
		if key in self.countries:
			return self.countries[key]
		if key in COUNTRY_ALIASES:
			return self.countries.get(_letters(COUNTRY_ALIASES[key]))
		return None

	def is_state(self, text):
		return _letters(text) in INDIAN_STATES

	def nationality(self, text):
		word = re.split(r"[,/(]", text or "")[0]
		if _letters(word) in DEMONYMS:
			return self.countries.get(_letters(DEMONYMS[_letters(word)]))
		return self.country(word)

	def city_country(self, text, need_place=True):
		"""(city, country) from "Kochi, Kerala, India" or "Dubai, UAE". With
		need_place, only when a country or Indian state is in the text."""
		bits = [b.strip(" .") for b in re.split(r",|\s-\s|\s\u2013\s", text or "") if b.strip(" .")]
		bits = [b for b in bits if re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .'\-]){1,40}", b)]
		if not bits or len(bits) > 4:
			return None, None
		country = next((self.country(b) for b in bits if self.country(b)), None)
		state = any(self.is_state(b) for b in bits)
		if state and not country:
			country = self.countries.get("india")
		if need_place and not (country or state):
			return None, None
		city = next((b for b in bits if not self.country(b) and not self.is_state(b)), None)
		return city, country


# ---------------------------------------------------------- date parsing


def _year_month(text, today):
	"""(year, month or None) of a POINT."""
	text = text.lower()
	found = re.search(YEAR, text)
	if found:
		year = int(found.group(0))
		rest = text.replace(found.group(0), " ", 1)
	else:
		short = re.search(r"'(\d\d)", text)
		if not short:
			return None
		year = 2000 + int(short.group(1))
		if year > today.year:
			year -= 100
		rest = text.replace(short.group(0), " ", 1)
	month = re.search(MONTH, rest)
	if month:
		return year, MONTH_NUMBERS[month.group(0)[:3]]
	numbers = [int(n) for n in re.findall(r"\d{1,2}", rest)]
	if len(numbers) >= 2:  # day/month (or month/day when the day is over 12)
		month = numbers[1] if numbers[1] <= 12 else (numbers[0] if numbers[0] <= 12 else None)
	elif numbers:
		month = numbers[0] if 1 <= numbers[0] <= 12 else None
	return year, month or None


def _iso(point, today, end=False):
	if not point:
		return None
	year, month = point
	try:
		value = date(year, month or (12 if end else 1), 1)
	except ValueError:
		return None
	if value > today:
		if not end:
			return None
		value = today.replace(day=1)
	return value.isoformat()


def _full_date(text, today):
	"""A date of birth: 12/03/1995, 12-Mar-1995, 12th March 1995, March 12, 1995, 1995-03-12."""
	text = (text or "").lower()
	day = month = year = None
	if m := re.search(rf"({DAY})[\s/.\-]*({MONTH})\.?,?[\s/.\-]*({YEAR})", text):
		day, month, year = int(re.match(r"\d+", m.group(1)).group(0)), MONTH_NUMBERS[m.group(2)[:3]], int(m.group(3))
	elif m := re.search(rf"({MONTH})\.?\s+({DAY}),?\s*({YEAR})", text):
		month, day, year = MONTH_NUMBERS[m.group(1)[:3]], int(re.match(r"\d+", m.group(2)).group(0)), int(m.group(3))
	elif m := re.search(rf"({YEAR})\s*[/.\-]\s*(\d{{1,2}})\s*[/.\-]\s*(\d{{1,2}})", text):
		year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
	elif m := re.search(rf"(\d{{1,2}})\s*[/.\-]\s*(\d{{1,2}})\s*[/.\-]\s*({YEAR})", text):
		day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
		if month > 12 and day <= 12:
			day, month = month, day
	if not year:
		return None
	try:
		value = date(year, month, day)
	except (TypeError, ValueError):
		return None
	# CandidateProfile.validate_dates: in the past, at least 16 years old
	try:
		sixteen = today.replace(year=today.year - 16)
	except ValueError:  # 29 February
		sixteen = today.replace(year=today.year - 16, day=28)
	return value.isoformat() if date(1940, 1, 1) <= value <= sixteen else None


# --------------------------------------------------------------- contact


def _name(labelled, header):
	"""(index in header or -1, name)."""
	for value in labelled or []:
		if _name_like(value):
			return -1, value
	for index, line in enumerate(header[:6]):
		text = HONORIFIC.sub("", line.strip(" |,"))
		if _name_like(text, single=index == 0):
			return index, text
	return -1, None


def _name_like(text, single=False):
	text = HONORIFIC.sub("", (text or "").strip())
	words = text.split()
	if not words or len(words) > 4 or (len(words) == 1 and not single):
		return False
	if _letters(text) in NOT_NAME or TITLE.search(text) or COMPANY.search(text) or HEADING_INDEX.get(_letters(text)):
		return False
	return all(re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[.'\-])*", w) for w in words)


def _split_name(text):
	text = HONORIFIC.sub("", text.strip())
	words = [w.capitalize() if w.isupper() and len(w.strip(".")) > 1 else w for w in text.split()]
	if len(words) > 2 and re.fullmatch(r"[^\W\d_]\.?", words[0]):  # "R. Anil Kumar"
		return f"{words[0]} {words[1]}", " ".join(words[2:])
	return words[0], " ".join(words[1:])


def _phone(texts):
	for text in texts:
		for match in PHONE.finditer(text):
			raw = match.group(0)
			digits = re.sub(r"\D", "", raw)
			if not 10 <= len(digits) <= 15 or RANGE.search(raw):
				continue
			phone = re.sub(r"\s+", " ", raw.replace(".", " ")).strip()
			if PHONE_OK.match(phone):
				return phone
	return None


def _url(raw):
	url = raw.strip().rstrip(".,;:)")
	if not re.match(r"https?://", url, re.I):
		url = "https://" + url
	return url if URL_OK.match(url) and len(url) <= DATA_LEN else None


def _linkedin(text):
	match = LINKEDIN.search(text)
	if not match:
		return None
	handle = match.group(1).rstrip("/.,")
	return _url(f"https://www.linkedin.com/in/{handle}") if handle else None


def _portfolio(contact_text, text):
	for match in URL.finditer(contact_text):
		if "linkedin.com" not in match.group(0).lower():
			if url := _url(match.group(0)):
				return url
	match = PORTFOLIO_HOST.search(text)
	return _url(match.group(0)) if match else None


def _headline(header, name_index, experience):
	start = name_index + 1 if name_index >= 0 else 0
	for line in header[start : start + 3]:
		if re.search(r"@|https?:|www\.", line, re.I) or len(line) > 120 or _phone([line]):
			continue
		if TITLE.search(line) and not _heading(line)[0]:
			return line
	current = next((row for row in experience if row.get("currently_working")), None) or (experience or [None])[0]
	return (current or {}).get("designation")


# ------------------------------------------------------------ experience


def _title_like(line):
	words = line.split()
	return (
		bool(words)
		and len(words) <= 10
		and not BULLET.match(line)
		and not line.rstrip().endswith((".", ":"))
		and not RANGE.search(line)
		and not SINCE.search(line)
	)


FIELD_LABEL = re.compile(
	r"^(company|organi[sz]ation|employer|firm|client|designation|position|role|job\s+title|title|location|place|"
	r"duration|period)\s*[:\-]\s*",
	re.I,
)


def _parts(texts):
	"""(parts, labelled {company/designation/location}, location tails) of an entry's heading text."""
	parts, labelled, tails = [], {}, []
	for text in texts:
		for segment in re.split(r"\s*(?:\||\t|\s[\-\u2013\u2014]\s|\bat\b|@)\s*", text):
			segment = _unbullet(segment).strip(" ()[],;:")
			if not segment:
				continue
			if label := FIELD_LABEL.match(segment):
				value = segment[label.end() :].strip()
				kind = label.group(1).lower()
				if value and kind in ("company", "organisation", "organization", "employer", "firm", "client"):
					labelled.setdefault("company", value)
				elif value and kind in ("designation", "position", "role", "job title", "title"):
					labelled.setdefault("designation", value)
				elif value and kind in ("location", "place"):
					labelled.setdefault("location", value)
				continue
			bits = [b.strip(" ()") for b in segment.split(",") if b.strip(" ()")]
			parts.append(bits[0])
			for bit in bits[1:]:
				if len(bit.split()) <= 3 and not TITLE.search(bit) and not COMPANY.search(bit):
					tails.append(bit)
				else:
					parts.append(bit)
	return parts, labelled, tails


def _role(parts, labelled, tails):
	company, designation = labelled.get("company"), labelled.get("designation")
	unsure = []
	for part in parts:
		title, firm = len(TITLE.findall(part)), len(COMPANY.findall(part))
		if firm > title and not company:
			company = part
		elif title > firm and not designation:
			designation = part
		elif part not in (company, designation):
			unsure.append(part)
	for part in unsure:
		if not company:
			company = part
		elif not designation:
			designation = part
	location = labelled.get("location") or (", ".join(tails[:2]) if tails else None)
	return company, designation, location


def _experience(lines, today):
	anchors = [i for i, line in enumerate(lines) if RANGE.search(line) or SINCE.search(line)]
	starts = []
	for k, anchor in enumerate(anchors):
		low = anchors[k - 1] + 1 if k else 0
		start = anchor
		while start - 1 >= low and anchor - (start - 1) <= 2 and _title_like(lines[start - 1]):
			start -= 1
		starts.append(start)

	rows = []
	for k, anchor in enumerate(anchors):
		end = starts[k + 1] if k + 1 < len(anchors) else len(lines)
		line = lines[anchor]
		match = RANGE.search(line)
		if match:
			begin, finish = match.group(1), match.group(2)
		else:
			match = SINCE.search(line)
			begin, finish = match.group(1) or match.group(2), "present"
		rest = f"{line[: match.start()]} | {line[match.end() :]}"
		head = lines[starts[k] : anchor]
		parts, labelled, tails = _parts([*head, rest])
		body = anchor + 1
		# "Jan 2019 - Present" alone on its line: the role is on the next lines
		while not (parts or labelled) and body < end and body <= anchor + 2 and _title_like(lines[body]):
			more = _parts([lines[body]])
			parts, labelled, tails = parts + more[0], {**more[1], **labelled}, tails + more[2]
			body += 1
		# "Company: ..." / "Designation: ..." lines under the dates
		while body < end and body <= anchor + 3 and FIELD_LABEL.match(_unbullet(lines[body])):
			labelled = {**_parts([lines[body]])[1], **labelled}
			body += 1
		company, designation, location = _role(parts, labelled, tails)
		# "ABC Ltd | Jan 2019 - Present" then "Senior Engineer" on the next line
		if body < end and not (company and designation) and _title_like(lines[body]) and len(lines[body].split()) <= 6:
			extra = _unbullet(lines[body])
			if not designation and (TITLE.search(extra) or company):
				designation, body = extra, body + 1
			elif not company:
				company, body = extra, body + 1
		if not (company or designation):
			continue

		current = bool(re.fullmatch(CURRENT, finish.strip(), re.I))
		from_date = _iso(_year_month(begin, today), today)
		to_date = None if current else _iso(_year_month(finish, today), today, end=True)
		if from_date and to_date and to_date < from_date:
			to_date = None
		description = "\n".join(
			_unbullet(text) for text in lines[body:end] if _unbullet(text) and not FIELD_LABEL.match(_unbullet(text))
		)
		rows.append(
			{
				"company": _cap(company) or None,
				"designation": _cap(designation) or None,
				"from_date": from_date,
				"to_date": to_date,
				"currently_working": 1 if current else 0,
				"location": _cap(location) or None,
				"description": _cap_block(description) or None,
			}
		)
	return rows[:MAX_ROWS]


# ------------------------------------------------------------- education


def _degree(line):
	if DEGREE_START.match(line.strip()):
		word = line.strip()[:2]
		return ("Post Graduate" if word[0] == "M" else "Graduate"), re.match(r"\w+", line.strip())
	for level, pattern in DEGREE_PATTERNS:
		if match := pattern.search(line):
			return level, match
	return None, None


def _strip_dates(text):
	text = RANGE.sub(" ", text)
	text = SCORE.sub(" ", text)
	text = re.sub(rf"\b(?:{MONTH}\.?\s*)?{YEAR}\b", " ", text, flags=re.I)
	text = re.sub(r"\(\s*\)|\b(?:passed\s+out|passing|year|batch|class\s+of)\b\s*[:\-]?", " ", text, flags=re.I)
	return _cap(re.sub(r"\s+", " ", text))


def _education(lines, today):
	starts = [i for i, line in enumerate(lines) if _degree(line)[0]]
	rows, seen = [], set()
	for k, start in enumerate(starts):
		end = min(starts[k + 1] if k + 1 < len(starts) else len(lines), start + 4)
		entry = [_unbullet(line) for line in lines[start:end]]
		text = "\n".join(entry)
		level, match = _degree(entry[0])

		segments = []
		for line in entry:
			for segment in re.split(r"\s*(?:\||\t|\s[\-\u2013\u2014]\s)\s*", line):
				if _degree(segment)[0] and INSTITUTION.search(segment) and "," in segment:
					segments += segment.split(",")
				else:
					segments.append(segment)
		segments = [s.strip(" ,;:") for s in segments if s.strip(" ,;:")]
		qualification = next((s for s in segments if _degree(s)[0]), entry[0])
		institution = next((s for s in segments if s != qualification and INSTITUTION.search(s)), None)
		if institution:  # "National Institute of Technology", "Calicut"
			after = segments[segments.index(institution) + 1 : segments.index(institution) + 2]
			if after and re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .'\-]){1,30}", after[0]) and len(after[0].split()) <= 2:
				if not (_degree(after[0])[0] or INSTITUTION.search(after[0])):
					institution = f"{institution}, {after[0]}"
		if not institution and (split := re.search(r"\s(?:from|at)\s(.+)$", qualification, re.I)):
			institution, qualification = split.group(1), qualification[: split.start()]
		if institution and institution in qualification and institution != qualification:
			qualification = qualification.replace(institution, " ")

		qualification = _strip_dates(qualification)
		if not qualification:
			continue
		specialisation = None
		if found := re.search(r"\bin\s+([^\W\d_][^,()|]{2,60})", qualification, re.I):
			specialisation = found.group(1)
		elif found := re.search(r"\(([^\W\d_][^()]{2,60})\)", qualification):
			specialisation = found.group(1)
		else:
			_level, degree = _degree(qualification)
			after = qualification[degree.end() :].strip(" .:-,") if degree else ""
			if after and not re.match(r"(?:of|in)\b", after, re.I) and len(after.split()) <= 5:
				specialisation = after

		years = [int(y) for y in re.findall(YEAR, text) if 1950 <= int(y) <= today.year + 6]
		score = None
		if found := SCORE.search(text):
			if found.group(1) or found.group(2):
				score = f"{found.group(1) or found.group(2)} CGPA"
			else:
				score = f"{found.group(3)}%"
		if level == "Graduate" and IN_PROGRESS.search(text):
			level = "Under Graduate"

		key = _letters(qualification)
		if key in seen:
			continue
		seen.add(key)
		rows.append(
			{
				"qualification": qualification,
				"level": level,
				"institution": _strip_dates(institution) or None if institution else None,
				"specialisation": _cap(specialisation) or None if specialisation else None,
				"year_of_passing": max(years) if years else None,
				"score": score,
			}
		)
	return rows[:MAX_ROWS]


# ---------------------------------------------------------------- skills


def _clean_skill(token):
	token = SKILL_PREFIX.sub("", _unbullet(token)).strip(" .:;-")
	token = re.sub(r"\s*\((?:basic|beginner|intermediate|advanced|expert|good|excellent)\)$", "", token, flags=re.I)
	if not token or len(token) > 50 or len(token.split()) > 4 or _letters(token) in SKILL_STOP:
		return None
	if re.fullmatch(r"[\d\s.%]+", token) or re.search(r"\byears?\b", token, re.I):
		return None
	return token


def _skills(text, skill_lines, skill_names):
	found, seen = [], set()
	index = {_key(name): name for name in skill_names}

	def add(name):
		key = _key(name)
		if key and key not in seen:
			seen.add(key)
			found.append(index.get(key, name))

	# 1. the CV's own skills section: "Python, SQL" or "Languages: Python, Java"
	for line in skill_lines:
		if re.match(r"^[^:]{2,40}:\s*\S", line) and re.search(r"[,;|\u2022]", line.split(":", 1)[1]):
			line = line.split(":", 1)[1]
		for token in re.split(r"[,;|\u2022\u25cf\u25aa\u00b7\uf0b7]|\s{2,}|\t", line):
			if name := _clean_skill(token):
				add(name)
	# 2. the site's Skill list, anywhere in the CV (short names only in the skills section)
	lowered = re.sub(r"\s+", " ", (text or "").lower())
	section = "\n".join(skill_lines)
	listed = " | ".join(found).lower()  # "Excel" is already in "MS Excel"
	for name in skill_names:
		if skill_found(name, listed):
			continue
		if len(_key(name)) < 3:
			if re.search(r"(?<![\w+#])" + re.escape(name) + r"(?![\w+#])", section):
				add(name)
		elif skill_found(name, lowered):
			add(name)
	return found[:MAX_SKILLS]


# ------------------------------------------------------------------ draft


def parse_text(text, skill_names=(), countries=(), today=None):
	"""What the CV text says, in Candidate Profile terms (only what was found)."""
	today = today or date.today()
	lines = [re.sub(r"\s+", " ", line).strip() for line in (text or "").splitlines()]
	lines = [line for line in lines if line]
	sections = _sections(lines)
	header = sections.get("header", [])[:15]
	contact = header + sections.get("personal", [])
	labels = _labels(lines)
	places = Places(countries)

	personal = {}
	name_index, name = _name(labels.get("name"), header)
	if name:
		personal["first_name"], personal["last_name"] = (_cap(part) for part in _split_name(name))
	if phone := _phone(labels.get("phone", []) + contact):
		personal["phone"] = phone
	if dob := next((d for d in (_full_date(v, today) for v in labels.get("dob", [])) if d), None):
		personal["date_of_birth"] = dob
	if nationality := next((n for n in (places.nationality(v) for v in labels.get("nationality", [])) if n), None):
		personal["nationality"] = nationality

	# city and country: "Location:" / "Place:", then a "Kochi, Kerala" line at the top
	found = [places.city_country(value, need_place=False) for value in labels.get("location", [])]
	for line in header:
		for part in re.split(r"\s*[|\u2022\u00b7\t]\s*", line):
			part = re.sub(r"^\w+\s*:\s*|[\s\-\u2013,]*\d{5,6}\s*$", "", part)  # "Address:", PIN code
			if not re.search(r"[@\d]|https?:|www\.", part):
				found.append(places.city_country(part))
	city = next((c for c, _country in found if c), None)
	country = next((c for _city, c in found if c), None)
	address = (labels.get("address") or labels.get("permanent_address") or [None])[0]
	if address and not country:
		bits = [b.strip() for b in re.split(r"[,\-\u2013]", address)]
		country = next((places.country(b) for b in bits if places.country(b)), None)
		if not country and any(places.is_state(b) for b in bits):
			country = places.countries.get("india")
	if city:
		personal["current_city"] = _cap(city)
	if country:
		personal["current_country"] = country
	if address:
		personal["address"] = _cap_block(address, 500)
	if linkedin := _linkedin(text):
		personal["linkedin"] = linkedin
	if portfolio := _portfolio("\n".join(contact), text):
		personal["portfolio"] = portfolio

	experience = _experience(sections.get("experience", []), today)
	education = _education(sections.get("education", []), today)
	skills = _skills(text, sections.get("skills", []), skill_names)

	professional = {}
	if headline := _headline(header, name_index, experience):
		professional["headline"] = _cap(headline)
	current = next((row for row in experience if row.get("currently_working")), None)
	if current and current.get("company"):
		professional["current_employer"] = current["company"]
	summary_lines = [_unbullet(line) for line in sections.get("summary", []) if _unbullet(line)]
	if summary_lines:
		joiner = "\n" if any(BULLET.match(line) for line in sections["summary"]) else " "
		professional["summary"] = _cap_block(joiner.join(summary_lines))

	return {
		"personal": {key: value for key, value in personal.items() if value},
		"professional": {key: value for key, value in professional.items() if value},
		"skills": [{"skill": _cap(name)} for name in skills],
		"experience": experience,
		"education": education,
	}


def draft_for(profile):
	"""The preview for api.parse_cv, from the profile's stored CV text."""
	text = profile.resume_text or ""
	if len(text.strip()) < MIN_TEXT:
		return {"readable": False, "ocr": ocr_available()}
	draft = parse_text(
		text,
		skill_names=frappe.get_all("Skill", pluck="name"),
		countries=frappe.get_all("Country", pluck="name"),
		today=getdate(nowdate()),
	)
	draft["readable"] = True
	return draft
