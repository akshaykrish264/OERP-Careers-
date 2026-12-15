import { boot } from './boot'

// ERPNext sends dates as "yyyy-mm-dd" and datetimes as "yyyy-mm-dd hh:mm:ss[.ffffff]"
// in the system time zone. They are kept as "wall clock" values: parsed as if
// UTC and never converted, so the candidate sees the same times as HR.

export function parseWall(value?: string | null): number | null {
	if (!value) return null
	const m = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(value)
	if (!m) return null
	return Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0))
}

const serverNow = parseWall(boot.now)
const offset = serverNow != null ? serverNow - Date.now() : 0

export const nowWall = () => Date.now() + offset

const pad = (n: number) => String(n).padStart(2, '0')
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

/** "12 Mar 2026" */
export function formatDate(value?: string | null): string {
	const t = parseWall(value)
	if (t == null) return ''
	const d = new Date(t)
	return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

/** "Thu, 12 Mar 2026" */
export function formatLongDate(value?: string | null): string {
	const t = parseWall(value)
	if (t == null) return ''
	return `${DAYS[new Date(t).getUTCDay()]}, ${formatDate(value)}`
}

/** "10:30 AM" from "10:30" / "10:30:00" */
export function formatTime(value?: string | null): string {
	if (!value) return ''
	const [h, m] = value.split(':').map(Number)
	if (Number.isNaN(h)) return value
	const suffix = h >= 12 ? 'PM' : 'AM'
	const hour = h % 12 === 0 ? 12 : h % 12
	return `${hour}:${pad(m || 0)} ${suffix}`
}

export function monthYear(value?: string | null): string {
	const t = parseWall(value)
	if (t == null) return ''
	const d = new Date(t)
	return `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

/** "today", "yesterday", "3 days ago", else the date */
export function relativeDay(value?: string | null): string {
	const t = parseWall(value)
	if (t == null) return ''
	const days = Math.floor((Date.UTC(...todayParts()) - Date.UTC(...dayParts(t))) / 86400000)
	if (days === 0) return 'today'
	if (days === 1) return 'yesterday'
	if (days > 1 && days < 14) return `${days} days ago`
	return formatDate(value)
}

/** Days from today to a date (negative in the past). */
export function daysUntil(value?: string | null): number | null {
	const t = parseWall(value)
	if (t == null) return null
	return Math.round((Date.UTC(...dayParts(t)) - Date.UTC(...todayParts())) / 86400000)
}

function dayParts(t: number): [number, number, number] {
	const d = new Date(t)
	return [d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()]
}

function todayParts(): [number, number, number] {
	return dayParts(nowWall())
}

export function todayIso(): string {
	const d = new Date(nowWall())
	return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`
}

function locale(): string {
	switch (boot.number_format) {
		case '#,##,###.##':
			return 'en-IN'
		case '#.###,##':
			return 'de-DE'
		case '# ###.##':
		case '# ###,##':
			return 'fr-FR'
		default:
			return 'en-US'
	}
}

export function currencySymbol(currency?: string | null): string {
	if (!currency) return ''
	return boot.currency_symbols?.[currency] || currency
}

export function formatMoney(value?: number | null, currency?: string | null, decimals = 0): string {
	const symbol = currencySymbol(currency || boot.currency)
	const text = new Intl.NumberFormat(locale(), { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(
		Number(value || 0),
	)
	return symbol ? `${symbol} ${text}` : text
}

/** Compact amount: 12,00,000 -> "12 L" (en-IN) or "1.2M". */
export function formatCompactMoney(value: number, currency?: string | null): string {
	const symbol = currencySymbol(currency || boot.currency)
	const n = Math.abs(value)
	let text: string
	if (locale() === 'en-IN') {
		if (n >= 1e7) text = `${+(value / 1e7).toFixed(2)} Cr`
		else if (n >= 1e5) text = `${+(value / 1e5).toFixed(2)} L`
		else text = new Intl.NumberFormat('en-IN').format(value)
	} else {
		text = new Intl.NumberFormat(locale(), { notation: 'compact', maximumFractionDigits: 1 }).format(value)
	}
	return symbol ? `${symbol} ${text}` : text
}

export function formatBytes(bytes?: number | null): string {
	const n = Number(bytes || 0)
	if (!n) return ''
	if (n < 1024) return `${n} B`
	if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`
	return `${(n / 1024 / 1024).toFixed(1)} MB`
}

export function initials(text?: string | null): string {
	const words = (text || '').replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean)
	if (!words.length) return 'NA'
	return (words.length === 1 ? words[0].slice(0, 2) : words[0][0] + words[1][0]).toUpperCase()
}

export function years(value?: number | null): string {
	const n = Number(value || 0)
	if (!n) return 'Fresher'
	return `${+n.toFixed(1)} yr${n === 1 ? '' : 's'}`
}
