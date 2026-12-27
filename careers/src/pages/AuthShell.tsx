import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { BadgeCheck, Briefcase, CalendarClock, FileText } from 'lucide-react'
import { boot, logoUrl } from '@/lib/boot'
import { IconTile } from '@/components/ui'
import PortalFooter from '@/components/PortalFooter'

const POINTS = [
	{ icon: <Briefcase className="h-[18px] w-[18px]" />, tone: 'blue', text: 'Browse open jobs and apply with one profile' },
	{ icon: <FileText className="h-[18px] w-[18px]" />, tone: 'orange', text: 'Track every application, stage by stage' },
	{ icon: <CalendarClock className="h-[18px] w-[18px]" />, tone: 'violet', text: 'Confirm interview slots or ask for another time' },
	{ icon: <BadgeCheck className="h-[18px] w-[18px]" />, tone: 'green', text: 'Read, download and accept your offer letter' },
] as const

/** Split screen for sign in / register: light panel (or the banner photo) on the left, form on the right. */
export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
	const banner = boot.banner_image
	return (
		<div className="grid min-h-screen lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
			<aside
				className={`relative hidden overflow-hidden border-r border-line p-12 lg:flex lg:flex-col ${banner ? 'portal-banner' : 'bg-brand-wash'}`}
				style={banner ? { backgroundImage: `url(${JSON.stringify(banner)})` } : undefined}
			>
				{!banner && (
					<>
						<div className="absolute -top-24 -right-24 h-72 w-72 rounded-full bg-brand/10 blur-3xl" aria-hidden="true" />
						<div className="absolute -bottom-32 -left-16 h-80 w-80 rounded-full bg-cyan/10 blur-3xl" aria-hidden="true" />
					</>
				)}
				{/* on the photo the logo sits on a white plate, so a dark logo stays visible */}
				<Link to="/openings" className={`relative inline-flex w-fit ${banner ? 'rounded-xl bg-white/95 px-3.5 py-2.5 shadow-card' : ''}`}>
					<img src={logoUrl()} alt={boot.company_name || ''} className="portal-logo max-w-[280px]" />
				</Link>
				<div className="relative mt-auto max-w-md">
					<p className={`eyebrow ${banner ? '!text-white/80' : '!text-link'}`}>{boot.portal_title}</p>
					<h2 className={`mt-3 text-[32px] leading-tight font-bold tracking-[-0.02em] ${banner ? 'text-white' : 'text-ink'}`}>{boot.tagline || 'Find your next role with us.'}</h2>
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
			</aside>

			<main className="flex flex-col px-5 py-10 sm:px-10">
				<div className="m-auto w-full max-w-[420px]">
					<Link to="/openings" className="mb-8 inline-flex lg:hidden">
						<img src={logoUrl()} alt={boot.company_name || ''} className="portal-logo max-w-[240px]" />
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
				<PortalFooter compact className="mx-auto mt-10 w-full max-w-[420px]" />
			</main>
		</div>
	)
}
