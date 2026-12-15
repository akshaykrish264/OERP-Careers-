import { useCallback } from 'react'
import { useFrappeGetCall, useSWRConfig } from 'frappe-react-sdk'
import { BASE } from './boot'

export const API = 'oerp_careers.api.'

type Params = Record<string, unknown> | undefined

/** GET a careers API method; `data` is the method's return value (Frappe's "message"). */
export function useApi<T>(method: string, params?: Params, enabled = true) {
	const key = enabled ? [API + method, JSON.stringify(params || {})] : null
	const response = useFrappeGetCall<{ message: T }>(API + method, params as Record<string, unknown>, key, {
		revalidateOnFocus: false,
		shouldRetryOnError: false,
	})
	return { ...response, data: response.data?.message }
}

/** Revalidate every cached careers API call (after a change: badges, dashboard, lists). */
export function useRefreshAll() {
	const { mutate } = useSWRConfig()
	return useCallback(
		() => mutate((key) => Array.isArray(key) && typeof key[0] === 'string' && key[0].startsWith(API)),
		[mutate],
	)
}

// DOMParser documents are inert: no scripts, no image loads, no event handlers.
const stripTags = (text: string) => (new DOMParser().parseFromString(text, 'text/html').body.textContent || '').trim()

/** Readable message from a Frappe error response (frappe.throw text when there is one). */
export function errorMessage(error: unknown): string {
	const err = error as {
		_server_messages?: string
		exception?: string
		message?: string
		httpStatus?: number
	} | null
	if (!err) return ''
	if (err._server_messages) {
		try {
			const messages = (JSON.parse(err._server_messages) as string[]).map((raw) => {
				try {
					const parsed = JSON.parse(raw)
					return typeof parsed === 'string' ? parsed : parsed.message
				} catch {
					return raw
				}
			})
			const text = stripTags(messages.filter(Boolean).join('\n'))
			if (text) return text
		} catch {
			/* fall through */
		}
	}
	if (err.exception) {
		const text = stripTags(err.exception.replace(/^[\w.]+(Error|Exception):\s*/, ''))
		if (text) return text
	}
	if (err.httpStatus === 401) return 'Please sign in again.'
	if (err.httpStatus === 403) return 'You do not have access to this.'
	if (err.httpStatus === 404) return 'This was not found.'
	if (err.httpStatus === 429) return 'Too many attempts. Please wait a while and try again.'
	return err.message && err.message !== 'There was an error.' ? err.message : 'Something went wrong. Please try again.'
}

export const isNotFound = (error: unknown) => {
	const err = error as { httpStatus?: number; exc_type?: string } | null
	return err?.httpStatus === 404 || err?.exc_type === 'DoesNotExistError'
}

async function send(method: string, body: BodyInit, json: boolean) {
	const headers: Record<string, string> = {
		Accept: 'application/json',
		'X-Frappe-CSRF-Token': window.csrf_token || '',
	}
	if (json) headers['Content-Type'] = 'application/json'
	const response = await fetch(`/api/method/${method}`, { method: 'POST', credentials: 'include', headers, body })
	const data = await response.json().catch(() => ({}))
	if (!response.ok) throw { httpStatus: response.status, ...data }
	return data
}

/** POST to a careers API method; resolves to the method's return value. */
export async function call<T>(method: string, args: Record<string, unknown> = {}): Promise<T> {
	const data = await send(API + method, JSON.stringify(args), true)
	return data.message as T
}

/** Multipart upload to oerp_careers.api.upload. */
export async function uploadFile<T>(file: File, fields: Record<string, string>): Promise<T> {
	const form = new FormData()
	Object.entries(fields).forEach(([key, value]) => form.append(key, value))
	form.append('file', file, file.name)
	const data = await send(API + 'upload', form, false)
	return data.message as T
}

export const login = (usr: string, pwd: string) => send('login', JSON.stringify({ usr, pwd }), true)

export async function logout() {
	try {
		await send('logout', '{}', true)
	} finally {
		window.location.replace(`${BASE}/login`)
	}
}

/** Frappe's own reset: same reply whether or not the account exists. */
export const requestPasswordReset = (user: string) =>
	send('frappe.core.doctype.user.user.reset_password', JSON.stringify({ user }), true)

export const updatePassword =(old_password: string, new_password: string) =>
	send(
		'frappe.core.doctype.user.user.update_password',
		JSON.stringify({ old_password, new_password, logout_all_sessions: 0 }),
		true,
	)
