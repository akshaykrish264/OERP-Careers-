import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Camera, ImagePlus, RotateCw, Trash2 } from 'lucide-react'
import { errorMessage } from '@/lib/api'
import { boot } from '@/lib/boot'
import { pagesToPdf, rotatePage, scanPage, SCAN_MAX_PAGES, thumbnail } from '@/lib/scanPdf'
import { Dialog } from './feedback'
import { Notice, Spinner } from './ui'

/* Scan a printed CV with the camera: one photo per page, from the live camera
   when the browser allows it (https or localhost), else photos taken with the
   phone's camera or chosen from files. The pages become one PDF, uploaded as the
   CV; the server reads it with OCR. Shown only when OCR is installed (boot.cv_scan). */

type Page = { id: number; canvas: HTMLCanvasElement; thumb: string }

const liveCameraPossible = () => window.isSecureContext && !!navigator.mediaDevices?.getUserMedia

function cameraProblem(error: unknown) {
	const name = error instanceof DOMException ? error.name : ''
	if (name === 'NotAllowedError' || name === 'SecurityError') return 'The camera was not allowed. Allow it for this site in your browser, or use Add photos.'
	if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No camera was found. Use Add photos.'
	if (name === 'NotReadableError') return 'The camera is in use by another program. Close it, or use Add photos.'
	return 'The camera could not be started. Use Add photos.'
}

export function CvScan({ replacing, onClose, onUpload }: { replacing: boolean; onClose: () => void; onUpload: (file: File) => Promise<void> }) {
	const video = useRef<HTMLVideoElement>(null)
	const picker = useRef<HTMLInputElement>(null)
	const nextId = useRef(1)
	const [camera, setCamera] = useState<'starting' | 'on' | 'off'>(() => (liveCameraPossible() ? 'starting' : 'off'))
	const [cameraNote, setCameraNote] = useState(() =>
		liveCameraPossible() ? '' : 'The camera cannot be opened from this page. Use Add photos: on a phone it lets you take each photo with the camera.',
	)
	const [pages, setPages] = useState<Page[]>([])
	const [busy, setBusy] = useState(false)
	const [error, setError] = useState('')
	const full = pages.length >= SCAN_MAX_PAGES

	useEffect(() => {
		if (!liveCameraPossible()) return
		let stream: MediaStream | null = null
		let closed = false
		navigator.mediaDevices
			.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 3840 }, height: { ideal: 2160 } } })
			.then((started) => {
				if (closed) {
					started.getTracks().forEach((track) => track.stop())
					return
				}
				stream = started
				if (video.current) {
					video.current.srcObject = started
					video.current.play().catch(() => undefined)
				}
				setCamera('on')
			})
			.catch((err: unknown) => {
				if (closed) return
				setCamera('off')
				setCameraNote(cameraProblem(err))
			})
		return () => {
			closed = true
			stream?.getTracks().forEach((track) => track.stop())
		}
	}, [])

	const add = (canvas: HTMLCanvasElement) => {
		const page = { id: nextId.current++, canvas, thumb: thumbnail(canvas) }
		setPages((list) => (list.length >= SCAN_MAX_PAGES ? list : [...list, page]))
	}

	const takePhoto = () => {
		const el = video.current
		if (!el || !el.videoWidth || full) return
		setError('')
		try {
			add(scanPage(el, el.videoWidth, el.videoHeight))
		} catch (err) {
			setError(errorMessage(err))
		}
	}

	const addPhotos = async (event: ChangeEvent<HTMLInputElement>) => {
		const files = Array.from(event.target.files || [])
		event.target.value = ''
		setError('')
		let room = SCAN_MAX_PAGES - pages.length
		for (const file of files) {
			if (room <= 0) {
				setError(`Up to ${SCAN_MAX_PAGES} pages. The other photos were not added.`)
				break
			}
			if (!file.type.startsWith('image/')) {
				setError('Add photos only (JPG or PNG).')
				continue
			}
			try {
				const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
				add(scanPage(bitmap, bitmap.width, bitmap.height))
				bitmap.close()
				room--
			} catch {
				setError('A photo could not be opened. Use a JPG or PNG photo.')
			}
		}
	}

	const rotate = (id: number) =>
		setPages((list) =>
			list.map((page) => {
				if (page.id !== id) return page
				const canvas = rotatePage(page.canvas)
				return { ...page, canvas, thumb: thumbnail(canvas) }
			}),
		)

	const remove = (id: number) => setPages((list) => list.filter((page) => page.id !== id))

	const finish = async () => {
		if (!pages.length || busy) return
		setBusy(true)
		setError('')
		try {
			const limit = boot.max_file_size_mb || 5
			const pdf = await pagesToPdf(
				pages.map((page) => page.canvas),
				limit * 1024 * 1024,
			)
			if (!pdf) {
				setError(`The scan is larger than ${limit} MB. Remove a page and try again.`)
				return
			}
			const day = new Date().toISOString().slice(0, 10)
			await onUpload(new File([pdf], `cv-scan-${day}.pdf`, { type: 'application/pdf' }))
		} catch (err) {
			setError(errorMessage(err))
		} finally {
			setBusy(false)
		}
	}

	const footer = (
		<>
			<button type="button" className="btn btn-default" onClick={onClose} disabled={busy}>
				Cancel
			</button>
			<button type="button" className="btn btn-primary" onClick={finish} disabled={!pages.length || busy}>
				{busy && <Spinner />}
				{busy ? 'Uploading...' : pages.length > 1 ? `Use these ${pages.length} pages as my CV` : 'Use as my CV'}
			</button>
		</>
	)

	return (
		<Dialog open title="Scan your CV with the camera" onClose={busy ? () => undefined : onClose} footer={footer} wide>
			<div className="flex flex-col gap-4">
				<p className="text-sm text-ink-2">
					Take a photo of each page of your printed CV, in order: up to {SCAN_MAX_PAGES} pages. They are joined into one PDF and uploaded as your CV, and the text is read from
					the photos.
				</p>
				{replacing && <Notice tone="amber">This replaces your current CV. Applications you already sent keep the CV you used then.</Notice>}

				{camera !== 'off' && (
					<div>
						<div className="relative overflow-hidden rounded-xl bg-[#0f172a]">
							<video ref={video} className="aspect-[4/3] w-full object-contain" playsInline muted />
							{camera === 'starting' && (
								<div className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-white">
									<Spinner /> Starting the camera...
								</div>
							)}
						</div>
						<div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
							<button type="button" className="btn btn-primary" onClick={takePhoto} disabled={camera !== 'on' || full || busy}>
								<Camera className="h-4 w-4" /> Take photo of page {Math.min(pages.length + 1, SCAN_MAX_PAGES)}
							</button>
							<span className="text-xs text-muted">Lay the page flat in good light and hold the camera straight above it, so the page fills the picture.</span>
						</div>
					</div>
				)}
				{camera === 'off' && cameraNote && <Notice tone="blue">{cameraNote}</Notice>}

				<div className="flex flex-wrap items-center gap-x-3 gap-y-2">
					<input ref={picker} type="file" accept="image/*" multiple className="hidden" onChange={addPhotos} />
					<button type="button" className="btn btn-default" onClick={() => picker.current?.click()} disabled={full || busy}>
						<ImagePlus className="h-4 w-4" /> Add photos
					</button>
					<span className="text-xs text-muted">Photos of the pages, taken with your phone or saved on your computer.</span>
				</div>

				{pages.length > 0 && (
					<ol className="grid grid-cols-2 gap-3 sm:grid-cols-4">
						{pages.map((page, i) => (
							<li key={page.id} className="rounded-xl border border-line bg-hover p-2">
								<img src={page.thumb} alt={`Page ${i + 1}`} className="mx-auto max-h-40 rounded border border-line bg-white object-contain" />
								<div className="mt-2 flex items-center justify-between">
									<span className="text-xs font-medium text-ink-2">Page {i + 1}</span>
									<span className="flex gap-1">
										<button type="button" className="rounded p-1 text-muted hover:bg-white" aria-label={`Turn page ${i + 1}`} title="Turn a quarter" onClick={() => rotate(page.id)} disabled={busy}>
											<RotateCw className="h-4 w-4" />
										</button>
										<button type="button" className="rounded p-1 text-muted hover:bg-white" aria-label={`Remove page ${i + 1}`} title="Remove" onClick={() => remove(page.id)} disabled={busy}>
											<Trash2 className="h-4 w-4" />
										</button>
									</span>
								</div>
							</li>
						))}
					</ol>
				)}
				{full && <p className="text-xs text-muted">That is the most pages that are read ({SCAN_MAX_PAGES}). Remove a page to add another.</p>}
				{error && <Notice tone="red">{error}</Notice>}
			</div>
		</Dialog>
	)
}
