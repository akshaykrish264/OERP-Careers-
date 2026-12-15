import { useState, type FormEvent } from 'react'
import { KeyRound, Mail } from 'lucide-react'
import { boot } from '@/lib/boot'
import { errorMessage, logout, updatePassword } from '@/lib/api'
import { Card, CardHeader, Field, KeyValues, Notice, PageHeader, Spinner } from '@/components/ui'
import { useToast } from '@/components/feedback'

export default function Account() {
	const toast = useToast()
	const [form, setForm] = useState({ old: '', next: '', confirm: '' })
	const [busy, setBusy] = useState(false)
	const [error, setError] = useState('')

	const submit = async (event: FormEvent) => {
		event.preventDefault()
		if (form.next.length < 8) return setError('Use a new password of at least 8 characters.')
		if (form.next !== form.confirm) return setError('The two new passwords do not match.')
		setError('')
		setBusy(true)
		try {
			await updatePassword(form.old, form.next)
			setForm({ old: '', next: '', confirm: '' })
			toast('success', 'Your password was changed.')
		} catch (err) {
			setError(errorMessage(err))
		}
		setBusy(false)
	}

	return (
		<>
			<PageHeader title="Account & Password" subtitle="Your sign-in details for the careers portal." />
			<div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
				<Card>
					<CardHeader title="Account" />
					<div className="flex flex-col gap-5 p-5">
						<KeyValues
							items={[
								['Name', boot.full_name],
								['Sign-in email', boot.email],
							]}
						/>
						<Notice>
							<span className="inline-flex items-center gap-1.5">
								<Mail className="h-4 w-4" /> To change your sign-in email, contact the HR team.
							</span>
						</Notice>
						<button className="btn btn-danger self-start" onClick={() => logout()}>
							Log out
						</button>
					</div>
				</Card>
				<Card>
					<CardHeader title="Change password" subtitle="Use at least 8 characters. A mix of words, numbers and symbols is strongest." />
					<form onSubmit={submit} className="flex flex-col gap-4 p-5" noValidate>
						{error && <Notice tone="red">{error}</Notice>}
						<Field label="Current password" required>
							<input className="input" type="password" autoComplete="current-password" value={form.old} onChange={(e) => setForm((f) => ({ ...f, old: e.target.value }))} />
						</Field>
						<div className="grid gap-4 sm:grid-cols-2">
							<Field label="New password" required>
								<input className="input" type="password" autoComplete="new-password" value={form.next} onChange={(e) => setForm((f) => ({ ...f, next: e.target.value }))} />
							</Field>
							<Field label="Confirm new password" required>
								<input className="input" type="password" autoComplete="new-password" value={form.confirm} onChange={(e) => setForm((f) => ({ ...f, confirm: e.target.value }))} />
							</Field>
						</div>
						<button className="btn btn-primary self-start" disabled={busy || !form.old || !form.next}>
							{busy ? <Spinner /> : <KeyRound className="h-4 w-4" />}
							Change password
						</button>
					</form>
				</Card>
			</div>
		</>
	)
}
