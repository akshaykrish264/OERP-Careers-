import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, BadgeCheck, Briefcase, CalendarClock, ExternalLink, FileText, MessageSquareText, Search } from 'lucide-react'
import { useApi } from '@/lib/api'
import { boot } from '@/lib/boot'
import type { Dashboard as DashboardData } from '@/lib/types'
import { daysUntil, formatDate, formatLongDate, formatMoney, formatTime } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, IconTile, PageHeader, PageSkeleton, StagePill, StatTile, StatusPill } from '@/components/ui'
import { OpeningCard } from '@/components/jobs'
import { ProfileCompletionCard } from '@/components/profile'

const viewAll = (to: string, label = 'View all') => (
	<Link to={to} className="text-[13.5px] font-semibold text-link hover:underline">
		{label}
	</Link>
)

/** A card holding a table, scrolling sideways on narrow screens. */
function TableCard({ title, action, children }: { title: string; action: ReactNode; children: ReactNode }) {
	return (
		<Card className="flex min-w-0 flex-col">
			<CardHeader title={title} action={action} />
			{children}
		</Card>
	)
}

export default function Dashboard() {
	const { data, error, isLoading, mutate } = useApi<DashboardData>('get_dashboard')
	const navigate = useNavigate()

	if (isLoading && !data) return <PageSkeleton />
	if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />

	const { counts, profile } = data
	const first = (profile.full_name || boot.full_name || '').split(' ')[0]
	const missing = profile.checklist.filter((item) => !item.done).length
	const offer = data.offer
	const offerDays = offer ? daysUntil(offer.valid_till) : null

	return (
		<>
			<PageHeader
				title={`Welcome back${first ? `, ${first}` : ''}`}
				subtitle={missing ? `Your profile is ${profile.completion}% complete. Finish it to apply for jobs.` : 'Here is a quick view of your applications, interviews and offers.'}
				actions={
					<Link to="/openings" className="btn btn-primary">
						<Search className="h-4 w-4" /> Browse jobs
					</Link>
				}
			/>

			{offer?.can_respond && (
				<Link
					to={`/offers/${encodeURIComponent(offer.name)}`}
					className="card mb-5 flex flex-wrap items-center gap-4 border-brand-line px-5 py-4 transition-shadow hover:shadow-pop"
				>
					<IconTile tone="green" size="h-12 w-12">
						<BadgeCheck className="h-6 w-6" />
					</IconTile>
					{/* min width so the button wraps below on phones instead of squeezing the text */}
					<div className="min-w-[200px] flex-1">
						<div className="flex flex-wrap items-center gap-2">
							<p className="text-[15.5px] font-bold text-ink">You have a job offer for {offer.job_title}</p>
							<StatusPill status="Awaiting Response" />
						</div>
						<p className="mt-0.5 text-[13.5px] text-muted">
							Read the offer letter and respond
							{offer.valid_till ? ` by ${formatDate(offer.valid_till)}${offerDays != null && offerDays <= 3 ? ` (${offerDays <= 0 ? 'today' : `${offerDays} day${offerDays === 1 ? '' : 's'} left`})` : ''}` : ''}.
						</p>
					</div>
					<span className="btn btn-primary btn-sm">
						View offer <ArrowRight className="h-4 w-4" />
					</span>
				</Link>
			)}

			<div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
				<StatTile to="/applications" icon={<FileText className="h-[22px] w-[22px]" />} tone="blue" label="Applications" value={counts.applications} note={`${counts.active} in progress`} />
				<StatTile
					to="/interviews"
					icon={<CalendarClock className="h-[22px] w-[22px]" />}
					tone="orange"
					label="Upcoming interviews"
					value={counts.interviews}
					note={counts.awaiting_response ? `${counts.awaiting_response} need your response` : counts.interviews ? 'All confirmed' : 'None scheduled'}
				/>
				<StatTile
					to="/offers"
					icon={<BadgeCheck className="h-[22px] w-[22px]" />}
					tone="green"
					label="Offers to answer"
					value={counts.offers}
					note={offer?.needs_joining ? 'Joining details pending' : counts.offers ? 'Waiting for your answer' : 'No pending offers'}
				/>
				<StatTile to="/openings" icon={<Briefcase className="h-[22px] w-[22px]" />} tone="violet" label="Open jobs for you" value={counts.open_jobs} note="Not yet applied" />
			</div>

			<div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
				<TableCard title="Recent applications" action={viewAll('/applications')}>
					{data.applications.length ? (
						<div className="overflow-x-auto">
							<table className="cr-table">
								<thead>
									<tr>
										<th>Job</th>
										<th>Applied</th>
										<th>Stage</th>
										<th className="hidden md:table-cell">What happens next</th>
									</tr>
								</thead>
								<tbody>
									{data.applications.map((app) => (
										<tr key={app.name} className="is-link" onClick={() => navigate(`/applications/${encodeURIComponent(app.name)}`)}>
											<td>
												<Link to={`/applications/${encodeURIComponent(app.name)}`} className="font-semibold text-link hover:underline" onClick={(e) => e.stopPropagation()}>
													{app.job_title}
												</Link>
												<p className="text-[12.5px] text-muted">{[app.department, app.location].filter(Boolean).join(' · ')}</p>
											</td>
											<td className="num text-ink-2">{formatDate(app.applied_on)}</td>
											<td>
												<StagePill stage={app.stage} />
											</td>
											<td className="hidden max-w-[280px] text-[13px] text-muted md:table-cell">{app.next_step}</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					) : (
						<EmptyState
							icon={<FileText className="h-6 w-6" />}
							title="No applications yet"
							text="When you apply for a job it shows up here with its current stage."
							action={
								<Link to="/openings" className="btn btn-primary">
									Find a job
								</Link>
							}
						/>
					)}
				</TableCard>

				<div className="flex flex-col gap-5">
					<ProfileCompletionCard
						completion={profile.completion}
						checklist={profile.checklist}
						footer={
							<Link to="/profile" className={`btn w-full ${missing ? 'btn-primary' : 'btn-default'}`}>
								{missing ? 'Go to my profile' : 'View my profile'}
							</Link>
						}
					/>

					{/* an offer still to answer is already the card at the top; this card covers the joining step */}
					{offer && !offer.can_respond && (
						<Card>
							<CardHeader title="Your offer" action={<StatusPill status={offer.status} />} />
							<div className="flex flex-col gap-3 px-5 pb-5">
								<div>
									<p className="font-semibold">{offer.job_title}</p>
									<p className="text-[13px] text-muted">{offer.company}</p>
								</div>
								{offer.ctc ? (
									<p className="text-sm">
										<span className="text-muted">Annual CTC </span>
										<span className="num font-semibold">{formatMoney(offer.ctc, offer.currency)}</span>
									</p>
								) : null}
								{offer.joining_date && (
									<p className="text-sm">
										<span className="text-muted">Joining on </span>
										<span className="font-semibold">{formatDate(offer.joining_date)}</span>
									</p>
								)}
								<Link to={`/offers/${encodeURIComponent(offer.name)}`} className={`btn ${offer.needs_joining ? 'btn-success' : 'btn-primary'} mt-1`}>
									{offer.needs_joining ? 'Complete joining details' : 'View and respond'}
								</Link>
							</div>
						</Card>
					)}
				</div>
			</div>

			<div className="mt-5 grid gap-5 lg:grid-cols-2">
				<TableCard title="Upcoming interviews" action={viewAll('/interviews')}>
					{data.interviews.length ? (
						<div className="overflow-x-auto">
							<table className="cr-table">
								<thead>
									<tr>
										<th>Interview</th>
										<th>Date</th>
										<th>Status</th>
									</tr>
								</thead>
								<tbody>
									{data.interviews.map((interview) => (
										<tr key={interview.name} className="is-link" onClick={() => navigate('/interviews')}>
											<td>
												<p className="font-semibold text-ink">{interview.round}</p>
												<p className="text-[12.5px] text-muted">{[interview.job_title, interview.mode].filter(Boolean).join(' · ')}</p>
												{interview.meeting_link && interview.status === 'Scheduled' && (
													<a
														href={interview.meeting_link}
														target="_blank"
														rel="noopener noreferrer"
														className="mt-0.5 inline-flex items-center gap-1 text-[12.5px] font-semibold text-link hover:underline"
														onClick={(e) => e.stopPropagation()}
													>
														Join meeting <ExternalLink className="h-3.5 w-3.5" />
													</a>
												)}
											</td>
											<td className="num whitespace-nowrap text-ink-2">
												{formatDate(interview.date)}
												<p className="text-[12.5px] text-muted">{formatTime(interview.from_time)}</p>
											</td>
											<td>
												{interview.can_respond && interview.response === 'Awaiting Response' ? (
													<Link to="/interviews" className="btn btn-primary btn-sm" onClick={(e) => e.stopPropagation()}>
														Respond
													</Link>
												) : (
													<StatusPill status={interview.response} />
												)}
											</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					) : (
						<EmptyState icon={<CalendarClock className="h-6 w-6" />} title="No interviews scheduled" text="HR schedules interviews after shortlisting. You will get an email too." />
					)}
				</TableCard>

				<TableCard title="Latest results" action={viewAll('/feedback', 'Feedback')}>
					{data.results.length ? (
						<div className="overflow-x-auto">
							<table className="cr-table">
								<thead>
									<tr>
										<th>Interview</th>
										<th>Date</th>
										<th>Result</th>
									</tr>
								</thead>
								<tbody>
									{data.results.map((result) => (
										<tr key={result.name} className="is-link" onClick={() => navigate('/feedback')}>
											<td>
												<p className="font-semibold text-ink">{result.round}</p>
												<p className="text-[12.5px] text-muted">{result.job_title}</p>
											</td>
											<td className="num whitespace-nowrap text-ink-2">{formatLongDate(result.date)}</td>
											<td>
												<StatusPill status={result.status} />
											</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					) : (
						<EmptyState icon={<MessageSquareText className="h-6 w-6" />} title="No results yet" text="Interview results appear here once HR records them." />
					)}
				</TableCard>
			</div>

			{data.recommended.length > 0 && (
				<section className="mt-7">
					<div className="mb-3 flex items-end justify-between gap-3">
						<div>
							{data.recommended.some((job) => job.match) ? (
								<>
									<h2 className="text-[17px] font-bold">Jobs matching your profile</h2>
									<p className="text-[13px] text-muted">Match is the share of a job's required skills found in your profile and CV.</p>
								</>
							) : (
								<>
									<h2 className="text-[17px] font-bold">Latest openings</h2>
									<p className="text-[13px] text-muted">
										{profile.checklist.find((item) => item.key === 'skills')?.done
											? 'Newest first. None of these lists a skill from your profile.'
											: 'Add skills to your profile to see how well each job matches you.'}
									</p>
								</>
							)}
						</div>
						{viewAll('/openings', 'All openings')}
					</div>
					<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
						{data.recommended.map((job) => (
							<OpeningCard key={job.name} job={job} compact />
						))}
					</div>
				</section>
			)}
		</>
	)
}
