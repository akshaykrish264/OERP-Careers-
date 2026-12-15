import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ChevronRight, FileText } from 'lucide-react'
import { useApi } from '@/lib/api'
import type { ApplicationRow } from '@/lib/types'
import { formatDate } from '@/lib/format'
import { Card, EmptyState, ErrorState, PageHeader, PageSkeleton, StagePill } from '@/components/ui'

const CLOSED = ['Hired', 'Offer Declined', 'Not Selected']
type View = 'all' | 'active' | 'closed'

export default function Applications() {
	const { data, error, isLoading, mutate } = useApi<{ applications: ApplicationRow[]; stages: Record<string, number> }>('get_applications')
	const [view, setView] = useState<View>('all')
	const navigate = useNavigate()

	if (isLoading && !data) return <PageSkeleton />
	if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />

	const all = data.applications
	const activeCount = all.filter((a) => !CLOSED.includes(a.stage)).length
	const rows = all.filter((a) => (view === 'all' ? true : view === 'active' ? !CLOSED.includes(a.stage) : CLOSED.includes(a.stage)))
	const views: [View, string, number][] = [
		['all', 'All', all.length],
		['active', 'In progress', activeCount],
		['closed', 'Closed', all.length - activeCount],
	]

	return (
		<>
			<PageHeader
				title="My applications"
				subtitle="Every job you applied for and where it stands."
				actions={
					<Link to="/openings" className="btn btn-primary">
						Find more jobs
					</Link>
				}
			/>
			{all.length === 0 ? (
				<Card>
					<EmptyState
						icon={<FileText className="h-6 w-6" />}
						title="You have not applied yet"
						text="Browse the open jobs and apply with your profile."
						action={
							<Link to="/openings" className="btn btn-primary">
								Browse jobs
							</Link>
						}
					/>
				</Card>
			) : (
				<Card>
					<div className="flex gap-1 border-b border-line-soft px-3 pt-3" role="tablist">
						{views.map(([key, label, count]) => (
							<button
								key={key}
								role="tab"
								aria-selected={view === key}
								onClick={() => setView(key)}
								className={`-mb-px flex items-center gap-2 border-b-2 px-3 pb-2.5 text-sm font-medium ${view === key ? 'border-brand text-link' : 'border-transparent text-muted hover:text-ink'}`}
							>
								{label}
								<span className={`num rounded-full px-1.5 text-xs ${view === key ? 'bg-brand-soft text-link' : 'bg-head text-muted'}`}>{count}</span>
							</button>
						))}
					</div>
					{rows.length ? (
						<>
							<div className="hidden overflow-x-auto md:block">
								<table className="cr-table">
									<thead>
										<tr>
											<th>Job</th>
											<th>Location</th>
											<th>Applied on</th>
											<th>Stage</th>
											<th>What happens next</th>
											<th aria-label="Open" />
										</tr>
									</thead>
									<tbody>
										{rows.map((app) => (
											<tr key={app.name} className="is-link" onClick={() => navigate(`/applications/${encodeURIComponent(app.name)}`)}>
												<td>
													<Link to={`/applications/${encodeURIComponent(app.name)}`} className="font-semibold text-ink hover:text-link" onClick={(e) => e.stopPropagation()}>
														{app.job_title}
													</Link>
													<p className="text-[12.5px] text-muted">{[app.department, app.employment_type].filter(Boolean).join(' · ')}</p>
												</td>
												<td className="text-ink-2">{[app.location, app.work_mode].filter(Boolean).join(' · ') || '-'}</td>
												<td className="num text-ink-2">{formatDate(app.applied_on)}</td>
												<td>
													<StagePill stage={app.stage} />
												</td>
												<td className="max-w-[300px] text-[13px] text-muted">{app.next_step}</td>
												<td className="w-8 text-muted">
													<ChevronRight className="h-4 w-4" />
												</td>
											</tr>
										))}
									</tbody>
								</table>
							</div>
							<ul className="divide-y divide-line-soft md:hidden">
								{rows.map((app) => (
									<li key={app.name}>
										<Link to={`/applications/${encodeURIComponent(app.name)}`} className="flex items-start gap-3 px-4 py-3.5 hover:bg-hover">
											<div className="min-w-0 flex-1">
												<p className="font-semibold">{app.job_title}</p>
												<p className="text-[12.5px] text-muted">
													{[app.location, `Applied ${formatDate(app.applied_on)}`].filter(Boolean).join(' · ')}
												</p>
												<div className="mt-2">
													<StagePill stage={app.stage} />
												</div>
												<p className="mt-1.5 text-[13px] text-muted">{app.next_step}</p>
											</div>
											<ChevronRight className="mt-1 h-4 w-4 text-muted" />
										</Link>
									</li>
								))}
							</ul>
						</>
					) : (
						<EmptyState icon={<FileText className="h-6 w-6" />} title={view === 'active' ? 'Nothing in progress' : 'Nothing closed yet'} />
					)}
				</Card>
			)}
		</>
	)
}
