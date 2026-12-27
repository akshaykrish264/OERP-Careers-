import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Briefcase, Search, SlidersHorizontal, X } from 'lucide-react'
import { useApi } from '@/lib/api'
import { boot, isGuest } from '@/lib/boot'
import type { OpeningsResponse } from '@/lib/types'
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui'
import { OpeningCard } from '@/components/jobs'

const FILTERS = [
	{ key: 'department', label: 'Department', facet: 'departments' },
	{ key: 'location', label: 'Location', facet: 'locations' },
	{ key: 'employment_type', label: 'Job type', facet: 'employment_types' },
	{ key: 'work_mode', label: 'Work mode', facet: 'work_modes' },
] as const

export default function Openings() {
	const [params, setParams] = useSearchParams()
	const q = params.get('q') || ''
	const [text, setText] = useState(q)
	const [lastQ, setLastQ] = useState(q)
	if (q !== lastQ) {
		// the search changed from outside (top bar search): show it in the box
		setLastQ(q)
		setText(q)
	}

	const query = {
		search: q || undefined,
		department: params.get('department') || undefined,
		location: params.get('location') || undefined,
		employment_type: params.get('employment_type') || undefined,
		work_mode: params.get('work_mode') || undefined,
	}
	const { data, error, isLoading, mutate } = useApi<OpeningsResponse>('get_openings', query)
	const active = FILTERS.filter((f) => params.get(f.key)).length + (q ? 1 : 0)

	const update = (key: string, value: string) => {
		const next = new URLSearchParams(params)
		if (value) next.set(key, value)
		else next.delete(key)
		setParams(next, { replace: true })
	}
	const submit = (event: FormEvent) => {
		event.preventDefault()
		update('q', text.trim())
	}

	const guest = isGuest()
	return (
		<>
			{guest ? (
				boot.banner_image ? (
					<div className="portal-banner relative mb-7 overflow-hidden rounded-[14px] px-6 py-12 sm:px-10 sm:py-16" style={{ backgroundImage: `url(${JSON.stringify(boot.banner_image)})` }}>
						<p className="eyebrow relative !text-white/80">{boot.company_name}</p>
						<h1 className="relative mt-2 max-w-2xl text-[30px] leading-tight font-bold tracking-[-0.02em] text-white sm:text-[34px]">{boot.tagline || 'Find your next role with us'}</h1>
						<p className="relative mt-2 max-w-xl text-[15px] text-white/85">
							{data ? `${data.total} open position${data.total === 1 ? '' : 's'}. ` : ''}Create a free profile once and apply to any job in a few clicks.
						</p>
					</div>
				) : (
					<div className="mb-7 overflow-hidden rounded-[14px] border border-brand-line bg-gradient-to-r from-brand-soft to-white px-6 py-9 sm:px-10">
						<p className="eyebrow !text-link">{boot.company_name}</p>
						<h1 className="mt-2 text-[30px] leading-tight font-bold tracking-[-0.02em] text-ink">{boot.tagline || 'Find your next role with us'}</h1>
						<p className="mt-2 max-w-xl text-[15px] text-muted">
							{data ? `${data.total} open position${data.total === 1 ? '' : 's'}. ` : ''}Create a free profile once and apply to any job in a few clicks.
						</p>
					</div>
				)
			) : (
				<PageHeader title="Job openings" subtitle={data ? `${data.total} open position${data.total === 1 ? '' : 's'}. Match shows how many of a job's required skills your profile and CV cover.` : undefined} />
			)}

			<Card className="mb-5 p-4">
				<form onSubmit={submit} className="flex flex-col gap-3 lg:flex-row lg:items-center" role="search">
					<div className="relative flex-1">
						<Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" />
						<input className="input pl-9" placeholder="Job title, skill or keyword" value={text} onChange={(e) => setText(e.target.value)} aria-label="Search jobs" />
					</div>
					<div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:flex">
						{FILTERS.map((filter) => (
							<select
								key={filter.key}
								className="input lg:w-[160px]"
								aria-label={filter.label}
								value={params.get(filter.key) || ''}
								onChange={(e) => update(filter.key, e.target.value)}
							>
								<option value="">{`All ${filter.label.toLowerCase()}s`}</option>
								{(data?.facets[filter.facet] || []).map((value) => (
									<option key={value} value={value}>
										{value}
									</option>
								))}
							</select>
						))}
					</div>
					<button className="btn btn-primary">
						<Search className="h-4 w-4" /> Search
					</button>
				</form>
				{active > 0 && (
					<div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line-soft pt-3 text-[13px]">
						<SlidersHorizontal className="h-4 w-4 text-muted" />
						{q && (
							<button className="chip hover:bg-head" onClick={() => update('q', '')}>
								"{q}" <X className="h-3.5 w-3.5" />
							</button>
						)}
						{FILTERS.filter((f) => params.get(f.key)).map((f) => (
							<button key={f.key} className="chip hover:bg-head" onClick={() => update(f.key, '')}>
								{params.get(f.key)} <X className="h-3.5 w-3.5" />
							</button>
						))}
						<button className="ml-1 font-semibold text-link hover:underline" onClick={() => setParams(new URLSearchParams(), { replace: true })}>
							Clear all
						</button>
					</div>
				)}
			</Card>

			{error ? (
				<ErrorState error={error} onRetry={() => mutate()} />
			) : isLoading && !data ? (
				<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
					{[0, 1, 2, 3, 4, 5].map((i) => (
						<Skeleton key={i} className="h-60 w-full" />
					))}
				</div>
			) : data && data.openings.length ? (
				<>
					<p className="mb-3 text-[13px] text-muted">
						Showing {data.openings.length} of {data.total} job{data.total === 1 ? '' : 's'}
					</p>
					<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
						{data.openings.map((job) => (
							<OpeningCard key={job.name} job={job} />
						))}
					</div>
				</>
			) : (
				<Card>
					<EmptyState
						icon={<Briefcase className="h-6 w-6" />}
						title={active ? 'No jobs match your search' : 'No open jobs right now'}
						text={active ? 'Try other words or clear the filters.' : 'New openings are posted here. Please check back soon.'}
						action={
							active ? (
								<button className="btn btn-default" onClick={() => setParams(new URLSearchParams(), { replace: true })}>
									Clear filters
								</button>
							) : null
						}
					/>
				</Card>
			)}
		</>
	)
}
