import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { BASE, boot } from '@/lib/boot'
import { call, errorMessage } from '@/lib/api'
import { Field, Notice, Spinner } from '@/components/ui'
import AuthShell from './AuthShell'
import { safeNext } from './Login'

export default function Register() {
	const [params] = useSearchParams()
	const next = safeNext(params.get('next'), '/profile')
	const [form, setForm] = useState({ full_name: '', email: '', phone: '', password: '', confirm: '' })
	const [agree, setAgree] = useState(false)
	const [busy, setBusy] = useState(false)
	const [error, setError] = useState('')
	const set = (key: keyof typeof form) => (event: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: event.target.value }))

	const problem = !form.full_name.trim()
		? 'Enter your full name.'
		: !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())
			? 'Enter a valid email address.'
			: form.password.length < 8
				? 'Use a password of at least 8 characters.'
				: form.password !== form.confirm
					? 'The two passwords do not match.'
					: !agree
						? 'Please confirm the consent statement.'
						: ''

	const submit = async (event: FormEvent) => {
		event.preventDefault()
		if (problem) return setError(problem)
		setError('')
		setBusy(true)
		try {
			await call('register', {
				full_name: form.full_name.trim(),
				email: form.email.trim(),
				phone: form.phone.trim() || null,
				password: form.password,
				consent: 1,
			})
			window.location.replace(BASE + next)
		} catch (err) {
			setError(errorMessage(err))
			setBusy(false)
		}
	}

	if (!boot.allow_registration) {
		return (
			<AuthShell title="Registration is closed" subtitle="New candidate accounts are not being created right now.">
				<Notice tone="amber">{boot.registration_note || 'Please contact the HR team, or sign in if you already have an account.'}</Notice>
				<Link to="/login" className="btn btn-primary mt-5 h-11 w-full">
					Sign in
				</Link>
			</AuthShell>
		)
	}

	return (
		<AuthShell
			title="Create your candidate account"
			subtitle="One profile for every job you apply to."
			footer={
				<>
					Already registered?{' '}
					<Link to={`/login${next !== '/profile' ? `?next=${encodeURIComponent(next)}` : ''}`} className="font-semibold text-link hover:underline">
						Sign in
					</Link>
				</>
			}
		>
			<form onSubmit={submit} className="flex flex-col gap-4" noValidate>
				{error && <Notice tone="red">{error}</Notice>}
				{boot.registration_note && <Notice>{boot.registration_note}</Notice>}
				<Field label="Full name" required>
					<input className="input h-11" autoComplete="name" value={form.full_name} onChange={set('full_name')} autoFocus maxLength={140} />
				</Field>
				<Field label="Email" required hint="You will sign in with this email. Use one you check often.">
					<input className="input h-11" type="email" autoComplete="email" value={form.email} onChange={set('email')} maxLength={140} />
				</Field>
				<Field label="Mobile number">
					<input className="input h-11" type="tel" autoComplete="tel" value={form.phone} onChange={set('phone')} placeholder="+91 98765 43210" maxLength={20} />
				</Field>
				<div className="grid gap-4 sm:grid-cols-2">
					<Field label="Password" required hint="At least 8 characters.">
						<input className="input h-11" type="password" autoComplete="new-password" value={form.password} onChange={set('password')} />
					</Field>
					<Field label="Confirm password" required>
						<input className="input h-11" type="password" autoComplete="new-password" value={form.confirm} onChange={set('confirm')} />
					</Field>
				</div>
				<label className="flex items-start gap-2.5 text-[13px] text-ink-2">
					<input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#2563eb]" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
					<span>
						I agree that {boot.company_name || 'the company'} may store my profile, CV and documents to process my job applications.
					</span>
				</label>
				<button className="btn btn-primary h-11" disabled={busy}>
					{busy && <Spinner />}
					Create account
				</button>
			</form>
		</AuthShell>
	)
}
