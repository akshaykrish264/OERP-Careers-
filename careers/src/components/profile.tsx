import { useRef, useState, type ChangeEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ChevronRight, Circle, ExternalLink, FileText, Upload } from 'lucide-react'
import type { ChecklistItem, FileRef } from '@/lib/types'
import { boot } from '@/lib/boot'
import { formatBytes } from '@/lib/format'
import { Card, CardHeader, Pill, RingMeter, Spinner } from './ui'

/** Where each "Complete your profile" item is filled in. */
export const CHECKLIST_LINK: Record<string, string> = {
	contact: '/profile?edit=personal',
	basic: '/profile?edit=personal',
	location: '/profile?edit=personal',
	skills: '/profile?edit=skills',
	experience: '/profile?edit=experience',
	education: '/profile?edit=education',
	id: '/profile?tab=cv',
	resume: '/profile?tab=cv',
}

export function Checklist({ items, onlyMissing = false }: { items: ChecklistItem[]; onlyMissing?: boolean }) {
	const shown = onlyMissing ? items.filter((item) => !item.done) : items
	return (
		<ul className="flex flex-col gap-0.5">
			{shown.map((item) => (
				<li key={item.key}>
					<Link to={CHECKLIST_LINK[item.key] || '/profile'} className="group flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-[13.5px] hover:bg-head">
						{item.done ? (
							<CheckCircle2 className="h-4 w-4 shrink-0 text-ok" aria-label="Done" />
						) : (
							<Circle className="h-4 w-4 shrink-0 text-[#98a2b3]" aria-label="To do" />
						)}
						<span className={`flex-1 ${item.done ? 'text-muted' : 'text-ink'}`}>{item.label}</span>
						{!item.done && <ChevronRight className="h-4 w-4 text-muted opacity-60 group-hover:opacity-100" />}
					</Link>
				</li>
			))}
		</ul>
	)
}

/** Profile completion: ring, what is left, and a link to each missing item. */
export function ProfileCompletionCard({ completion, checklist, footer }: { completion: number; checklist: ChecklistItem[]; footer?: ReactNode }) {
	const missing = checklist.filter((item) => !item.done).length
	return (
		<Card>
			<CardHeader title="Profile completion" action={<Pill tone={missing ? 'amber' : 'green'}>{missing ? `${missing} left` : 'Complete'}</Pill>} />
			<div className="px-5 pb-5">
				<div className="flex items-center gap-4">
					<RingMeter value={completion} size={92} />
					<p className="text-[13.5px] text-muted">
						{missing ? `${missing} step${missing === 1 ? '' : 's'} left. A complete profile is needed to apply.` : 'All done. You can apply for any open job.'}
					</p>
				</div>
				{missing > 0 && (
					<div className="mt-4 border-t border-line-soft pt-3">
						<Checklist items={checklist} />
					</div>
				)}
				{footer && <div className="mt-4">{footer}</div>}
			</div>
		</Card>
	)
}

/** A private file served by oerp_careers.api.file, opened in a new tab. */
export function FileLink({ file, children }: { file: FileRef | null | undefined; children?: ReactNode }) {
	if (!file) return null
	if (!file.url) return <span className="text-sm text-muted">{file.name}</span>
	return (
		<a href={`${file.url}&inline=1`} target="_blank" rel="noopener noreferrer" className="inline-flex min-w-0 items-center gap-1.5 text-sm font-medium text-link hover:underline">
			<FileText className="h-4 w-4 shrink-0" />
			<span className="truncate">{children || file.name}</span>
			<ExternalLink className="h-3.5 w-3.5 shrink-0 opacity-70" />
		</a>
	)
}

export function FileSize({ file }: { file: FileRef | null | undefined }) {
	const size = formatBytes(file?.size)
	return size ? <span className="num text-xs text-muted">{size}</span> : null
}

/** File picker button: checks type and size in the browser before calling onPick. */
export function UploadButton({
	accept,
	label,
	onPick,
	onError,
	className = 'btn btn-default btn-sm',
	disabled,
	icon,
	iconOnly = false,
}: {
	accept: string[]
	label: string
	onPick: (file: File) => Promise<unknown>
	onError: (message: string) => void
	className?: string
	disabled?: boolean
	icon?: ReactNode
	iconOnly?: boolean
}) {
	const input = useRef<HTMLInputElement>(null)
	const [busy, setBusy] = useState(false)
	const limit = boot.max_file_size_mb || 5

	const change = async (event: ChangeEvent<HTMLInputElement>) => {
		const file = event.target.files?.[0]
		event.target.value = ''
		if (!file) return
		const ext = file.name.split('.').pop()?.toLowerCase() || ''
		if (!accept.includes(ext)) return onError(`Allowed file types: ${accept.map((a) => a.toUpperCase()).join(', ')}`)
		if (file.size > limit * 1024 * 1024) return onError(`The file is larger than ${limit} MB.`)
		setBusy(true)
		try {
			await onPick(file)
		} finally {
			setBusy(false)
		}
	}

	return (
		<>
			<input ref={input} type="file" className="hidden" accept={accept.map((a) => `.${a}`).join(',')} onChange={change} />
			<button
				type="button"
				className={className}
				disabled={busy || disabled}
				aria-label={iconOnly ? label : undefined}
				title={iconOnly ? label : undefined}
				onClick={() => input.current?.click()}
			>
				{busy ? <Spinner /> : icon || <Upload className="h-4 w-4" />}
				{!iconOnly && (busy ? 'Uploading...' : label)}
			</button>
		</>
	)
}
