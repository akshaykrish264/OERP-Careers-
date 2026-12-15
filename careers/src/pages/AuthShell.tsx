import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { BadgeCheck, Briefcase, CalendarClock, FileText } from 'lucide-react'
import { boot, logoUrl } from '@/lib/boot'
import { IconTile } from '@/components/ui'

const POINTS = [
	{ icon: <Briefcase className="h-[18px] w-[18px]" />, tone: 'blue', text: 'Browse open jobs and apply with one profile' },
	{ icon: <FileText className="h-[18px] w-[18px]" />, tone: 'orange', text: 'Track every application, stage by stage' },
	{ icon: <CalendarClock className="h-[18px] w-[18px]" />, tone: 'violet', text: 'Confirm interview slots or ask for another time' },
	{ icon: <BadgeCheck className="h-[18px] w-[18px]" />, tone: 'green', text: 'Read, download and accept your offer letter' },
] as const

/** Split screen for sign in / register: light panel on the left, form on the right. */
export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
	return (
		<div className="grid min-h-screen lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
			<aside className="relative hidden overflow-hidden border-r border-line bg-[#f2f6fe] p-12 lg:flex lg:flex-col">
				<div className="absolute -top-24 -right-24 h-72 w-72 rounded-full bg-brand/10 blur-3xl" aria-hidden="true" />
				<div className="absolute -bottom-32 -left-16 h-80 w-80 rounded-full bg-cyan/10 blur-3xl" aria-hidden="true" />
				<Link to="/openings" className="relative inline-flex w-fit">
					<img src={logoUrl()} alt={boot.company_name || ''} className="h-9 w-auto max-w-[200px] object-contain" />
				</Link>
				<div className="relative mt-auto max-w-md">
					<p className="eyebrow !text-link">{boot.portal_title}</p>
					<h2 className="mt-3 text-[32px] leading-tight font-bold tracking-[-0.02em] text-ink">{boot.tagline || 'Find your next role with us.'}</h2>
					<ul className="mt-8 flex flex-col gap-3">
						{POINTS.map((point) => (
							<li key={point.text} className="flex items-center gap-3 rounded-xl border border-line bg-white px-3.5 py-3 text-[14.5px] font-medium text-ink-2 shadow-card">
								<IconTile tone={point.tone} size="h-9 w-9">
									{point.icon}
								</IconTile>
								{point.text}
							</li>
						))}
					</ul>
				</div>
				<p className="relative mt-12 text-xs text-muted">{boot.company_name}</p>
			</aside>

			<main className="flex items-center justify-center px-5 py-10 sm:px-10">
				<div className="w-full max-w-[420px]">
					<Link to="/openings" className="mb-8 inline-flex lg:hidden">
						<img src={logoUrl()} alt={boot.company_name || ''} className="h-9 w-auto max-w-[200px] object-contain" />
					</Link>
					<h1 className="text-[26px] font-bold tracking-[-0.015em]">{title}</h1>
					{subtitle && <p className="mt-1.5 mb-7 text-sm text-muted">{subtitle}</p>}
					{children}
					{footer && <p className="mt-6 text-center text-sm text-muted">{footer}</p>}
					<p className="mt-8 text-center text-sm">
						<Link to="/openings" className="font-medium text-muted hover:text-ink">
							Browse job openings without signing in
						</Link>
					</p>
				</div>
			</main>
		</div>
	)
}
