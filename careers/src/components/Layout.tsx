import { useEffect, useRef, useState, type FormEvent, type ReactNode, type RefObject } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
	BadgeCheck,
	Bell,
	Briefcase,
	CalendarClock,
	ChevronDown,
	ChevronRight,
	ClipboardList,
	FileText,
	KeyRound,
	LayoutDashboard,
	LogOut,
	Menu,
	MessageSquareText,
	Search,
	UserRound,
	X,
} from 'lucide-react'
import { boot, logoUrl } from '@/lib/boot'
import { logout, useApi } from '@/lib/api'
import type { Dashboard } from '@/lib/types'
import { formatDate, formatLongDate, formatTime } from '@/lib/format'
import { Avatar, IconTile, Pill, StatusPill } from './ui'
import PortalFooter from './PortalFooter'

interface NavItem {
	to: string
	label: string
	icon: ReactNode
	end?: boolean
	badge?: number
	badgeTitle?: string
}

const icon = 'h-[18px] w-[18px] shrink-0'

const navClass = (isActive: boolean) =>
	`flex items-center gap-3 rounded-lg px-3 py-[9px] text-[14px] transition-colors ${
		isActive ? 'bg-brand-soft font-semibold text-link' : 'font-medium text-ink-2 hover:bg-head hover:text-ink [&_svg]:text-[#7a879b]'
	}`

/** Close a popup on an outside click or Escape. */
function useDismiss(open: boolean, ref: RefObject<HTMLElement | null>, close: () => void) {
	useEffect(() => {
		if (!open) return
		const handler = (event: MouseEvent | KeyboardEvent) => {
			if (event instanceof KeyboardEvent ? event.key === 'Escape' : !ref.current?.contains(event.target as Node)) close()
		}
		document.addEventListener('mousedown', handler)
		document.addEventListener('keydown', handler)
		return () => {
			document.removeEventListener('mousedown', handler)
			document.removeEventListener('keydown', handler)
		}
	}, [open, ref, close])
}

function Sidebar({ onNavigate, onClose }: { onNavigate?: () => void; onClose?: () => void }) {
	const { data } = useApi<Dashboard>('get_dashboard')
	const items: NavItem[] = [
		{ to: '/', label: 'Dashboard', icon: <LayoutDashboard className={icon} />, end: true },
		{ to: '/openings', label: 'Job Openings', icon: <Briefcase className={icon} /> },
		{ to: '/applications', label: 'My Applications', icon: <FileText className={icon} /> },
		{
			to: '/interviews',
			label: 'Interviews',
			icon: <CalendarClock className={icon} />,
			badge: data?.counts.awaiting_response,
			badgeTitle: 'waiting for your response',
		},
		{ to: '/feedback', label: 'Feedback', icon: <MessageSquareText className={icon} /> },
		{
			to: '/offers',
			label: 'Offers',
			icon: <BadgeCheck className={icon} />,
			badge: data?.counts.offers,
			badgeTitle: 'waiting for your response',
		},
		{ to: '/profile', label: 'My Profile', icon: <UserRound className={icon} /> },
	]

	return (
		<div className="flex h-full flex-col border-r border-line bg-white">
			<div className="px-5 pt-6 pb-5">
				<Link to="/" onClick={onNavigate} aria-label="Dashboard" className="block">
					<img src={logoUrl()} alt="" className="portal-logo max-w-full object-left" />
				</Link>
				<div className="mt-3 flex items-center gap-2">
					<div className="min-w-0 flex-1 leading-tight">
						<p className="truncate text-[17px] font-bold tracking-[-0.01em] text-ink">{boot.portal_title}</p>
						<p className="truncate text-[12.5px] text-muted">Candidate Portal</p>
					</div>
					{onClose && (
						<button className="rounded-lg p-1.5 text-ink-2 hover:bg-head" aria-label="Close menu" onClick={onClose}>
							<X className="h-5 w-5" />
						</button>
					)}
				</div>
			</div>
			<nav aria-label="Portal" className="flex-1 overflow-y-auto px-3">
				<ul className="flex flex-col gap-0.5">
					{items.map((item) => (
						<li key={item.to}>
							<NavLink
								to={item.to}
								end={item.end}
								onClick={onNavigate}
								className={({ isActive }) => navClass(isActive)}
							>
								{item.icon}
								<span className="flex-1 truncate">{item.label}</span>
								{!!item.badge && (
									<span className="rounded-full bg-[#f97316] px-1.5 py-px text-[11px] leading-4 font-bold text-white" title={`${item.badge} ${item.badgeTitle}`}>
										{item.badge}
									</span>
								)}
							</NavLink>
						</li>
					))}
				</ul>
			</nav>
			<div className="border-t border-line p-3">
				<NavLink to="/account" onClick={onNavigate} className={({ isActive }) => navClass(isActive)}>
					<KeyRound className={icon} /> Account & Password
				</NavLink>
				<button onClick={() => logout()} className={`${navClass(false)} mt-0.5 w-full text-left`}>
					<LogOut className={icon} /> Log out
				</button>
			</div>
		</div>
	)
}

function UserMenu() {
	const [open, setOpen] = useState(false)
	const ref = useRef<HTMLDivElement>(null)
	useDismiss(open, ref, () => setOpen(false))

	return (
		<div className="relative" ref={ref}>
			<button className="flex items-center gap-2.5 rounded-lg py-1 pr-2 pl-1 hover:bg-head" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
				<Avatar name={boot.full_name} src={boot.photo} />
				<span className="hidden text-left leading-tight sm:block">
					<span className="block max-w-[180px] truncate text-sm font-semibold">{boot.full_name}</span>
					<span className="block max-w-[180px] truncate text-xs text-muted">{boot.email}</span>
				</span>
				<ChevronDown className="h-4 w-4 text-muted" />
			</button>
			{open && (
				<div role="menu" className="absolute right-0 z-40 mt-2 w-60 overflow-hidden rounded-xl border border-line bg-white shadow-pop">
					<NavLink role="menuitem" to="/profile" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2.5 text-sm hover:bg-hover">
						<UserRound className="h-4 w-4 text-muted" /> My Profile
					</NavLink>
					<NavLink role="menuitem" to="/account" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2.5 text-sm hover:bg-hover">
						<KeyRound className="h-4 w-4 text-muted" /> Account & Password
					</NavLink>
					<button role="menuitem" onClick={() => logout()} className="flex w-full items-center gap-2 border-t border-line-soft px-4 py-2.5 text-left text-sm text-bad hover:bg-bad-soft">
						<LogOut className="h-4 w-4" /> Log out
					</button>
				</div>
			)}
		</div>
	)
}

function SearchBox() {
	const navigate = useNavigate()
	const [q, setQ] = useState('')
	const submit = (event: FormEvent) => {
		event.preventDefault()
		navigate(`/openings${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`)
	}
	return (
		<form onSubmit={submit} className="relative hidden w-full max-w-md md:block" role="search">
			<Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" />
			<input className="input h-10 pl-9" placeholder="Search jobs by title, skill or location" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search jobs" />
		</form>
	)
}

interface Attention {
	key: string
	icon: ReactNode
	tone: 'orange' | 'blue' | 'green' | 'violet'
	title: string
	pill: ReactNode
	text: string
	to: string
}

/** What waits for the candidate, from the dashboard data the sidebar already loads. */
function attentionItems(data: Dashboard | undefined): Attention[] {
	if (!data) return []
	const items: Attention[] = []
	const offer = data.offer
	if (offer?.can_respond)
		items.push({
			key: 'offer',
			icon: <BadgeCheck className="h-5 w-5" />,
			tone: 'green',
			title: `Offer: ${offer.job_title}`,
			pill: <StatusPill status="Awaiting Response" />,
			text: offer.valid_till ? `Respond by ${formatDate(offer.valid_till)}` : 'Waiting for your answer',
			to: `/offers/${encodeURIComponent(offer.name)}`,
		})
	if (offer?.needs_joining)
		items.push({
			key: 'joining',
			icon: <ClipboardList className="h-5 w-5" />,
			tone: 'orange',
			title: 'Joining details',
			pill: <Pill tone="amber">Pending</Pill>,
			text: `Send your details and documents for ${offer.job_title}`,
			to: `/offers/${encodeURIComponent(offer.name)}`,
		})
	for (const interview of data.interviews.filter((i) => i.can_respond && i.response === 'Awaiting Response'))
		items.push({
			key: interview.name,
			icon: <CalendarClock className="h-5 w-5" />,
			tone: 'blue',
			title: interview.round,
			pill: <StatusPill status="Awaiting Response" />,
			text: `${formatLongDate(interview.date)} · ${formatTime(interview.from_time)}`,
			to: '/interviews',
		})
	const missing = data.profile.checklist.filter((item) => !item.done).length
	if (missing)
		items.push({
			key: 'profile',
			icon: <UserRound className="h-5 w-5" />,
			tone: 'violet',
			title: 'Complete your profile',
			pill: <Pill tone="violet">{data.profile.completion}%</Pill>,
			text: `${missing} step${missing === 1 ? '' : 's'} left before you can apply`,
			to: '/profile',
		})
	return items
}

function AttentionBell() {
	const { data } = useApi<Dashboard>('get_dashboard')
	const [open, setOpen] = useState(false)
	const ref = useRef<HTMLDivElement>(null)
	useDismiss(open, ref, () => setOpen(false))
	const items = attentionItems(data)

	return (
		<div className="relative" ref={ref}>
			<button
				className="relative flex h-10 w-10 items-center justify-center rounded-lg text-ink-2 hover:bg-head"
				aria-label={items.length ? `${items.length} item${items.length === 1 ? ' needs' : 's need'} your attention` : 'Nothing needs your attention'}
				aria-expanded={open}
				onClick={() => setOpen((v) => !v)}
			>
				<Bell className="h-5 w-5" />
				{items.length > 0 && <span className="absolute top-2 right-2.5 h-2 w-2 rounded-full bg-[#ef4444] ring-2 ring-white" aria-hidden="true" />}
			</button>
			{open && (
				<div className="fixed inset-x-3 top-16 z-40 rounded-xl border border-line bg-white p-2 shadow-pop sm:absolute sm:inset-x-auto sm:top-auto sm:right-0 sm:mt-2 sm:w-[380px]">
					<p className="px-2 pt-1 pb-2 text-[13px] font-semibold text-ink">Needs your attention</p>
					{items.length ? (
						<ul className="flex flex-col gap-1.5">
							{items.map((item) => (
								<li key={item.key}>
									<Link to={item.to} onClick={() => setOpen(false)} className="flex items-center gap-3 rounded-lg border border-line-soft px-3 py-2.5 hover:bg-hover">
										<IconTile tone={item.tone} size="h-10 w-10">
											{item.icon}
										</IconTile>
										<div className="min-w-0 flex-1">
											<div className="flex items-center gap-2">
												<p className="min-w-0 truncate text-[14px] font-semibold text-ink">{item.title}</p>
												<span className="shrink-0">{item.pill}</span>
											</div>
											<p className="truncate text-[12.5px] text-muted">{item.text}</p>
										</div>
										<ChevronRight className="h-4 w-4 shrink-0 text-muted" />
									</Link>
								</li>
							))}
						</ul>
					) : (
						<p className="px-2 pb-3 text-sm text-muted">You are all caught up.</p>
					)}
				</div>
			)}
		</div>
	)
}

/** Signed-in candidate: white sidebar + white top bar. */
export default function Layout() {
	const [drawer, setDrawer] = useState(false)
	const location = useLocation()

	useEffect(() => {
		setDrawer(false)
		window.scrollTo({ top: 0 })
	}, [location.pathname])

	useEffect(() => {
		document.body.style.overflow = drawer ? 'hidden' : ''
	}, [drawer])

	return (
		<div className="flex min-h-screen flex-col lg:pl-[264px]">
			<aside className="fixed inset-y-0 left-0 hidden w-[264px] lg:block">
				<Sidebar />
			</aside>

			<header className="sticky top-0 z-30 border-b border-line bg-white/95 backdrop-blur">
				<div className="flex min-h-16 items-center gap-3 px-4 py-2 sm:px-6 lg:px-8">
					<button className="btn btn-ghost -ml-2 h-9 w-9 p-0 lg:hidden" aria-label="Open menu" onClick={() => setDrawer(true)}>
						<Menu className="h-5 w-5" />
					</button>
					<Link to="/" className="flex items-center gap-2 lg:hidden" aria-label="Home">
						<img src={logoUrl()} alt="" className="portal-logo max-w-[45vw] sm:max-w-[240px]" />
					</Link>
					<SearchBox />
					<div className="ml-auto flex items-center gap-1.5">
						<AttentionBell />
						<UserMenu />
					</div>
				</div>
			</header>

			<main className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
				<Outlet />
			</main>
			<PortalFooter inner="max-w-[1280px] px-4 sm:px-6 lg:px-8" />

			{drawer && (
				<div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
					<div className="absolute inset-0 bg-[#0f172a]/45" onClick={() => setDrawer(false)} />
					<div className="absolute inset-y-0 left-0 w-[280px] max-w-[85vw] shadow-pop">
						<Sidebar onNavigate={() => setDrawer(false)} onClose={() => setDrawer(false)} />
					</div>
				</div>
			)}
		</div>
	)
}

/** Guests: openings are public, with sign in / register in the top bar. */
export function PublicLayout() {
	const location = useLocation()
	const next = encodeURIComponent(location.pathname + location.search)
	useEffect(() => window.scrollTo({ top: 0 }), [location.pathname])
	return (
		<div className="flex min-h-screen flex-col">
			<header className="sticky top-0 z-30 border-b border-line bg-white/95 backdrop-blur">
				<div className="mx-auto flex min-h-16 w-full max-w-[1200px] items-center gap-4 px-4 py-2 sm:px-6">
					<Link to="/openings" className="flex items-center gap-3" aria-label="Job openings">
						<img src={logoUrl()} alt="" className="portal-logo max-w-[40vw] sm:max-w-[320px]" />
						<span className="hidden border-l border-line pl-3 text-sm font-semibold text-ink-2 sm:block">{boot.portal_title}</span>
					</Link>
					<nav className="ml-auto flex items-center gap-2">
						<NavLink to="/openings" className={({ isActive }) => `hidden rounded-lg px-3 py-2 text-sm font-medium sm:block ${isActive ? 'text-link' : 'text-ink-2 hover:text-ink'}`}>
							Job openings
						</NavLink>
						<Link to={`/login?next=${next}`} className="btn btn-default btn-sm">
							Sign in
						</Link>
						{!!boot.allow_registration && (
							<Link to={`/register?next=${next}`} className="btn btn-primary btn-sm">
								Register
							</Link>
						)}
					</nav>
				</div>
			</header>
			<main className="mx-auto w-full max-w-[1200px] flex-1 px-4 py-8 sm:px-6">
				<Outlet />
			</main>
			<PortalFooter />
		</div>
	)
}
