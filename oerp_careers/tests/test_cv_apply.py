"""Duplicate check when CV rows are saved (api._row_key). No site needed:

    ./env/bin/python -m unittest oerp_careers.tests.test_cv_apply"""

import unittest

from oerp_careers.api import _row_key


class RowKeys(unittest.TestCase):
	def test_skills_keep_plus_and_hash(self):
		keys = {_row_key("skills", {"skill": s}) for s in ("C", "C++", "C#")}
		self.assertEqual(len(keys), 3)

	def test_skills_ignore_case_and_spacing(self):
		self.assertEqual(_row_key("skills", {"skill": "MS Excel"}), _row_key("skills", {"skill": "ms-excel"}))

	def test_jobs_same_company_and_start_month(self):
		a = _row_key("experience", {"company": "Bharat Refineries Ltd", "from_date": "2019-01-01"})
		b = _row_key("experience", {"company": " bharat refineries ltd", "from_date": "2019-01-15"})
		c = _row_key("experience", {"company": "Bharat Refineries Ltd", "from_date": "2019-02-01"})
		self.assertEqual(a, b)
		self.assertNotEqual(a, c)


if __name__ == "__main__":
	unittest.main()
