// Portal branding from Candidate Portal Settings (boot.brand_color, boot.logo_height).
// Sets the theme's CSS variables on <html> before the first render, so every
// bg-brand / text-link / border-brand-line class follows the chosen colour.

import { boot } from './boot'

type RGB = [number, number, number]

const WHITE: RGB = [255, 255, 255]
const BLACK: RGB = [0, 0, 0]
const INK: RGB = [17, 26, 46] // --color-ink

function parseHex(value: string | null | undefined): RGB | null {
	const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec((value || '').trim())
	if (!m) return null
	const hex = m[1].length === 3 ? [...m[1]].map((c) => c + c).join('') : m[1]
	return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)) as RGB
}

const toHex = (c: RGB) => `#${c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`

/** `share` of `b` mixed into `a` (0 keeps a, 1 gives b). */
const mix = (a: RGB, b: RGB, share: number): RGB => a.map((v, i) => v + (b[i] - v) * share) as RGB

/** WCAG relative luminance and contrast ratio. */
function luminance(c: RGB) {
	const [r, g, b] = c.map((v) => {
		const s = v / 255
		return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
	})
	return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: RGB, b: RGB) {
	const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
	return (hi + 0.05) / (lo + 0.05)
}

/** The brand colour darkened just enough to read as text on white (4.5:1). */
function readableOnWhite(c: RGB): RGB {
	for (let share = 0; share <= 1; share += 0.05) {
		const shade = mix(c, BLACK, share)
		if (contrast(shade, WHITE) >= 4.5) return shade
	}
	return BLACK
}

/** Theme variables (see index.css @theme) derived from one colour. */
export function brandPalette(colour: string): Record<string, string> | null {
	const c = parseHex(colour)
	if (!c) return null
	const onWhite = contrast(WHITE, c)
	return {
		'--color-brand': toHex(c),
		'--color-brand-dark': toHex(mix(c, BLACK, 0.15)),
		'--color-brand-soft': toHex(mix(c, WHITE, 0.9)),
		'--color-brand-line': toHex(mix(c, WHITE, 0.8)),
		'--color-brand-wash': toHex(mix(c, WHITE, 0.94)),
		'--color-brand-ring': toHex(mix(c, WHITE, 0.55)),
		'--color-link': toHex(readableOnWhite(mix(c, BLACK, 0.15))),
		// white button text unless the colour is too light for it
		'--color-on-brand': onWhite >= 4.5 || onWhite >= contrast(INK, c) ? '#ffffff' : toHex(INK),
	}
}

export function applyBrand() {
	const root = document.documentElement.style
	const height = Number(boot.logo_height)
	if (height > 0) root.setProperty('--logo-h', `${Math.min(96, Math.max(24, height))}px`)
	const palette = boot.brand_color ? brandPalette(boot.brand_color) : null
	if (palette) for (const [name, value] of Object.entries(palette)) root.setProperty(name, value)
}
