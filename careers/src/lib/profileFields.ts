import type { FieldSpec } from '@/components/forms'
import { todayIso } from './format'

/* Profile form fields, shared by the profile page and the CV preview. */

export const sixteenYearsAgo = () => {
	const [y, m, d] = todayIso().split('-')
	return `${Number(y) - 16}-${m}-${d}`
}

export const PERSONAL: FieldSpec[] = [
	{ key: 'first_name', label: 'First name', required: true },
	{ key: 'last_name', label: 'Last name' },
	{ key: 'phone', label: 'Mobile number', type: 'tel', required: true, placeholder: '+91 98765 43210' },
	{ key: 'gender', label: 'Gender', type: 'select', options: 'genders', required: true },
	{ key: 'date_of_birth', label: 'Date of birth', type: 'date', required: true },
	{ key: 'nationality', label: 'Nationality', type: 'select', options: 'countries' },
	{ key: 'current_city', label: 'Current city', required: true },
	{ key: 'current_country', label: 'Current country', type: 'select', options: 'countries', required: true },
	{ key: 'address', label: 'Current address', type: 'textarea', wide: true },
	{ key: 'linkedin', label: 'LinkedIn profile', type: 'url', placeholder: 'https://www.linkedin.com/in/...' },
	{ key: 'portfolio', label: 'Portfolio or website', type: 'url', placeholder: 'https://' },
]

export const PROFESSIONAL: FieldSpec[] = [
	{ key: 'headline', label: 'Headline', wide: true, placeholder: 'e.g. Process Engineer with 6 years in refinery operations' },
	{ key: 'is_fresher', label: 'Fresher', type: 'check', placeholder: 'I am a fresher (no work experience yet)', wide: true },
	{ key: 'current_employer', label: 'Current employer', disabledWhen: 'is_fresher' },
	{ key: 'total_experience', label: 'Total experience (years)', type: 'number', min: 0, max: 60, step: '0.5', hint: 'Leave empty to calculate from your work history.', disabledWhen: 'is_fresher' },
	{ key: 'notice_period_days', label: 'Notice period (days)', type: 'number', min: 0, max: 365 },
	{ key: 'salary_currency', label: 'Salary currency', type: 'select', options: 'currencies' },
	{ key: 'current_salary', label: 'Current salary (per year)', type: 'number', min: 0, step: 'any', disabledWhen: 'is_fresher' },
	{ key: 'expected_salary', label: 'Expected salary (per year)', type: 'number', min: 0, step: 'any' },
	{ key: 'summary', label: 'About me', type: 'textarea', wide: true, placeholder: 'A short summary of your experience and strengths' },
]

export const ID: FieldSpec[] = [
	{ key: 'id_type', label: 'ID type', type: 'select', options: 'id_types', required: true },
	{ key: 'id_number', label: 'ID number', required: true },
	{ key: 'id_expiry', label: 'Expiry date', type: 'date', hint: 'If your ID has one (passport, licence).' },
]

export const SKILL: FieldSpec[] = [
	{ key: 'skill', label: 'Skill', type: 'skill', required: true, placeholder: 'e.g. Python, HAZOP, SAP MM' },
	{ key: 'level', label: 'Level', type: 'select', options: 'skill_levels' },
	{ key: 'years', label: 'Years', type: 'number', min: 0, max: 60, step: '0.5' },
]

export const EXPERIENCE: FieldSpec[] = [
	{ key: 'company', label: 'Company', required: true },
	{ key: 'designation', label: 'Job title' },
	{ key: 'from_date', label: 'From', type: 'date' },
	{ key: 'to_date', label: 'To', type: 'date', disabledWhen: 'currently_working' },
	{ key: 'currently_working', label: 'Current job', type: 'check', placeholder: 'I currently work here' },
	{ key: 'location', label: 'Location' },
	{ key: 'description', label: 'What you did', type: 'textarea', wide: true },
]

export const EDUCATION: FieldSpec[] = [
	{ key: 'qualification', label: 'Qualification', required: true, placeholder: 'e.g. B.Tech Chemical Engineering' },
	{ key: 'level', label: 'Level', type: 'select', options: 'education_levels' },
	{ key: 'institution', label: 'Institution' },
	{ key: 'specialisation', label: 'Specialisation' },
	{ key: 'year_of_passing', label: 'Year of passing', type: 'number', min: 1950, max: 2100 },
	{ key: 'score', label: 'Score / grade', placeholder: 'e.g. 8.2 CGPA or 76%' },
]

/* What the CV preview may fill: never gender, salary, notice period or ID details (api.CV_FIELDS). */
export const CV_PERSONAL = PERSONAL.filter((spec) => spec.key !== 'gender')
export const CV_PROFESSIONAL = PROFESSIONAL.filter((spec) => ['headline', 'current_employer', 'summary'].includes(spec.key))
