import { useEffect } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Check, Copy, Lock, SearchX, X } from 'lucide-react'
import { isNotFound, useApi } from '@/lib/api'
import { boot, isGuest } from '@/lib/boot'
import type { OpeningDetail as Detail } from '@/lib/types'
import { daysUntil, formatDate } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, StagePill } from '@/components/ui'
import { JobMeta, MatchBadge, salaryText } from '@/components/jobs'
import { Checklist } from '@/components/profile'
import { useToast } from '@/components/feedback'

export default function OpeningDetail() {
	const { name = '' } = useParams()
	const location = useLocation()
	const toast = useToast()
	const { data: job, error, isLoading, mutate } = useApi<Detail>('get_opening', { name })
	const guest = isGuest()

	useEffect(() => {
		if (job) document.title = `${job.job_title} | ${boot.portal_title}`
		return () => {
			document.title = boot.app_title || boot.portal_title
		}
	}, [job])

	if (isLoading && !job) return <PageSkeleton />
	if (isNotFound(error)) {
		return (
			<Card>
				<EmptyState
					icon={<SearchX className="h-6 w-6" />}
					title="This job is not available"
					text="It may have been filled or closed."
					action={
						<Link to="/openings" className="btn btn-primary">
							See open jobs
						</Link>
					}
				/>
			</Card>
		)
	}
	if (error || !job) return <ErrorState error={error} onRetry={() => mutate()} />

	const salary = salaryText(job.salary)
	const closesIn = daysUntil(job.closes_on)
	const next = encodeURIComponent(location.pathname)
	const copy = async () => {
		const url = `${window.location.origin}/careers/openings/${encodeURIComponent(job.name)}`
		try {
			await navigator.clipboard.writeText(url)
			toast('success', 'Link copied.')
		} catch {
			toast('error', url)
		}
	}

	const facts: [string, string | null][] = [
		['Salary', salary],
		['Experience', job.experience_level ? `${job.experience_level}${job.min_experience ? ` (${job.min_experience}+ yrs)` : ''}` : job.min_experience ? `${job.min_experience}+ years` : null],
		['Openings', job.vacancies ? String(job.vacancies) : null],
		['Posted', formatDate(job.posted_on) || null],
		['Apply by', job.closes_on ? `${formatDate(job.closes_on)}${closesIn != null && closesIn <= 7 && closesIn >= 0 ? ` (${closesIn === 0 ? 'today' : `${closesIn} day${closesIn === 1 ? '' : 's'} left`})` : ''}` : null],
		['Applicants', job.applications_received != null ? String(job.applications_received) : null],
	]

	return (
		<>
			<PageHeader back={{ to: '/openings', label: 'All job openings' }} title={job.job_title} subtitle={[job.company_name, job.department, job.designation].filter(Boolean).join(' · ')} />

			<div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
				<div className="flex min-w-0 flex-col gap-5">
					<Card className="p-5">
						<div className="flex flex-wrap items-center justify-between gap-3">
							<JobMeta job={job} />
							<MatchBadge match={job.match} />
						</div>
						{job.skills.length > 0 && (
							<div className="mt-5">
								<p className="eyebrow mb-2">Skills for this role</p>
								<div className="flex flex-wrap gap-1.5">
									{job.skills.map((s) => {
										const have = job.matched_skills?.includes(s.skill)
										const lacking = job.missing_skills?.includes(s.skill)
										return (
											<span
												key={s.skill}
												className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[13px] font-medium ${
													have ? 'border-[#b7e4c7] bg-ok-soft text-ok' : 'border-line bg-white text-ink-2'
												}`}
												title={have ? 'In your profile or CV' : lacking ? 'Not found in your profile or CV' : undefined}
											>
												{have ? <Check className="h-3.5 w-3.5" /> : lacking ? <X className="h-3.5 w-3.5 text-muted" /> : null}
												{s.skill}
												{s.importance === 'Nice to Have' && <span className="text-[11px] font-normal text-muted">(nice to have)</span>}
											</span>
										)
									})}
								</div>
								{!guest && job.matched_skills && (
									<p className="mt-2 text-xs text-muted">Green skills were found in your profile or CV. Add missing skills to your profile if you have them.</p>
								)}
							</div>
						)}
					</Card>

					<Card>
						<CardHeader title="Job description" />
						<div className="p-5">
							{job.description ? <div className="prose-erp" dangerouslySetInnerHTML={{ __html: job.description }} /> : <p className="text-sm text-muted">No description was added.</p>}
						</div>
					</Card>
				</div>

				<div className="flex flex-col gap-5 lg:sticky lg:top-24 lg:self-start">
					<Card className="p-5">
						{job.application ? (
							<div className="flex flex-col gap-3">
								<p className="text-sm font-semibold">You applied for this job</p>
								<StagePill stage={job.application.stage} />
								<Link to={`/applications/${encodeURIComponent(job.application.name)}`} className="btn btn-primary">
									Track my application
								</Link>
							</div>
						) : !job.is_open ? (
							<Notice tone="amber" title="Applications are closed">
								This opening is no longer accepting applications.
							</Notice>
						) : guest ? (
							<div className="flex flex-col gap-3">
								<p className="text-sm font-semibold">Interested in this job?</p>
								<p className="text-[13px] text-muted">Sign in or create a free candidate account to apply. Your profile is saved for future jobs too.</p>
								{!!boot.allow_registration && (
									<Link to={`/register?next=${next}`} className="btn btn-primary">
										Register and apply
									</Link>
								)}
								<Link to={`/login?next=${next}`} className="btn btn-default">
									I have an account
								</Link>
							</div>
						) : job.can_apply ? (
							<div className="flex flex-col gap-3">
								<p className="text-sm font-semibold">Your profile is ready</p>
								<p className="text-[13px] text-muted">Your profile details and CV will be sent with your application.</p>
								<Link to={`/openings/${encodeURIComponent(job.name)}/apply`} className="btn btn-success h-11">
									Apply now
								</Link>
							</div>
						) : (
							<div className="flex flex-col gap-3">
								<p className="flex items-center gap-2 text-sm font-semibold">
									<Lock className="h-4 w-4 text-warn" /> Complete your profile to apply
								</p>
								<p className="text-[13px] text-muted">These details are needed before you can apply:</p>
								<Checklist items={job.missing || []} onlyMissing />
								<Link to="/profile" className="btn btn-primary">
									Complete my profile
								</Link>
							</div>
						)}
					</Card>

					<Card>
						<CardHeader title="Job overview" />
						<dl className="flex flex-col divide-y divide-line-soft">
							{facts
								.filter(([, value]) => value)
								.map(([key, value]) => (
									<div key={key} className="flex items-center justify-between gap-3 px-5 py-2.5 text-sm">
										<dt className="text-muted">{key}</dt>
										<dd className="num text-right font-medium">{value}</dd>
									</div>
								))}
						</dl>
					</Card>

					<button className="btn btn-default" onClick={copy}>
						<Copy className="h-4 w-4" /> Copy link to this job
					</button>
				</div>
			</div>
		</>
	)
}
