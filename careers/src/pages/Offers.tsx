import { Link } from 'react-router-dom'
import { BadgeCheck, ChevronRight } from 'lucide-react'
import { useApi } from '@/lib/api'
import type { Offer } from '@/lib/types'
import { daysUntil, formatDate, formatMoney } from '@/lib/format'
import { Card, EmptyState, ErrorState, PageHeader, PageSkeleton, StatusPill } from '@/components/ui'

export function offerNote(offer: Offer): { text: string; tone: string } | null {
	if (offer.expired) return { text: `Expired on ${formatDate(offer.valid_till)}. Contact HR if you still want this job.`, tone: 'text-bad' }
	if (offer.can_respond) {
		const days = daysUntil(offer.valid_till)
		return {
			text: offer.valid_till ? `Respond by ${formatDate(offer.valid_till)}${days != null && days <= 3 ? ` (${days <= 0 ? 'today' : `${days} day${days === 1 ? '' : 's'} left`})` : ''}` : 'Waiting for your response',
			tone: 'text-warn',
		}
	}
	if (offer.needs_joining) return { text: 'Accepted. Submit your joining details and documents.', tone: 'text-warn' }
	if (offer.status === 'Accepted') return { text: 'Joining details submitted. HR will contact you before your first day.', tone: 'text-ok' }
	if (offer.status === 'Rejected') return { text: `You declined this offer${offer.responded_on ? ` on ${formatDate(offer.responded_on)}` : ''}.`, tone: 'text-muted' }
	return null
}

export default function Offers() {
	const { data, error, isLoading, mutate } = useApi<Offer[]>('get_offers')

	if (isLoading && !data) return <PageSkeleton />
	if (error || !data) return <ErrorState error={error} onRetry={() => mutate()} />

	return (
		<>
			<PageHeader title="Offers" subtitle="Offer letters from HR. Open one to read it, download the PDF and respond." />
			{data.length ? (
				<div className="flex flex-col gap-3">
					{data.map((offer) => {
						const note = offerNote(offer)
						return (
							<Link key={offer.name} to={`/offers/${encodeURIComponent(offer.name)}`} className="card flex flex-wrap items-center gap-4 p-5 transition-shadow hover:shadow-pop">
								<span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-ok-soft text-ok">
									<BadgeCheck className="h-6 w-6" />
								</span>
								<div className="min-w-0 flex-1">
									<div className="flex flex-wrap items-center gap-2">
										<p className="text-[15.5px] font-semibold">{offer.job_title}</p>
										<StatusPill status={offer.expired ? 'Cancelled' : offer.status} label={offer.expired ? 'Expired' : undefined} />
									</div>
									<p className="text-[13px] text-muted">
										{[offer.company, offer.branch, offer.offer_date ? `Offered ${formatDate(offer.offer_date)}` : null].filter(Boolean).join(' · ')}
									</p>
									{note && <p className={`mt-1 text-[13px] font-medium ${note.tone}`}>{note.text}</p>}
								</div>
								<div className="text-right">
									{offer.ctc ? (
										<>
											<p className="num text-[17px] font-semibold">{formatMoney(offer.ctc, offer.currency)}</p>
											<p className="text-xs text-muted">Annual CTC</p>
										</>
									) : null}
								</div>
								<ChevronRight className="h-5 w-5 text-muted" />
							</Link>
						)
					})}
				</div>
			) : (
				<Card>
					<EmptyState
						icon={<BadgeCheck className="h-6 w-6" />}
						title="No offers yet"
						text="When you are selected, HR sends the offer letter here and by email."
						action={
							<Link to="/applications" className="btn btn-default">
								My applications
							</Link>
						}
					/>
				</Card>
			)}
		</>
	)
}
