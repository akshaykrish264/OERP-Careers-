import { Link, useParams } from 'react-router-dom'
import { BadgeCheck, CalendarClock, Check, Pause, SearchX, X } from 'lucide-react'
import { isNotFound, useApi } from '@/lib/api'
import type { ApplicationDetail as Detail, TimelineStep } from '@/lib/types'
import { formatDate, formatMoney } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, KeyValues, Notice, PageHeader, PageSkeleton, StagePill, StatusPill } from '@/components/ui'
import { InterviewSummary } from '@/components/jobs'
import { FileLink } from '@/components/profile'

function Timeline({ steps }: { steps: TimelineStep[] }) {
	return (
		<ol className="grid grid-cols-2 gap-y-5 sm:grid-cols-3 lg:grid-cols-6">
			{steps.map((step, index) => {
				const done = step.state === 'done'
				const style =
					step.state === 'done'
						? 'border-brand bg-brand text-on-brand'
						: step.state === 'current'
							? 'border-brand bg-white text-link ring-4 ring-brand-soft'
							: step.state === 'failed'
								? 'border-bad bg-bad text-white'
								: step.state === 'hold'
									? 'border-[#94a3b8] bg-[#94a3b8] text-white'
									: 'border-line bg-white text-[#94a3b8]'
				const label = { done: 'Done', current: 'In progress', failed: 'Stopped here', hold: 'On hold', upcoming: 'Not yet' }[step.state]
				return (
					<li key={step.label} className="relative flex flex-col items-center text-center">
						{index > 0 && (
							<span className={`absolute top-4 right-1/2 hidden h-0.5 w-full -translate-y-1/2 lg:block ${done || step.state === 'current' ? 'bg-brand' : 'bg-line'}`} aria-hidden="true" />
						)}
						<span className={`relative z-10 flex h-8 w-8 items-center justify-center rounded-full border-2 text-xs font-bold ${style}`}>
							{step.state === 'done' ? <Check className="h-4 w-4" /> : step.state === 'failed' ? <X className="h-4 w-4" /> : step.state === 'hold' ? <Pause className="h-3.5 w-3.5" /> : index + 1}
						</span>
						<span className={`mt-2 text-[13px] font-semibold ${step.state === 'upcoming' ? 'text-muted' : 'text-ink'}`}>{step.label}</span>
						<span className="text-[11.5px] text-muted">{step.date ? formatDate(step.date) : label}</span>
					</li>
				)
			})}
		</ol>
	)
}

export default function ApplicationDetail() {
	const { name = '' } = useParams()
	const { data: app, error, isLoading, mutate } = useApi<Detail>('get_application', { name })

	if (isLoading && !app) return <PageSkeleton />
	if (isNotFound(error)) {
		return (
			<Card>
				<EmptyState icon={<SearchX className="h-6 w-6" />} title="Application not found" action={<Link to="/applications" className="btn btn-default">My applications</Link>} />
			</Card>
		)
	}
	if (error || !app) return <ErrorState error={error} onRetry={() => mutate()} />

	const tone = ['Not Selected', 'Offer Declined'].includes(app.stage) ? 'amber' : app.stage === 'Hired' || app.stage === 'Offer Accepted' ? 'green' : 'blue'

	return (
		<>
			<PageHeader
				back={{ to: '/applications', label: 'My applications' }}
				title={app.job_title}
				subtitle={`${[app.department, app.location].filter(Boolean).join(' · ')}${app.department || app.location ? ' · ' : ''}Applied ${formatDate(app.applied_on)}`}
				actions={<StagePill stage={app.stage} />}
			/>

			<Card className="mb-5 p-5 sm:p-6">
				<Timeline steps={app.timeline} />
				<div className="mt-6">
					<Notice tone={tone} title="What happens next">
						{app.next_step}
					</Notice>
				</div>
			</Card>

			<div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
				<div className="flex min-w-0 flex-col gap-5">
					{app.offer && (
						<Card>
							<CardHeader title="Job offer" action={<StatusPill status={app.offer.status} />} />
							<div className="flex flex-wrap items-center gap-4 p-5">
								<span className="flex h-11 w-11 items-center justify-center rounded-xl bg-ok-soft text-ok">
									<BadgeCheck className="h-5 w-5" />
								</span>
								<div className="min-w-0 flex-1 text-sm">
									<p className="font-semibold">{app.offer.job_title}</p>
									<p className="text-muted">
										{app.offer.ctc ? `${formatMoney(app.offer.ctc, app.offer.currency)} per year` : ''}
										{app.offer.ctc && app.offer.joining_date ? ' · ' : ''}
										{app.offer.joining_date ? `Joining ${formatDate(app.offer.joining_date)}` : ''}
									</p>
								</div>
								<Link to={`/offers/${encodeURIComponent(app.offer.name)}`} className={`btn ${app.offer.can_respond ? 'btn-primary' : 'btn-default'}`}>
									{app.offer.can_respond ? 'View and respond' : app.offer.needs_joining ? 'Complete joining' : 'View offer'}
								</Link>
							</div>
						</Card>
					)}

					<Card>
						<CardHeader
							title="Interviews"
							action={
								app.interviews.length ? (
									<Link to="/interviews" className="text-sm font-semibold text-link hover:underline">
										Manage
									</Link>
								) : null
							}
						/>
						{app.interviews.length ? (
							<ul className="divide-y divide-line-soft">
								{app.interviews.map((interview) => (
									<li key={interview.name} className="px-5 py-4">
										<InterviewSummary
											interview={interview}
											actions={
												interview.can_respond && interview.response === 'Awaiting Response' ? (
													<Link to="/interviews" className="btn btn-primary btn-sm">
														Confirm or reschedule
													</Link>
												) : null
											}
										/>
									</li>
								))}
							</ul>
						) : (
							<EmptyState icon={<CalendarClock className="h-6 w-6" />} title="No interviews yet" text="If you are shortlisted, HR schedules your interview and you get an email." />
						)}
					</Card>
				</div>

				<Card className="self-start">
					<CardHeader title="What you sent" />
					<div className="flex flex-col gap-4 p-5">
						<KeyValues
							items={[
								['Expected salary', app.expected_salary ? `${formatMoney(app.expected_salary, app.currency)} per year` : null],
								['Notice period', app.notice_period_days != null ? `${app.notice_period_days} days` : null],
							]}
						/>
						<div>
							<p className="text-[12.5px] font-medium text-muted">CV</p>
							<div className="mt-1">{app.resume ? <FileLink file={app.resume} /> : <span className="text-sm text-muted">Not attached</span>}</div>
						</div>
						{app.cover_letter && (
							<div>
								<p className="text-[12.5px] font-medium text-muted">Cover letter</p>
								<p className="mt-1 max-h-60 overflow-y-auto text-sm whitespace-pre-line text-ink-2">{app.cover_letter}</p>
							</div>
						)}
						{app.opening_open && app.opening && (
							<Link to={`/openings/${encodeURIComponent(app.opening)}`} className="btn btn-default">
								View the job description
							</Link>
						)}
					</div>
				</Card>
			</div>
		</>
	)
}
