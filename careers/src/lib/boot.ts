// Boot data rendered into index.html by oerp_careers/www/careers.py
// (oerp_careers.api.session_payload).

export interface Boot {
	user: string
	full_name?: string | null
	email?: string | null
	is_candidate?: boolean
	is_system_user?: boolean
	profile?: string | null
	photo?: string | null
	portal_title: string
	tagline?: string | null
	allow_registration?: number
	registration_note?: string | null
	max_file_size_mb: number
	/** 1: after a CV upload, show the details read from it (Candidate Portal Settings, CV Autofill) */
	cv_autofill?: number
	/** 1: the server has OCR (Tesseract), so a printed CV can be scanned with the camera */
	cv_scan?: number
	company?: string | null
	company_name?: string | null
	currency: string | null
	currency_symbols: Record<string, string>
	date_format: string
	time_format: string
	number_format: string
	now: string
	logo?: string | null
	favicon?: string | null
	app_title?: string
	csrf_token?: string
}

declare global {
	interface Window {
		boot?: Boot
		csrf_token?: string
	}
}

const fallback: Boot = {
	user: 'Guest',
	portal_title: 'Careers',
	max_file_size_mb: 5,
	currency: null,
	currency_symbols: {},
	date_format: 'dd-mm-yyyy',
	time_format: 'HH:mm:ss',
	number_format: '#,###.##',
	now: '',
}

export const boot: Boot = { ...fallback, ...(window.boot || {}) }

export const isGuest = () => !boot.user || boot.user === 'Guest'

export const logoUrl = () => boot.logo || '/assets/frappe/images/frappe-framework-logo.svg'

export const BASE = '/careers'
