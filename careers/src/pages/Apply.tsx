import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { Send } from 'lucide-react'
import { call, errorMessage, useApi, useRefreshAll } from '@/lib/api'
import type { OpeningDetail } from '@/lib/types'
import { currencySymbol, years } from '@/lib/format'
import { Card, CardHeader, ErrorState, Field, KeyValues, Notice, PageHeader, PageSkeleton, Spinner } from '@/components/ui'
import { Checklist, FileLink } from '@/components/profile'
import { useToast } from '@/components/feedback'
import { boot } from '@/lib/boot'

const mask = (value?: string | null) => (value ? (value.length > 4 ? `${'•'.repeat(Math.min(value.length - 4, 8))}${value.slice(-4)}` : value) : null)

export default function Apply() {
	const { name = '' } = useParams()
	const navigate = useNavigate()
	const toast = useToast()
	const refreshAll = useRefreshAll()
	const { data: job, error, isLoading, mutate } = useApi<OpeningDetail>('get_opening', { name })
	// typed values over the profile's defaults
	const [edits, setEdits] = useState<{ expected_salary?: string; notice_period_days?: string; cover_letter?: string }>({})
	const [confirm, setConfirm] = useState(false)
	const [busy, setBusy] = useState(false)
	const [problem, setProblem] = useState('')
	const form = {
		expected_salary: job?.profile_defaults?.expected_salary ? String(job.profile_defaults.expected_salary) : '',
		notice_period_days: job?.profile_defaults?.notice_period_days != null ? String(job.profile_defaults.notice_period_days) : '',
		cover_letter: '',
		...edits,
	}
	const setForm = (key: keyof typeof form, value: string) => setEdits((e) => ({ ...e, [key]: value }))

	if (isLoading && !job) return <PageSkeleton />
	if (error || !job) return <ErrorState error={error} onRetry={() => mutate()} />
	if (job.application) return <Navigate to={`/applications/${encodeURIComponent(job.application.name)}`} replace />

	const defaults = job.profile_defaults
	const back = `/openings/${encodeURIComponent(job.name)}`

	const submit = async (event: FormEvent) => {
		event.preventDefault()
		if (!confirm) return setProblem('Please confirm that your details are correct.')
		setProblem('')
		setBusy(true)
		try {
			const result = await call<{ name: string }>('apply', {
				opening: job.name,
				cover_letter: form.cover_letter.trim() || null,
				expected_salary: form.expected_salary === '' ? null : Number(form.expected_salary),
				notice_period_days: form.notice_period_days === '' ? null : Number(form.notice_period_days),
			})
			toast('success', `Application sent for ${job.job_title}. You will get an email when HR updates it.`)
			refreshAll()
			navigate(`/applications/${encodeURIComponent(result.name)}`, { replace: true })
		} catch (err) {
			setProblem(errorMessage(err))
			setBusy(false)
		}
	}

	return (
		<>
			<PageHeader back={{ to: back, label: 'Back to the job' }} title={`Apply: ${job.job_title}`} subtitle={[job.company_name, job.location].filter(Boolean).join(' · ')} />

			{!job.is_open ? (
				<Notice tone="amber" title="Applications are closed">
					This opening is no longer accepting applications.
				</Notice>
			) : !job.can_apply ? (
				<Card className="max-w-xl p-5">
					<p className="mb-3 text-sm font-semibold">Complete these steps in your profile first:</p>
					<Checklist items={job.missing || []} onlyMissing />
				</Card>
			) : (
				<form onSubmit={submit} className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
					<Card>
						<CardHeader title="Application details" subtitle="Your profile is sent with the application. Add anything else HR should know." />
						<div className="flex flex-col gap-4 p-5">
							{problem && <Notice tone="red">{problem}</Notice>}
							<div className="grid gap-4 sm:grid-cols-2">
								<Field label={`Expected salary per year${defaults?.salary_currency ? ` (${currencySymbol(defaults.salary_currency)})` : ''}`} hint="Saved to your profile as well.">
									<input
										className="input num"
										type="number"
										min={0}
										step="any"
										value={form.expected_salary}
										onChange={(e) => setForm('expected_salary', e.target.value)}
									/>
								</Field>
								<Field label="Notice period (days)" hint="0 if you can join immediately.">
									<input
										className="input num"
										type="number"
										min={0}
										max={365}
										value={form.notice_period_days}
										onChange={(e) => setForm('notice_period_days', e.target.value)}
									/>
								</Field>
							</div>
							<Field label="Cover letter" hint={`${form.cover_letter.length} / 5000 characters. Optional.`}>
								<textarea
									className="input"
									rows={9}
									maxLength={5000}
									value={form.cover_letter}
									onChange={(e) => setForm('cover_letter', e.target.value)}
									placeholder="Why are you a good fit for this role?"
								/>
							</Field>
							<label className="flex items-start gap-2.5 text-[13.5px] text-ink-2">
								<input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#2563eb]" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
								<span>I confirm that the details in my profile and CV are true and complete.</span>
							</label>
							<div className="flex flex-wrap gap-2">
								<button className="btn btn-success h-11 px-6" disabled={busy}>
									{busy ? <Spinner /> : <Send className="h-4 w-4" />}
									Submit application
								</button>
								<Link to={back} className="btn btn-default h-11">
									Cancel
								</Link>
							</div>
						</div>
					</Card>

					<Card className="self-start">
						<CardHeader title="Sent from your profile" action={<Link to="/profile" className="text-sm font-semibold text-link hover:underline">Edit</Link>} />
						<div className="flex flex-col gap-4 p-5">
							<KeyValues
								wide={['Email']}
								items={[
									['Name', boot.full_name],
									['Phone', defaults?.phone],
									['Email', boot.email],
									['Experience', years(defaults?.total_experience)],
									['ID', defaults?.id_type ? `${defaults.id_type} ${mask(defaults.id_number) || ''}` : null],
								]}
							/>
							<div>
								<p className="text-[12.5px] font-medium text-muted">CV</p>
								<div className="mt-1">{defaults?.resume ? <FileLink file={defaults.resume} /> : <span className="text-sm text-bad">No CV uploaded</span>}</div>
							</div>
						</div>
					</Card>
				</form>
			)}
		</>
	)
}
