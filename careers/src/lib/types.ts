// Shapes returned by oerp_careers.api

export type Stage =
	| 'Applied'
	| 'Shortlisted'
	| 'Interview'
	| 'Selected'
	| 'Offer Sent'
	| 'Offer Accepted'
	| 'Hired'
	| 'Offer Declined'
	| 'Not Selected'
	| 'On Hold'

export interface FileRef {
	name: string
	url: string | null
	size?: number | null
	fid?: string
}

export interface ChecklistItem {
	key: string
	label: string
	done: boolean
}

export interface Salary {
	currency: string | null
	lower: number
	upper: number
	per: string
}

export interface OpeningCard {
	name: string
	job_title: string
	designation: string
	department: string | null
	location: string | null
	employment_type: string | null
	work_mode: string | null
	experience_level: string | null
	min_experience: number
	salary: Salary | null
	posted_on: string | null
	closes_on: string | null
	summary: string
	skills: { skill: string; importance: string }[]
	vacancies: number | null
	company: string
	application: { name: string; stage: Stage } | null
	match: number | null
}

export interface OpeningDetail extends OpeningCard {
	description: string
	is_open: boolean
	company_name: string | null
	applications_received: number | null
	missing?: ChecklistItem[]
	can_apply?: boolean
	matched_skills?: string[]
	missing_skills?: string[]
	profile_defaults?: {
		expected_salary: number | null
		notice_period_days: number | null
		salary_currency: string | null
		resume: FileRef | null
		id_type: string | null
		id_number: string | null
		phone: string | null
		total_experience: number
	}
}

export interface OpeningsResponse {
	openings: OpeningCard[]
	facets: { departments: string[]; locations: string[]; employment_types: string[]; work_modes: string[] }
	total: number
}

export interface ApplicationRow {
	name: string
	opening: string
	job_title: string
	designation: string
	department: string | null
	location: string | null
	employment_type: string | null
	work_mode: string | null
	applied_on: string
	stage: Stage
	next_step: string
}

export interface TimelineStep {
	label: string
	state: 'done' | 'current' | 'upcoming' | 'failed' | 'hold'
	date: string | null
}

export interface Interview {
	name: string
	application: string
	opening: string | null
	job_title: string
	round: string
	round_type: string | null
	date: string | null
	from_time: string | null
	to_time: string | null
	status: 'Scheduled' | 'Under Review' | 'Cleared' | 'Not Cleared' | 'Cancelled'
	mode: string | null
	location: string | null
	meeting_link: string | null
	instructions: string | null
	response: 'Awaiting Response' | 'Accepted' | 'Reschedule Requested'
	responded_on: string | null
	reschedule_reason: string | null
	preferred_date: string | null
	preferred_time: string | null
	panel_size: number
	upcoming: boolean
	can_respond: boolean
	shared: number
}

export interface FeedbackItem extends Interview {
	feedback?: string | null
	rating?: number | null
	skills?: { skill: string; rating: number }[]
	comments?: { label: string; result: string | null; feedback: string | null; rating: number | null }[]
}

export interface RequiredDocument {
	document_type: string
	mandatory: number
	description: string | null
	uploaded: {
		name: string
		status: string
		uploaded_on: string | null
		remarks: string | null
		file: FileRef | null
	} | null
}

export interface Offer {
	name: string
	application: string
	job_title: string
	designation: string
	company: string
	department: string | null
	branch: string | null
	employment_type: string | null
	offer_date: string | null
	joining_date: string | null
	valid_till: string | null
	ctc: number | null
	currency: string | null
	status: 'Awaiting Response' | 'Accepted' | 'Rejected' | 'Cancelled'
	responded_on: string | null
	remarks: string | null
	documents_submitted: number
	employee: string | null
	expired: boolean
	can_respond: boolean
	needs_joining: boolean
	pdf_url: string
	terms?: { term: string; value: string }[]
	letter_html?: string
	required_documents?: RequiredDocument[]
	joining?: Record<string, string | null>
	required_joining?: string[]
}

export interface ApplicationDetail extends ApplicationRow {
	cover_letter: string | null
	resume: FileRef | null
	expected_salary: number | null
	currency: string | null
	notice_period_days: number | null
	interviews: Interview[]
	offer: Offer | null
	timeline: TimelineStep[]
	opening_open: boolean
}

export interface SkillRow {
	skill: string
	level: string | null
	years: number | null
}
export interface ExperienceRow {
	company: string
	designation: string | null
	from_date: string | null
	to_date: string | null
	currently_working: number
	location: string | null
	description: string | null
}
export interface EducationRow {
	qualification: string
	level: string | null
	institution: string | null
	specialisation: string | null
	year_of_passing: number | null
	score: string | null
}

export interface Profile {
	name: string
	email: string
	full_name: string
	first_name: string | null
	last_name: string | null
	phone: string | null
	gender: string | null
	date_of_birth: string | null
	nationality: string | null
	current_city: string | null
	current_country: string | null
	address: string | null
	linkedin: string | null
	portfolio: string | null
	headline: string | null
	current_employer: string | null
	total_experience: number | null
	is_fresher: number
	notice_period_days: number | null
	salary_currency: string | null
	current_salary: number | null
	expected_salary: number | null
	summary: string | null
	id_type: string | null
	id_number: string | null
	id_expiry: string | null
	completion: number
	checklist: ChecklistItem[]
	years: number
	resume: FileRef | null
	resume_updated_on: string | null
	id_proof: FileRef | null
	photo: FileRef | null
	skills: SkillRow[]
	experience: ExperienceRow[]
	education: EducationRow[]
	documents: {
		name: string
		document_type: string
		job_offer: string | null
		status: string
		uploaded_on: string | null
		remarks: string | null
		file: FileRef | null
	}[]
	[key: string]: unknown
}

/** What oerp_careers.api.parse_cv read from the CV (only what it found). */
export interface CvDraft {
	readable: boolean
	/** Unreadable CV: whether the server can OCR scanned PDFs (Tesseract) */
	ocr?: boolean
	personal?: Record<string, string>
	professional?: Record<string, string>
	skills?: { skill: string }[]
	experience?: Partial<ExperienceRow>[]
	education?: Partial<EducationRow>[]
}

export interface FormOptions {
	genders: string[]
	countries: string[]
	currencies: string[]
	skills: string[]
	id_types: string[]
	education_levels: string[]
	skill_levels: string[]
	marital_status: string[]
	blood_groups: string[]
}

export interface Dashboard {
	profile: { completion: number; checklist: ChecklistItem[]; full_name: string; headline: string | null; photo: string | null }
	counts: {
		applications: number
		active: number
		interviews: number
		awaiting_response: number
		offers: number
		open_jobs: number
	}
	applications: ApplicationRow[]
	interviews: Interview[]
	results: Interview[]
	offer: Offer | null
	stages: Record<string, number>
	recommended: OpeningCard[]
}
