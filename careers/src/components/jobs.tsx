import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Briefcase, Building2, CalendarDays, Clock3, ExternalLink, Laptop, MapPin, Phone, Users, Video } from 'lucide-react'
import type { Interview, OpeningCard as Opening, Salary } from '@/lib/types'
import { formatCompactMoney, formatLongDate, formatTime, relativeDay } from '@/lib/format'
import { Pill, StagePill, StatusPill } from './ui'

export function MatchBadge({ match }: { match: number | null | undefined }) {
	// 0% is shown as nothing: a grey "0% match" on every card reads as a rejection
	if (!match) return null
	const tone = match >= 70 ? 'green' : match >= 40 ? 'amber' : 'slate'
	return <Pill tone={tone}>{match}% match</Pill>
}

export function salaryText(salary: Salary | null) {
	if (!salary) return null
	const { lower, upper, currency, per } = salary
	const range =
		lower && upper && lower !== upper
			? `${formatCompactMoney(lower, currency)} - ${formatCompactMoney(upper, currency).replace(/^\S+\s/, '')}`
			: formatCompactMoney(upper || lower, currency)
	return `${range} / ${per === 'Year' ? 'year' : 'month'}`
}

export function JobMeta({ job }: { job: Pick<Opening, 'location' | 'employment_type' | 'work_mode' | 'min_experience' | 'department'> }) {
	const items: [ReactNode, string | null][] = [
		[<MapPin key="l" className="h-3.5 w-3.5" />, job.location],
		[<Briefcase key="e" className="h-3.5 w-3.5" />, job.employment_type],
		[<Laptop key="w" className="h-3.5 w-3.5" />, job.work_mode],
		[<Clock3 key="x" className="h-3.5 w-3.5" />, job.min_experience ? `${job.min_experience}+ yrs` : null],
	]
	return (
		<div className="flex flex-wrap gap-1.5">
			{items
				.filter(([, text]) => text)
				.map(([iconNode, text]) => (
					<span key={text} className="chip">
						<span className="text-muted">{iconNode}</span>
						{text}
					</span>
				))}
		</div>
	)
}

export function OpeningCard({ job, compact = false }: { job: Opening; compact?: boolean }) {
	const salary = salaryText(job.salary)
	return (
		<article className="card flex flex-col p-5 transition-shadow hover:shadow-pop">
			<div className="flex items-start gap-3">
				<span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-link">
					<Building2 className="h-5 w-5" />
				</span>
				<div className="min-w-0 flex-1">
					<Link to={`/openings/${encodeURIComponent(job.name)}`} className="block text-[15.5px] leading-snug font-semibold text-ink hover:text-link">
						{job.job_title}
					</Link>
					<p className="mt-0.5 truncate text-[13px] text-muted">{[job.department, job.designation].filter(Boolean).join(' · ')}</p>
				</div>
				<MatchBadge match={job.match} />
			</div>
			<div className="mt-3.5">
				<JobMeta job={job} />
			</div>
			{!compact && job.summary && <p className="mt-3 line-clamp-2 text-sm text-ink-2">{job.summary}</p>}
			{!compact && job.skills.length > 0 && (
				<div className="mt-3 flex flex-wrap gap-1.5">
					{job.skills.slice(0, 5).map((s) => (
						<span key={s.skill} className="rounded-md bg-head px-2 py-1 text-[11.5px] font-semibold tracking-wide text-ink-2 uppercase">
							{s.skill}
						</span>
					))}
					{job.skills.length > 5 && <span className="px-1 py-1 text-xs text-muted">+{job.skills.length - 5} more</span>}
				</div>
			)}
			<div className="mt-auto flex items-end justify-between gap-3 pt-4">
				<div className="min-w-0 text-[13px]">
					{salary && <p className="num font-semibold text-ink">{salary}</p>}
					<p className="text-muted">Posted {relativeDay(job.posted_on)}</p>
				</div>
				{job.application ? (
					<Link to={`/applications/${encodeURIComponent(job.application.name)}`} className="shrink-0">
						<StagePill stage={job.application.stage} />
					</Link>
				) : (
					<Link to={`/openings/${encodeURIComponent(job.name)}`} className="btn btn-primary btn-sm shrink-0">
						View & apply
					</Link>
				)}
			</div>
		</article>
	)
}

const MODE_ICON: Record<string, ReactNode> = {
	'Video Call': <Video className="h-4 w-4" />,
	'Phone Call': <Phone className="h-4 w-4" />,
	'In Person': <Users className="h-4 w-4" />,
}

/** Date block + interview details, shared by the dashboard, interviews and application pages. */
export function InterviewSummary({ interview, actions }: { interview: Interview; actions?: ReactNode }) {
	const date = interview.date ? new Date(`${interview.date}T00:00:00Z`) : null
	return (
		<div className="flex gap-4">
			<div className="flex h-[64px] w-[58px] shrink-0 flex-col items-center justify-center rounded-xl border border-line bg-head">
				{date ? (
					<>
						<span className="text-[11px] font-semibold tracking-wide text-bad uppercase">{date.toLocaleString('en', { month: 'short', timeZone: 'UTC' })}</span>
						<span className="num text-[22px] leading-6 font-bold text-ink">{date.getUTCDate()}</span>
					</>
				) : (
					<CalendarDays className="h-5 w-5 text-muted" />
				)}
			</div>
			<div className="min-w-0 flex-1">
				<div className="flex flex-wrap items-center gap-2">
					<p className="text-[15px] font-semibold text-ink">{interview.round}</p>
					<StatusPill status={interview.status} />
					{interview.status === 'Scheduled' && <StatusPill status={interview.response} />}
				</div>
				<p className="mt-0.5 text-[13px] text-muted">
					{interview.job_title}
					{interview.round_type ? ` · ${interview.round_type}` : ''}
				</p>
				<div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-ink-2">
					<span className="inline-flex items-center gap-1.5">
						<CalendarDays className="h-4 w-4 text-muted" />
						{formatLongDate(interview.date)}
					</span>
					<span className="num inline-flex items-center gap-1.5">
						<Clock3 className="h-4 w-4 text-muted" />
						{formatTime(interview.from_time)} - {formatTime(interview.to_time)}
					</span>
					{interview.mode && (
						<span className="inline-flex items-center gap-1.5">
							<span className="text-muted">{MODE_ICON[interview.mode]}</span>
							{interview.mode}
						</span>
					)}
					{interview.panel_size > 0 && (
						<span className="inline-flex items-center gap-1.5">
							<Users className="h-4 w-4 text-muted" />
							{interview.panel_size} interviewer{interview.panel_size > 1 ? 's' : ''}
						</span>
					)}
				</div>
				{interview.location && <p className="mt-1.5 text-[13px] whitespace-pre-line text-ink-2">{interview.location}</p>}
				{interview.meeting_link && interview.status === 'Scheduled' && (
					<a href={interview.meeting_link} target="_blank" rel="noopener noreferrer" className="mt-1.5 inline-flex items-center gap-1 text-[13px] font-medium text-link hover:underline">
						Join meeting <ExternalLink className="h-3.5 w-3.5" />
					</a>
				)}
				{interview.instructions && interview.status === 'Scheduled' && (
					<p className="mt-2 rounded-lg bg-head px-3 py-2 text-[13px] whitespace-pre-line text-ink-2">{interview.instructions}</p>
				)}
				{interview.response === 'Reschedule Requested' && interview.status === 'Scheduled' && (
					<p className="mt-2 text-[13px] text-violet">
						You asked for another time{interview.reschedule_reason ? `: "${interview.reschedule_reason}"` : ''}. HR will confirm a new slot.
					</p>
				)}
				{actions && <div className="mt-3 flex flex-wrap gap-2">{actions}</div>}
			</div>
		</div>
	)
}
