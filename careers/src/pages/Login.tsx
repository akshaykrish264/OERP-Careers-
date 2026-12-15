import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import { BASE, boot } from '@/lib/boot'
import { errorMessage, login, requestPasswordReset } from '@/lib/api'
import { Field, Notice, Spinner } from '@/components/ui'
import AuthShell from './AuthShell'

/** Only same-portal paths, never "//host" or a full URL. */
export function safeNext(value: string | null, fallback = '/') {
	if (!value || !value.startsWith('/') || value.startsWith('//') || value.includes('\\')) return fallback
	return value
}

export default function Login() {
	const [params] = useSearchParams()
	const next = safeNext(params.get('next'))
	const [email, setEmail] = useState('')
	const [password, setPassword] = useState('')
	const [show, setShow] = useState(false)
	const [busy, setBusy] = useState(false)
	const [error, setError] = useState('')
	const [mode, setMode] = useState<'login' | 'forgot' | 'sent'>('login')

	const submit = async (event: FormEvent) => {
		event.preventDefault()
		setError('')
		setBusy(true)
		try {
			if (mode === 'forgot') {
				await requestPasswordReset(email.trim())
				setMode('sent')
			} else {
				await login(email.trim(), password)
				// boot data is rendered by the server: reload into the portal
				window.location.replace(BASE + next)
				return
			}
		} catch (err) {
			const status = (err as { httpStatus?: number }).httpStatus
			setError(status === 401 ? 'Incorrect email or password.' : errorMessage(err))
		}
		setBusy(false)
	}

	return (
		<AuthShell
			title={mode === 'login' ? 'Sign in' : 'Reset your password'}
			subtitle={mode === 'login' ? `Welcome back. Sign in to ${boot.portal_title}.` : 'We will email you a link to set a new password.'}
			footer={
				mode === 'login' && boot.allow_registration ? (
					<>
						New here?{' '}
						<Link to={`/register${next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`} className="font-semibold text-link hover:underline">
							Create an account
						</Link>
					</>
				) : null
			}
		>
			{mode === 'sent' ? (
				<div className="flex flex-col gap-4">
					<Notice tone="green" title="Check your inbox">
						If this email is registered with us, we have sent password reset instructions to it.
					</Notice>
					<button className="btn btn-default" onClick={() => setMode('login')}>
						Back to sign in
					</button>
				</div>
			) : (
				<form onSubmit={submit} className="flex flex-col gap-4" noValidate>
					{error && <Notice tone="red">{error}</Notice>}
					<Field label="Email">
						<input className="input h-11" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
					</Field>
					{mode === 'login' && (
						<Field label="Password">
							<div className="relative">
								<input
									className="input h-11 pr-11"
									type={show ? 'text' : 'password'}
									autoComplete="current-password"
									required
									value={password}
									onChange={(e) => setPassword(e.target.value)}
								/>
								<button type="button" className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-1.5 text-muted hover:text-ink" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow((v) => !v)}>
									{show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
								</button>
							</div>
						</Field>
					)}
					<button className="btn btn-primary h-11" disabled={busy || !email.trim() || (mode === 'login' && !password)}>
						{busy && <Spinner />}
						{mode === 'login' ? 'Sign in' : 'Send reset link'}
					</button>
					<button
						type="button"
						className="self-center text-sm font-medium text-link hover:underline"
						onClick={() => {
							setError('')
							setMode(mode === 'login' ? 'forgot' : 'login')
						}}
					>
						{mode === 'login' ? 'Forgot your password?' : 'Back to sign in'}
					</button>
				</form>
			)}
		</AuthShell>
	)
}
