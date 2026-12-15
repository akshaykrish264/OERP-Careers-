import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CalendarClock, CalendarX2, Check, History } from 'lucide-react'
import { call, errorMessage, useApi, useRefreshAll } from '@/lib/api'
import type { Interview } from '@/lib/types'
import { formatDate, formatTime, todayIso } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, Field, Notice, PageHeader, PageSkeleton, Spinner } from '@/components/ui'
import { InterviewSummary } from '@/components/jobs'
import { Dialog, useToast } from '@/components/feedback'

export default function Interviews() {
	const { data, error, isLoading, mutate } = useApi<{ upcoming: Interview[]; past: Interview[] }>('get_interviews')
	const toast = useToast()
	const refreshAll = useRefreshAll()
	const [busy, setBusy] = useState('')
	const [target, setTarget] = useState<Interview | null>(null)
	const [form, setForm] = useState({ reason: '', preferred_date: '', preferred_time: '' })
	const [problem, setProblem] = useState('')

	if (isLoading && !data) return <PageSkeleton />
	if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />

	const accept = async (interview: Interview) => {
		setBusy(interview.name)
		try {
			await call('respond_interview', { name: interview.name, action: 'accept' })
			toast('success', `You confirmed ${interview.round} on ${formatDate(interview.date)}.`)
			refreshAll()
		} catch (err) {
			toast('error', errorMessage(err))
		}
		setBusy('')
	}

	const openReschedule = (interview: Interview) => {
		setForm({ reason: interview.reschedule_reason || '', preferred_date: interview.preferred_date || '', preferred_time: interview.preferred_time || '' })
		setProblem('')
		setTarget(interview)
	}

	const sendReschedule = async () => {
		if (!target) return
		if (form.reason.trim().length < 5) return setProblem('Tell HR why you need another time (at least a few words).')
		setBusy(target.name)
		try {
			await call('respond_interview', {
				name: target.name,
				action: 'reschedule',
				reason: form.reason.trim(),
				preferred_date: form.preferred_date || null,
				preferred_time: form.preferred_time || null,
			})
			toast('success', 'Your request was sent to HR. They will confirm a new time.')
			setTarget(null)
			refreshAll()
		} catch (err) {
			setProblem(errorMessage(err))
		}
		setBusy('')
	}

	return (
		<>
			<PageHeader title="Interviews" subtitle="Confirm each interview slot, or ask HR for another time if you cannot make it." />

			<Card className="mb-5">
				<CardHeader title="Upcoming" subtitle={data.upcoming.length ? `${data.upcoming.length} scheduled` : undefined} />
				{data.upcoming.length ? (
					<ul className="divide-y divide-line-soft">
						{data.upcoming.map((interview) => (
							<li key={interview.name} className="px-5 py-5">
								<InterviewSummary
									interview={interview}
									actions={
										interview.can_respond ? (
											<>
												{interview.response !== 'Accepted' && (
													<button className="btn btn-success btn-sm" disabled={busy === interview.name} onClick={() => accept(interview)}>
														{busy === interview.name ? <Spinner /> : <Check className="h-4 w-4" />}
														{interview.response === 'Reschedule Requested' ? 'Keep this slot' : 'Accept slot'}
													</button>
												)}
												<button className="btn btn-default btn-sm" disabled={busy === interview.name} onClick={() => openReschedule(interview)}>
													<CalendarX2 className="h-4 w-4" />
													{interview.response === 'Reschedule Requested' ? 'Change my request' : 'Ask for another time'}
												</button>
												<Link to={`/applications/${encodeURIComponent(interview.application)}`} className="btn btn-ghost btn-sm">
													View application
												</Link>
											</>
										) : null
									}
								/>
							</li>
						))}
					</ul>
				) : (
					<EmptyState
						icon={<CalendarClock className="h-6 w-6" />}
						title="No upcoming interviews"
						text="When HR schedules an interview it appears here, and you get an email."
					/>
				)}
			</Card>

			<Card>
				<CardHeader title="Past and closed" />
				{data.past.length ? (
					<ul className="divide-y divide-line-soft">
						{data.past.map((interview) => (
							<li key={interview.name} className="px-5 py-4">
								<InterviewSummary interview={{ ...interview, meeting_link: null, instructions: null }} />
							</li>
						))}
					</ul>
				) : (
					<EmptyState icon={<History className="h-6 w-6" />} title="Nothing here yet" text="Finished and cancelled interviews are listed here." />
				)}
			</Card>

			<Dialog
				open={!!target}
				title="Ask for another time"
				onClose={() => setTarget(null)}
				footer={
					<>
						<button className="btn btn-default" onClick={() => setTarget(null)}>
							Cancel
						</button>
						<button className="btn btn-primary" disabled={!!busy} onClick={sendReschedule}>
							{busy && <Spinner />}
							Send request to HR
						</button>
					</>
				}
			>
				{target && (
					<div className="flex flex-col gap-4">
						<p className="text-sm text-ink-2">
							<b>{target.round}</b> for {target.job_title} is set for {formatDate(target.date)}, {formatTime(target.from_time)}. HR will look at your request and send a new slot. Until then, the current slot stays.
						</p>
						{problem && <Notice tone="red">{problem}</Notice>}
						<Field label="Why do you need another time?" required>
							<textarea className="input" rows={3} maxLength={1000} value={form.reason} onChange={(e) => setForm((f) => ({ ...f, reason: e.target.value }))} autoFocus />
						</Field>
						<div className="grid gap-4 sm:grid-cols-2">
							<Field label="Preferred date">
								<input className="input" type="date" min={todayIso()} value={form.preferred_date} onChange={(e) => setForm((f) => ({ ...f, preferred_date: e.target.value }))} />
							</Field>
							<Field label="Preferred time">
								<input className="input" type="time" value={form.preferred_time} onChange={(e) => setForm((f) => ({ ...f, preferred_time: e.target.value }))} />
							</Field>
						</div>
					</div>
				)}
			</Dialog>
		</>
	)
}
