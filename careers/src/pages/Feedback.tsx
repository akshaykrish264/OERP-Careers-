import { Link } from 'react-router-dom'
import { Lock, MessageSquareText, Star } from 'lucide-react'
import { useApi } from '@/lib/api'
import type { ApplicationRow, FeedbackItem } from '@/lib/types'
import { formatLongDate } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, Meter, PageHeader, PageSkeleton, StagePill, StatusPill } from '@/components/ui'

function Rating({ value }: { value: number }) {
	return (
		<span className="inline-flex items-center gap-1.5">
			<span className="flex" aria-hidden="true">
				{[1, 2, 3, 4, 5].map((n) => (
					<Star key={n} className={`h-4 w-4 ${value >= n - 0.25 ? 'fill-[#f59e0b] text-[#f59e0b]' : 'text-[#cbd5e1]'}`} />
				))}
			</span>
			<span className="num text-sm font-semibold">{value.toFixed(1)}</span>
			<span className="text-xs text-muted">out of 5</span>
		</span>
	)
}

function ResultCard({ item }: { item: FeedbackItem }) {
	const shared = !!item.shared
	return (
		<Card>
			<div className="flex flex-wrap items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
				<div className="min-w-0">
					<p className="text-[15px] font-semibold">{item.round}</p>
					<p className="text-[13px] text-muted">
						{item.job_title} · {formatLongDate(item.date)}
					</p>
				</div>
				<StatusPill status={item.status} label={item.status === 'Under Review' ? 'Result pending' : undefined} />
			</div>
			<div className="p-5">
				{!shared ? (
					<p className="flex items-center gap-2 text-sm text-muted">
						<Lock className="h-4 w-4" />
						{item.status === 'Under Review' ? 'The panel is still reviewing this round.' : 'Detailed feedback for this round has not been shared.'}
					</p>
				) : (
					<div className="flex flex-col gap-5">
						{item.rating != null && (
							<div>
								<p className="eyebrow mb-1">Overall rating</p>
								<Rating value={item.rating} />
							</div>
						)}
						{item.feedback && (
							<div>
								<p className="eyebrow mb-1">Feedback from HR</p>
								<p className="text-sm whitespace-pre-line text-ink-2">{item.feedback}</p>
							</div>
						)}
						{!!item.skills?.length && (
							<div>
								<p className="eyebrow mb-2">Skill ratings</p>
								<ul className="flex flex-col gap-2.5">
									{item.skills.map((skill) => (
										<li key={skill.skill} className="grid grid-cols-[minmax(0,160px)_1fr_auto] items-center gap-3 text-sm">
											<span className="truncate text-ink-2">{skill.skill}</span>
											<Meter value={(skill.rating / 5) * 100} label={`${skill.skill}: ${skill.rating} out of 5`} />
											<span className="num w-12 text-right font-semibold">{skill.rating.toFixed(1)} / 5</span>
										</li>
									))}
								</ul>
							</div>
						)}
						{!!item.comments?.length && (
							<div>
								<p className="eyebrow mb-2">Interviewer comments</p>
								<ul className="flex flex-col gap-2">
									{item.comments.map((comment) => (
										<li key={comment.label} className="rounded-lg border border-line-soft bg-head px-3.5 py-2.5">
											<div className="flex flex-wrap items-center gap-2">
												<span className="text-[13px] font-semibold">{comment.label}</span>
												{comment.result && <StatusPill status={comment.result} label={comment.result === 'Rejected' ? 'Not cleared' : comment.result} />}
												{comment.rating != null && <span className="num text-xs text-muted">{comment.rating.toFixed(1)} / 5</span>}
											</div>
											{comment.feedback && <p className="mt-1 text-sm whitespace-pre-line text-ink-2">{comment.feedback}</p>}
										</li>
									))}
								</ul>
							</div>
						)}
						{item.rating == null && !item.feedback && !item.skills?.length && !item.comments?.length && <p className="text-sm text-muted">No written feedback was recorded.</p>}
					</div>
				)}
			</div>
		</Card>
	)
}

export default function Feedback() {
	const { data, error, isLoading, mutate } = useApi<{ items: FeedbackItem[]; decisions: ApplicationRow[] }>('get_feedback')

	if (isLoading && !data) return <PageSkeleton />
	if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />

	return (
		<>
			<PageHeader title="Feedback" subtitle="Interview results and decisions on your applications. Ratings and comments appear when HR shares them." />
			<div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
				<div className="flex min-w-0 flex-col gap-5">
					{data.items.length ? (
						data.items.map((item) => <ResultCard key={item.name} item={item} />)
					) : (
						<Card>
							<EmptyState icon={<MessageSquareText className="h-6 w-6" />} title="No interview results yet" text="Results show here after your interviews are reviewed." />
						</Card>
					)}
				</div>
				<Card className="self-start">
					<CardHeader title="Decisions" subtitle="Applications with a final or current decision." />
					{data.decisions.length ? (
						<ul className="divide-y divide-line-soft">
							{data.decisions.map((app) => (
								<li key={app.name}>
									<Link to={`/applications/${encodeURIComponent(app.name)}`} className="block px-5 py-3.5 hover:bg-hover">
										<div className="flex items-center justify-between gap-3">
											<p className="truncate text-sm font-semibold">{app.job_title}</p>
											<StagePill stage={app.stage} />
										</div>
										<p className="mt-1 text-[13px] text-muted">{app.next_step}</p>
									</Link>
								</li>
							))}
						</ul>
					) : (
						<p className="px-5 py-6 text-sm text-muted">No decisions yet.</p>
					)}
				</Card>
			</div>
		</>
	)
}
