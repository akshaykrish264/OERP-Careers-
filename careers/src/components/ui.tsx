import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, ArrowLeft, CheckCircle2, Info, Loader2, TriangleAlert } from 'lucide-react'
import { errorMessage } from '@/lib/api'
import { initials } from '@/lib/format'

/* ------------------------------------------------------------- primitives */

export function Spinner({ className = 'h-4 w-4' }: { className?: string }) {
	return <Loader2 className={`${className} animate-spin`} aria-hidden="true" />
}

export function Skeleton({ className }: { className: string }) {
	return <div className={`skeleton ${className}`} />
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
	return <section className={`card ${className}`}>{children}</section>
}

export function CardHeader({ title, action, subtitle }: { title: ReactNode; action?: ReactNode; subtitle?: ReactNode }) {
	return (
		<div className="flex items-start justify-between gap-3 px-5 pt-4 pb-3">
			<div className="min-w-0">
				<h2 className="text-[15.5px] font-bold text-ink">{title}</h2>
				{subtitle && <p className="mt-0.5 text-[13px] text-muted">{subtitle}</p>}
			</div>
			{action && <div className="shrink-0">{action}</div>}
		</div>
	)
}

export function PageHeader({
	title,
	subtitle,
	actions,
	back,
}: {
	title: ReactNode
	subtitle?: ReactNode
	actions?: ReactNode
	back?: { to: string; label: string }
}) {
	return (
		<div className="mb-6">
			{back && (
				<Link to={back.to} className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-ink">
					<ArrowLeft className="h-4 w-4" /> {back.label}
				</Link>
			)}
			<div className="flex flex-wrap items-end justify-between gap-3">
				<div className="min-w-0">
					<h1 className="text-[26px] leading-tight font-bold tracking-[-0.02em] text-ink">{title}</h1>
					{subtitle && <p className="mt-1 text-[14.5px] text-muted">{subtitle}</p>}
				</div>
				{actions && <div className="flex flex-wrap gap-2">{actions}</div>}
			</div>
		</div>
	)
}

type Tone = 'blue' | 'green' | 'amber' | 'red' | 'violet' | 'cyan' | 'slate'

const TONES: Record<Tone, string> = {
	blue: 'bg-brand-soft text-link',
	green: 'bg-ok-soft text-ok',
	amber: 'bg-orange-soft text-orange',
	red: 'bg-bad-soft text-bad',
	violet: 'bg-violet-soft text-violet',
	cyan: 'bg-cyan-soft text-[#0e7490]',
	slate: 'bg-[#eef1f5] text-[#475467]',
}

export function Pill({ tone = 'slate', children }: { tone?: Tone; children: ReactNode }) {
	return <span className={`inline-flex items-center rounded-md px-2 py-[3px] text-[12px] leading-4 font-semibold whitespace-nowrap ${TONES[tone]}`}>{children}</span>
}

const STAGE_TONE: Record<string, Tone> = {
	Applied: 'blue',
	Shortlisted: 'violet',
	Interview: 'amber',
	Selected: 'cyan',
	'Offer Sent': 'blue',
	'Offer Accepted': 'green',
	Hired: 'green',
	'Offer Declined': 'red',
	'Not Selected': 'red',
	'On Hold': 'slate',
}

export const StagePill = ({ stage }: { stage: string }) => <Pill tone={STAGE_TONE[stage] || 'slate'}>{stage}</Pill>

const STATUS_TONE: Record<string, Tone> = {
	Scheduled: 'blue',
	'Under Review': 'amber',
	Cleared: 'green',
	'Not Cleared': 'red',
	Cancelled: 'slate',
	'Awaiting Response': 'amber',
	Accepted: 'green',
	'Reschedule Requested': 'violet',
	Rejected: 'red',
	'Pending Review': 'amber',
	Verified: 'green',
}

const STATUS_LABEL: Record<string, string> = { Rejected: 'Declined' }

export const StatusPill = ({ status, label }: { status: string; label?: string }) => (
	<Pill tone={STATUS_TONE[status] || 'slate'}>{label || STATUS_LABEL[status] || status}</Pill>
)

export function Notice({ tone = 'blue', title, children }: { tone?: 'blue' | 'green' | 'amber' | 'red'; title?: ReactNode; children?: ReactNode }) {
	const styles = {
		blue: ['border-[#bfd3fb] bg-[#f1f6ff] text-[#1e3a8a]', <Info key="i" className="mt-0.5 h-4 w-4 shrink-0" />],
		green: ['border-[#b7e4c7] bg-[#effaf3] text-[#14532d]', <CheckCircle2 key="i" className="mt-0.5 h-4 w-4 shrink-0" />],
		amber: ['border-[#f8d9a8] bg-[#fff8ec] text-[#7c2d12]', <TriangleAlert key="i" className="mt-0.5 h-4 w-4 shrink-0" />],
		red: ['border-[#f5c2c2] bg-[#fef3f3] text-[#7f1d1d]', <AlertCircle key="i" className="mt-0.5 h-4 w-4 shrink-0" />],
	}[tone]
	return (
		<div className={`flex gap-2.5 rounded-[10px] border px-3.5 py-3 text-sm ${styles[0]}`} role={tone === 'red' ? 'alert' : undefined}>
			{styles[1]}
			<div className="min-w-0">
				{title && <p className="font-semibold">{title}</p>}
				{children && <div className={title ? 'mt-0.5' : ''}>{children}</div>}
			</div>
		</div>
	)
}

export function EmptyState({ icon, title, text, action }: { icon: ReactNode; title: string; text?: ReactNode; action?: ReactNode }) {
	return (
		<div className="flex flex-col items-center px-6 py-14 text-center">
			<div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-link">{icon}</div>
			<p className="text-[15px] font-semibold">{title}</p>
			{text && <p className="mt-1 max-w-md text-sm text-muted">{text}</p>}
			{action && <div className="mt-5">{action}</div>}
		</div>
	)
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
	return (
		<Card>
			<EmptyState
				icon={<AlertCircle className="h-6 w-6" />}
				title="Could not load this page"
				text={errorMessage(error)}
				action={
					onRetry && (
						<button className="btn btn-default" onClick={onRetry}>
							Try again
						</button>
					)
				}
			/>
		</Card>
	)
}

export function PageSkeleton() {
	return (
		<div className="flex flex-col gap-4" aria-busy="true" aria-label="Loading">
			<Skeleton className="h-8 w-64" />
			<div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
				{[0, 1, 2, 3].map((i) => (
					<Skeleton key={i} className="h-24 w-full" />
				))}
			</div>
			<Skeleton className="h-64 w-full" />
		</div>
	)
}

export function Avatar({ name, src, size = 'h-9 w-9 text-xs' }: { name?: string | null; src?: string | null; size?: string }) {
	return (
		<span className={`inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-brand font-bold text-on-brand ${size}`}>
			{src ? <img src={src} alt="" className="h-full w-full object-cover" /> : initials(name)}
		</span>
	)
}

/* ------------------------------------------------------------- figures */

type TileTone = 'orange' | 'blue' | 'green' | 'red' | 'violet' | 'cyan'
const TILE: Record<TileTone, string> = {
	orange: 'bg-orange-soft text-orange',
	blue: 'bg-brand-soft text-link',
	green: 'bg-ok-soft text-ok',
	red: 'bg-bad-soft text-bad',
	violet: 'bg-violet-soft text-violet',
	cyan: 'bg-cyan-soft text-[#0e7490]',
}

export function IconTile({ tone, children, size = 'h-11 w-11' }: { tone: TileTone; children: ReactNode; size?: string }) {
	return <span className={`flex shrink-0 items-center justify-center rounded-[10px] ${size} ${TILE[tone]}`}>{children}</span>
}

/** Text colour of a tile tone, for the KPI tile's supporting line. */
const TILE_TEXT: Record<TileTone, string> = {
	orange: 'text-orange',
	blue: 'text-link',
	green: 'text-ok',
	red: 'text-bad',
	violet: 'text-violet',
	cyan: 'text-[#0e7490]',
}

/** Stat tile: label, value, one supporting line (the KPI row). */
export function StatTile({
	icon,
	tone,
	label,
	value,
	note,
	to,
}: {
	icon: ReactNode
	tone: TileTone
	label: string
	value: ReactNode
	note?: ReactNode
	to?: string
}) {
	const body = (
		<div className="flex items-start gap-3.5 p-[18px]">
			<IconTile tone={tone} size="h-12 w-12">
				{icon}
			</IconTile>
			<div className="min-w-0">
				<p className="text-[14px] font-medium text-ink-2">{label}</p>
				<p className="num mt-0.5 text-[28px] leading-8 font-bold tracking-[-0.02em] text-ink">{value}</p>
				{note && <p className={`mt-1 text-[13px] font-medium ${TILE_TEXT[tone]}`}>{note}</p>}
			</div>
		</div>
	)
	return to ? (
		<Link to={to} className="card block transition-shadow hover:shadow-pop">
			{body}
		</Link>
	) : (
		<div className="card">{body}</div>
	)
}

/** Linear meter: a ratio against 100, fill on a lighter step of the same hue. */
export function Meter({ value, label }: { value: number; label: string }) {
	const v = Math.max(0, Math.min(100, Math.round(value)))
	return (
		<div role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={v} aria-label={label} className="h-2 w-full rounded-full bg-brand-soft">
			<div className="h-2 rounded-full bg-brand" style={{ width: `${v}%` }} />
		</div>
	)
}

/** Ring meter for profile completion: figure in the centre, same-hue track. */
export function RingMeter({ value, size = 132 }: { value: number; size?: number }) {
	const v = Math.max(0, Math.min(100, Math.round(value)))
	const stroke = 10
	const r = (size - stroke) / 2
	const c = 2 * Math.PI * r
	return (
		<div className="relative inline-flex" style={{ width: size, height: size }} role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={v} aria-label="Profile completion">
			<svg width={size} height={size} className="-rotate-90">
				<circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-brand-soft" />
				<circle
					cx={size / 2}
					cy={size / 2}
					r={r}
					fill="none"
					strokeWidth={stroke}
					className="stroke-brand"
					strokeLinecap="round"
					strokeDasharray={c}
					strokeDashoffset={c * (1 - v / 100)}
				/>
			</svg>
			<span
				className="num absolute inset-0 flex items-center justify-center font-bold text-ink"
				style={{ fontSize: Math.round(size * 0.21) }}
			>
				{v}%
			</span>
		</div>
	)
}

/* --------------------------------------------------------------- forms */

export function Field({
	label,
	required,
	hint,
	children,
	className = '',
}: {
	label: string
	required?: boolean
	hint?: ReactNode
	children: ReactNode
	className?: string
}) {
	return (
		<label className={`flex flex-col gap-1.5 ${className}`}>
			<span className="text-[13px] font-medium text-ink-2">
				{label}
				{required && <span className="ml-0.5 text-bad">*</span>}
			</span>
			{children}
			{hint && <span className="text-xs text-muted">{hint}</span>}
		</label>
	)
}

export function KeyValues({ items, wide = [] }: { items: [string, ReactNode][]; wide?: string[] }) {
	return (
		<dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
			{items.map(([key, value]) => (
				<div key={key} className={wide.includes(key) ? 'min-w-0 sm:col-span-2' : 'min-w-0'}>
					<dt className="text-[12.5px] font-medium text-muted">{key}</dt>
					<dd className="mt-0.5 text-sm break-words text-ink">{value || <span className="text-[#94a3b8]">Not added</span>}</dd>
				</div>
			))}
		</dl>
	)
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { key: T; label: string; icon?: ReactNode; badge?: ReactNode }[]; value: T; onChange: (key: T) => void }) {
	return (
		<div className="flex gap-1 overflow-x-auto border-b border-line" role="tablist">
			{tabs.map((tab) => (
				<button
					key={tab.key}
					role="tab"
					aria-selected={value === tab.key}
					onClick={() => onChange(tab.key)}
					className={`-mb-px flex items-center gap-2 border-b-2 px-3.5 py-2.5 text-sm font-medium whitespace-nowrap transition-colors ${
						value === tab.key ? 'border-brand text-link' : 'border-transparent text-muted hover:text-ink'
					}`}
				>
					{tab.icon}
					{tab.label}
					{tab.badge}
				</button>
			))}
		</div>
	)
}
