import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { CircleAlert, CircleCheck, X } from 'lucide-react'

/* ------------------------------------------------------------------ toast */

interface Toast {
	id: number
	tone: 'success' | 'error'
	text: string
}

const ToastContext = createContext<(tone: Toast['tone'], text: string) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
	const [toasts, setToasts] = useState<Toast[]>([])
	const next = useRef(1)

	const push = useCallback((tone: Toast['tone'], text: string) => {
		const id = next.current++
		setToasts((list) => [...list, { id, tone, text }])
		window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), tone === 'error' ? 8000 : 5000)
	}, [])

	return (
		<ToastContext.Provider value={push}>
			{children}
			<div className="pointer-events-none fixed right-4 bottom-4 z-[60] flex w-[min(380px,calc(100vw-32px))] flex-col gap-2" aria-live="polite">
				{toasts.map((toast) => (
					<div
						key={toast.id}
						className={`pointer-events-auto flex items-start gap-3 rounded-[12px] border bg-white px-4 py-3 text-sm shadow-pop ${
							toast.tone === 'error' ? 'border-[#fca5a5]' : 'border-[#86efac]'
						}`}
					>
						{toast.tone === 'error' ? (
							<CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#dc2626]" />
						) : (
							<CircleCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#16a34a]" />
						)}
						<p className="flex-1 whitespace-pre-line">{toast.text}</p>
						<button aria-label="Dismiss" className="text-muted hover:text-ink" onClick={() => setToasts((list) => list.filter((t) => t.id !== toast.id))}>
							<X className="h-4 w-4" />
						</button>
					</div>
				))}
			</div>
		</ToastContext.Provider>
	)
}

export const useToast = () => useContext(ToastContext)

/* ----------------------------------------------------------------- dialog */

export function Dialog({
	open,
	title,
	children,
	footer,
	onClose,
	wide = false,
}: {
	open: boolean
	title: ReactNode
	children: ReactNode
	footer: ReactNode
	onClose: () => void
	/** true: max-w-2xl; 'xl': max-w-4xl (forms with repeating rows) */
	wide?: boolean | 'xl'
}) {
	const panel = useRef<HTMLDivElement>(null)
	const close = useRef(onClose)
	useEffect(() => {
		close.current = onClose
	})

	useEffect(() => {
		if (!open) return
		const previous = document.activeElement as HTMLElement | null
		panel.current?.focus()
		const onKey = (event: KeyboardEvent) => event.key === 'Escape' && close.current()
		document.addEventListener('keydown', onKey)
		document.body.style.overflow = 'hidden'
		return () => {
			document.removeEventListener('keydown', onKey)
			document.body.style.overflow = ''
			previous?.focus()
		}
	}, [open])

	if (!open) return null
	return (
		<div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-6" role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : undefined}>
			<div className="absolute inset-0 bg-[#0f172a]/45" onClick={onClose} />
			<div
				ref={panel}
				tabIndex={-1}
				className={`relative flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-2xl bg-white shadow-pop outline-none sm:rounded-2xl ${wide === 'xl' ? 'max-w-4xl' : wide ? 'max-w-2xl' : 'max-w-lg'}`}
			>
				<div className="flex items-center justify-between border-b border-line-soft px-5 py-4">
					<h2 className="text-base font-semibold">{title}</h2>
					<button aria-label="Close" className="rounded p-1 text-muted hover:bg-head" onClick={onClose}>
						<X className="h-4 w-4" />
					</button>
				</div>
				<div className="overflow-y-auto px-5 py-4">{children}</div>
				<div className="flex flex-col-reverse gap-2 border-t border-line-soft bg-hover px-5 py-3 sm:flex-row sm:justify-end">{footer}</div>
			</div>
		</div>
	)
}
