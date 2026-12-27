"""ATS score rules (ats.py). No site needed:

    ./env/bin/python -m unittest oerp_careers.tests.test_ats_score"""

import unittest
from datetime import date

from oerp_careers import ats

TODAY = date(2026, 12, 27)

PROCESS_JD = (
	"<h3>About the role</h3><p>Own process design for crude and secondary units.</p>"
	"<h3>What you need</h3><ul><li>B.E. / B.Tech in Chemical Engineering</li>"
	"<li>6+ years in refinery or petrochemical process engineering</li></ul>"
)
SKILLS = [("Process Design", 2, "Must Have"), ("HAZOP", 2, "Must Have"), ("Refinery Operations", 1, "Nice to Have")]


def job(designation, start, end=None, description=None):
	return {
		"designation": designation,
		"from_date": start,
		"to_date": end,
		"currently_working": 0 if end else 1,
		"description": description,
	}


class RequiredEducation(unittest.TestCase):
	def test_degree_and_field(self):
		self.assertEqual(ats.required_education(PROCESS_JD), ("Graduate", ["chemical"]))

	def test_diploma_with_two_fields(self):
		level, fields = ats.required_education("<li>Diploma in Instrumentation or Electronics</li>")
		self.assertEqual((level, set(fields)), ("Diploma", {"instrumentation", "electronics"}))

	def test_a_plus_is_not_required(self):
		self.assertEqual(ats.required_education("<li>Any graduate; supply chain qualification is a plus</li>"), ("Graduate", []))
		self.assertEqual(ats.required_education("<li>B.Tech in Mechanical (M.Tech preferred)</li>"), ("Graduate", ["mechanical"]))
		self.assertEqual(ats.required_education("<li>M.Tech preferred</li>"), (None, []))

	def test_lowest_degree_named(self):
		self.assertEqual(ats.required_education("<li>B.Tech or Diploma in Mechanical</li>")[0], "Diploma")

	def test_words_that_are_not_degrees(self):
		jd = "<p>Run the site HSE programme for crude and secondary units.</p><li>NEBOSH IGC or equivalent</li>"
		self.assertEqual(ats.required_education(jd), (None, []))


class TitlesAndJobs(unittest.TestCase):
	def test_title_words(self):
		self.assertEqual(ats.title_words("Senior Process Engineer", "Engineer"), ({"process"}, {"engineer"}))

	def test_field_synonyms(self):
		fields, _roles = ats.title_words("Procurement Executive")
		self.assertIn("purchase", fields)

	def test_stem(self):
		self.assertEqual(ats._stem("instrumentation"), "instrument")
		self.assertEqual(ats._stem("drilling"), "drill")
		self.assertEqual(ats._stem("process"), "process")

	def test_related_by_title_or_skill(self):
		fields, roles = ats.title_words("Senior Process Engineer")
		skills = [s for s, _w, _i in SKILLS]
		self.assertTrue(ats.job_related(job("Process Engineer", "2019-01-01"), fields, roles, skills))
		self.assertFalse(ats.job_related(job("Production Engineer", "2019-01-01", description="Shift in-charge"), fields, roles, skills))
		self.assertTrue(ats.job_related(job("Engineer", "2019-01-01", description="Led 4 HAZOP studies"), fields, roles, skills))

	def test_related_by_synonym(self):
		fields, roles = ats.title_words("Procurement Executive")
		self.assertTrue(ats.job_related(job("Purchase Executive", "2021-06-01"), fields, roles, []))


class Experience(unittest.TestCase):
	def part(self, years, jobs, level="Senior", minimum=6):
		fields, roles = ats.title_words("Senior Process Engineer")
		return ats.experience_part(level, minimum, years, jobs, fields, roles, ["Process Design", "HAZOP"], TODAY)

	def test_related_years_meet_the_minimum(self):
		self.assertEqual(self.part(9, [job("Process Engineer", "2017-07-01")]).ratio, 1.0)

	def test_unrelated_years_count_once_of_three(self):
		result = self.part(11, [job("Production Engineer", "2015-08-01")])
		self.assertAlmostEqual(result.ratio, 1 / 3)
		self.assertEqual(result.related_years, 0)

	def test_related_years_against_the_minimum(self):
		result = self.part(11, [job("Production Engineer", "2015-08-01", "2023-12-31"), job("Process Engineer", "2024-01-01")])
		self.assertAlmostEqual(result.ratio, (1 + 2 * result.related_years / 6) / 3, places=2)
		self.assertEqual(result.related, ["Process Engineer"])

	def test_no_work_history_counts_the_total_only(self):
		result = self.part(4, [])
		self.assertAlmostEqual(result.ratio, 4 / 6)
		self.assertFalse(result.checked)

	def test_level_gives_the_minimum(self):
		self.assertEqual(self.part(0, [], level="Entry Level", minimum=0).ratio, 1.0)
		self.assertEqual(self.part(1, [], level="Mid Level", minimum=0).minimum, 2)

	def test_lead_role(self):
		lead = self.part(9, [job("Lead Process Engineer", "2017-07-01")], level="Lead / Manager", minimum=8)
		staff = self.part(9, [job("Process Engineer", "2017-07-01")], level="Lead / Manager", minimum=8)
		self.assertTrue(lead.lead)
		self.assertAlmostEqual(lead.ratio - staff.ratio, 1 / 4)

	def test_above_the_usual_range_is_only_noted(self):
		result = self.part(12, [job("Process Engineer", "2014-01-01")])
		self.assertTrue(result.above)
		self.assertEqual(result.ratio, 1.0)


class Education(unittest.TestCase):
	def test_level_and_field(self):
		rows = [{"qualification": "B.Tech Chemical Engineering", "level": "Graduate"}]
		self.assertEqual(ats.education_part("Graduate", ["chemical"], rows)[0], 1.0)

	def test_other_field(self):
		rows = [{"qualification": "B.E. Mechanical", "level": "Graduate"}]
		ratio, _best, found = ats.education_part("Graduate", ["chemical"], rows)
		self.assertAlmostEqual(ratio, 0.6)
		self.assertFalse(found)

	def test_one_level_below(self):
		rows = [{"qualification": "Diploma in Chemical Engineering"}]
		self.assertAlmostEqual(ats.education_part("Graduate", ["chemical"], rows)[0], 0.6 * 0.4 + 0.4)

	def test_level_read_from_the_qualification(self):
		self.assertEqual(ats.education_level({"qualification": "M.Tech Process Engineering"}), 3)

	def test_nothing_listed(self):
		self.assertEqual(ats.education_part("Graduate", [], [])[0], 0.0)


class Skills(unittest.TestCase):
	def test_credit_by_level_and_evidence(self):
		text = ats._norm("process design hazop refinery operations")
		rated = [("Process Design", "Expert", 7), ("HAZOP", "Beginner", 1)]
		ratio, matched, missing, lower = ats.skills_part(SKILLS, text, rated, work_text="")
		self.assertEqual(len(matched), 3)
		self.assertEqual(missing, [])
		self.assertAlmostEqual(ratio, (2 * 1.0 + 2 * 0.6 + 1 * 0.85) / 5)
		self.assertEqual(lower, [("HAZOP", "Beginner"), ("Refinery Operations", None)])

	def test_unrated_skill_used_at_work_counts_in_full(self):
		text = ats._norm("process design hazop refinery operations")
		ratio, *_rest = ats.skills_part(SKILLS, text, [], work_text=ats._norm("hazop process design refinery operations"))
		self.assertEqual(ratio, 1.0)

	def test_missing_skill(self):
		ratio, _matched, missing, _lower = ats.skills_part(SKILLS, ats._norm("refinery operations"), [], "refinery operations")
		self.assertEqual(missing, ["Process Design", "HAZOP"])
		self.assertAlmostEqual(ratio, 1 / 5)


class Completeness(unittest.TestCase):
	def test_full_cv_and_profile(self):
		text = "Priya Menon priya@example.com " + "x" * 300
		cv = {"experience": [{}], "education": [{}], "skills": [{}, {}, {}]}
		profile = {"summary": "Engineer", "experience": [{"description": "Design"}]}
		self.assertTrue(all(done for _check, done in ats.completeness_checks(text, cv, profile)))

	def test_thin_cv(self):
		checks = dict(ats.completeness_checks("Rohit Bansal, Process Engineer", {}, None))
		self.assertEqual(sum(checks.values()), 0)
		self.assertNotIn("summary", checks)  # no profile: only the CV is checked

	def test_fresher_needs_no_work_history(self):
		checks = dict(ats.completeness_checks("", {}, {"is_fresher": 1, "summary": "Graduate"}))
		self.assertTrue(checks["cv_work"])
		self.assertTrue(checks["jobs_described"])


if __name__ == "__main__":
	unittest.main()
