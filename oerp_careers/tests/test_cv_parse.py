"""CV autofill rules (cv_parse.parse_text). Pure text in, no site needed:

    ./env/bin/python -m unittest oerp_careers.tests.test_cv_parse

The CVs below are made up."""

import unittest
from datetime import date

from oerp_careers.cv_parse import _full_date, parse_text

TODAY = date(2026, 12, 21)
COUNTRIES = ["India", "United Arab Emirates", "United States", "Jordan"]
SKILLS = ["HAZOP", "Aspen HYSYS", "Python", "SQL", "C", "Django", "Excel"]

# a PDF as pdfminer reads it: headings, "Company | dates" lines, bullets
ENGINEER = """CURRICULUM VITAE
ANJALI MENON
Senior Process Engineer
Kochi, Kerala, India | +91 98765 43210 | anjali.menon@example.com
linkedin.com/in/anjali-menon-12345 | github.com/anjalim
PROFESSIONAL SUMMARY
Process engineer with 8 years in refinery operations and HAZOP studies.
WORK EXPERIENCE
Senior Process Engineer
Bharat Refineries Ltd, Kochi | Jan 2019 - Present
\u2022 Led HAZOP studies for the crude distillation unit
\u2022 Optimised the heat exchanger network
Process Engineer
Coastal Petrochemicals Pvt Ltd | Jun 2015 - Dec 2018
\u2022 Ran process simulations in Aspen HYSYS
EDUCATION
B.Tech in Chemical Engineering, National Institute of Technology, Calicut, 2015, 8.4 CGPA
Higher Secondary (Science) | Kendriya Vidyalaya, Kochi | 2011 | 92%
SKILLS
Aspen HYSYS, HAZOP, Process Simulation, MS Excel
PERSONAL DETAILS
Date of Birth: 12/03/1990
Nationality: Indian
Father's Name: K. Menon
Declaration
I hereby declare that the above details are true.
Place: Kochi Date: 18/12/2026
"""

# dates on their own line, "Company:" labels, "Key Skills:" inline
DEVELOPER = """Rahul Sharma
Email: rahul@example.com | Mobile: 98450 12345
Address: 21, Park Street,
Kolkata, West Bengal - 700016
Career Objective
To work in a challenging environment.
Experience
06/2020 - till date
Software Developer at Infotech Solutions Pvt Ltd, Bengaluru
- Built REST APIs in Python and Django
2018 - 2020
Company: Alpha Systems
Designation: Junior Developer
Education
MCA from Bangalore University (2018) - 72%
B.Sc Computer Science, St. Joseph's College, 2015
Key Skills: Python, Django, SQL, Git, C
"""


def parse(text):
	return parse_text(text, SKILLS, COUNTRIES, TODAY)


class TestEngineerCV(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.draft = parse(ENGINEER)

	def test_personal(self):
		p = self.draft["personal"]
		self.assertEqual((p["first_name"], p["last_name"]), ("Anjali", "Menon"))
		self.assertEqual(p["phone"], "+91 98765 43210")
		self.assertEqual((p["current_city"], p["current_country"]), ("Kochi", "India"))
		self.assertEqual(p["linkedin"], "https://www.linkedin.com/in/anjali-menon-12345")
		self.assertEqual(p["portfolio"], "https://github.com/anjalim")
		self.assertEqual(p["date_of_birth"], "1990-03-12")
		self.assertEqual(p["nationality"], "India")
		self.assertNotIn("email", p)

	def test_professional(self):
		p = self.draft["professional"]
		self.assertEqual(p["headline"], "Senior Process Engineer")
		self.assertEqual(p["current_employer"], "Bharat Refineries Ltd")
		self.assertIn("refinery operations", p["summary"])

	def test_experience(self):
		first, second = self.draft["experience"]
		self.assertEqual(first["company"], "Bharat Refineries Ltd")
		self.assertEqual(first["designation"], "Senior Process Engineer")
		self.assertEqual(first["location"], "Kochi")
		self.assertEqual((first["from_date"], first["to_date"], first["currently_working"]), ("2019-01-01", None, 1))
		self.assertIn("Led HAZOP studies", first["description"])
		self.assertEqual(second["company"], "Coastal Petrochemicals Pvt Ltd")
		self.assertEqual(second["designation"], "Process Engineer")
		self.assertEqual((second["from_date"], second["to_date"]), ("2015-06-01", "2018-12-01"))

	def test_education(self):
		degree, school = self.draft["education"]
		self.assertEqual(degree["qualification"], "B.Tech in Chemical Engineering")
		self.assertEqual(degree["level"], "Graduate")
		self.assertEqual(degree["institution"], "National Institute of Technology, Calicut")
		self.assertEqual(degree["specialisation"], "Chemical Engineering")
		self.assertEqual((degree["year_of_passing"], degree["score"]), (2015, "8.4 CGPA"))
		self.assertEqual(school["level"], "School")
		self.assertEqual(school["institution"], "Kendriya Vidyalaya, Kochi")
		self.assertEqual((school["year_of_passing"], school["score"]), (2011, "92%"))

	def test_skills(self):
		names = [row["skill"] for row in self.draft["skills"]]
		self.assertEqual(names[:4], ["Aspen HYSYS", "HAZOP", "Process Simulation", "MS Excel"])
		self.assertNotIn("C", names)  # one-letter skills only from the skills section
		self.assertNotIn("Excel", names)  # already in "MS Excel"
		self.assertEqual(len(names), len({n.lower() for n in names}))


class TestDeveloperCV(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.draft = parse(DEVELOPER)

	def test_personal(self):
		p = self.draft["personal"]
		self.assertEqual((p["first_name"], p["last_name"]), ("Rahul", "Sharma"))
		self.assertEqual(p["phone"], "98450 12345")
		self.assertEqual((p["current_city"], p["current_country"]), ("Kolkata", "India"))
		self.assertIn("Park Street", p["address"])

	def test_experience(self):
		first, second = self.draft["experience"]
		self.assertEqual((first["designation"], first["company"]), ("Software Developer", "Infotech Solutions Pvt Ltd"))
		self.assertEqual(first["location"], "Bengaluru")
		self.assertEqual((first["from_date"], first["currently_working"]), ("2020-06-01", 1))
		self.assertEqual(first["description"], "Built REST APIs in Python and Django")
		self.assertEqual((second["company"], second["designation"]), ("Alpha Systems", "Junior Developer"))
		self.assertEqual((second["from_date"], second["to_date"]), ("2018-01-01", "2020-12-01"))
		self.assertEqual(self.draft["professional"]["headline"], "Software Developer")

	def test_education(self):
		mca, bsc = self.draft["education"]
		self.assertEqual((mca["qualification"], mca["level"]), ("MCA", "Post Graduate"))
		self.assertEqual((mca["institution"], mca["year_of_passing"], mca["score"]), ("Bangalore University", 2018, "72%"))
		self.assertEqual((bsc["specialisation"], bsc["institution"]), ("Computer Science", "St. Joseph's College"))

	def test_skills(self):
		names = [row["skill"] for row in self.draft["skills"]]
		self.assertEqual(names, ["Python", "Django", "SQL", "Git", "C"])


class TestRules(unittest.TestCase):
	def test_dates_of_birth(self):
		self.assertEqual(_full_date("12/03/1990", TODAY), "1990-03-12")
		self.assertEqual(_full_date("12th March 1990", TODAY), "1990-03-12")
		self.assertEqual(_full_date("March 12, 1990", TODAY), "1990-03-12")
		self.assertEqual(_full_date("1990-03-12", TODAY), "1990-03-12")
		self.assertIsNone(_full_date("01/01/2020", TODAY))  # under 16: the profile would refuse it

	def test_nothing_invented(self):
		draft = parse("Some text that is not a CV at all, with no details in it.")
		self.assertEqual(draft["experience"], [])
		self.assertEqual(draft["education"], [])
		self.assertNotIn("phone", draft["personal"])

	def test_future_start_dropped(self):
		draft = parse("Experience\nTrainee | Delta Labs | Jan 2027 - Present")
		self.assertIsNone(draft["experience"][0]["from_date"])

	def test_year_range_is_not_a_phone(self):
		draft = parse("Asha Rao\nEducation\nB.Com | Mount College | 2014 - 2018 8.2 CGPA")
		self.assertNotIn("phone", draft["personal"])


if __name__ == "__main__":
	unittest.main()
