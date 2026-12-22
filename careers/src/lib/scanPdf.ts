/* Camera scan of a printed CV: the photos of its pages become one PDF in the
   browser, uploaded as the CV like any file. The PDF holds only pictures, so the
   server reads it with OCR (ats.ocr_pdf, Tesseract) as it does a scanned CV. */

/** The server reads at most this many pages with OCR (ats.OCR_MAX_PAGES). */
export const SCAN_MAX_PAGES = 4
/** Longest side of a page picture: about 200 dpi for an A4 page, enough for OCR. */
const LONG_SIDE = 2200
/** The PDF page size follows from the picture at this resolution. */
const PAGE_DPI = 200

/** A page from a camera frame or a photo: grey, contrast stretched, at most LONG_SIDE. */
export function scanPage(source: CanvasImageSource, width: number, height: number): HTMLCanvasElement {
	const scale = Math.min(1, LONG_SIDE / Math.max(width, height))
	const canvas = document.createElement('canvas')
	canvas.width = Math.max(1, Math.round(width * scale))
	canvas.height = Math.max(1, Math.round(height * scale))
	const ctx = canvas.getContext('2d', { willReadFrequently: true })
	if (!ctx) throw new Error('This browser cannot process photos.')
	ctx.drawImage(source, 0, 0, canvas.width, canvas.height)
	enhance(ctx, canvas.width, canvas.height)
	return canvas
}

/** The page turned a quarter clockwise (a photo taken sideways). */
export function rotatePage(page: HTMLCanvasElement): HTMLCanvasElement {
	const canvas = document.createElement('canvas')
	canvas.width = page.height
	canvas.height = page.width
	const ctx = canvas.getContext('2d')
	if (!ctx) return page
	ctx.translate(canvas.width, 0)
	ctx.rotate(Math.PI / 2)
	ctx.drawImage(page, 0, 0)
	return canvas
}

/** A small picture of the page for the list. */
export function thumbnail(page: HTMLCanvasElement, width = 240): string {
	const canvas = document.createElement('canvas')
	canvas.width = width
	canvas.height = Math.max(1, Math.round((page.height * width) / page.width))
	canvas.getContext('2d')?.drawImage(page, 0, 0, canvas.width, canvas.height)
	return canvas.toDataURL('image/jpeg', 0.7)
}

/** Grey, then stretch so the darkest 2% become black and the lightest 2% white:
    text gets darker and the paper whiter, which OCR reads better. */
function enhance(ctx: CanvasRenderingContext2D, width: number, height: number) {
	const image = ctx.getImageData(0, 0, width, height)
	const data = image.data
	const histogram = new Uint32Array(256)
	for (let i = 0; i < data.length; i += 4) {
		const grey = (data[i] * 299 + data[i + 1] * 587 + data[i + 2] * 114) / 1000
		data[i] = grey
		histogram[data[i]]++
	}
	const cut = (data.length / 4) * 0.02
	let low = 0
	let seen = histogram[0]
	while (low < 255 && seen < cut) seen += histogram[++low]
	let high = 255
	seen = histogram[255]
	while (high > 0 && seen < cut) seen += histogram[--high]
	if (high - low < 32) {
		// almost one shade (a blank page, a covered lens): grey only, no stretch
		low = 0
		high = 255
	}
	const range = high - low
	for (let i = 0; i < data.length; i += 4) {
		const value = ((data[i] - low) * 255) / range
		data[i] = data[i + 1] = data[i + 2] = value
	}
	ctx.putImageData(image, 0, 0)
}

function jpeg(page: HTMLCanvasElement, quality: number): Promise<Uint8Array<ArrayBuffer>> {
	return new Promise((resolve, reject) =>
		page.toBlob(
			(blob) => (blob ? blob.arrayBuffer().then((buffer) => resolve(new Uint8Array(buffer)), reject) : reject(new Error('The photo could not be saved.'))),
			'image/jpeg',
			quality,
		),
	)
}

/** The pages as one PDF no larger than maxBytes (lower JPEG quality if needed);
    null when even the lowest quality is too large. */
export async function pagesToPdf(pages: HTMLCanvasElement[], maxBytes: number): Promise<Blob | null> {
	for (const quality of [0.85, 0.7, 0.55, 0.4]) {
		const images = await Promise.all(pages.map(async (page) => ({ bytes: await jpeg(page, quality), width: page.width, height: page.height })))
		const pdf = imagesToPdf(images)
		if (pdf.size <= maxBytes) return pdf
	}
	return null
}

export type PdfImage = { bytes: Uint8Array<ArrayBuffer>; width: number; height: number }

/** A minimal PDF 1.4: one page per JPEG, the picture filling the page. */
export function imagesToPdf(images: PdfImage[]): Blob {
	const encoder = new TextEncoder()
	const parts: Uint8Array<ArrayBuffer>[] = []
	const offsets: number[] = []
	let length = 0
	const push = (part: string | Uint8Array<ArrayBuffer>) => {
		const bytes = typeof part === 'string' ? encoder.encode(part) : part
		parts.push(bytes)
		length += bytes.length
	}
	const object = (id: number, ...body: (string | Uint8Array<ArrayBuffer>)[]) => {
		offsets[id] = length
		push(`${id} 0 obj\n`)
		body.forEach(push)
		push('\nendobj\n')
	}

	push('%PDF-1.4\n')
	push(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a])) // binary marker
	// 1 catalog, 2 page tree, then per page: page, its content, its picture
	const ids = images.map((_, i) => ({ page: 3 + i * 3, content: 4 + i * 3, image: 5 + i * 3 }))
	object(1, '<< /Type /Catalog /Pages 2 0 R >>')
	object(2, `<< /Type /Pages /Kids [${ids.map((id) => `${id.page} 0 R`).join(' ')}] /Count ${images.length} >>`)
	images.forEach((image, i) => {
		const w = ((image.width * 72) / PAGE_DPI).toFixed(2)
		const h = ((image.height * 72) / PAGE_DPI).toFixed(2)
		const draw = `q ${w} 0 0 ${h} 0 0 cm /Im0 Do Q`
		object(
			ids[i].page,
			`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Resources << /XObject << /Im0 ${ids[i].image} 0 R >> >> /Contents ${ids[i].content} 0 R >>`,
		)
		object(ids[i].content, `<< /Length ${draw.length} >>\nstream\n${draw}\nendstream`)
		object(
			ids[i].image,
			`<< /Type /XObject /Subtype /Image /Width ${image.width} /Height ${image.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${image.bytes.length} >>\nstream\n`,
			image.bytes,
			'\nendstream',
		)
	})

	const count = 2 + images.length * 3
	const xref = length
	push(`xref\n0 ${count + 1}\n0000000000 65535 f \n`)
	for (let id = 1; id <= count; id++) push(`${String(offsets[id]).padStart(10, '0')} 00000 n \n`)
	push(`trailer\n<< /Size ${count + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`)
	return new Blob(parts, { type: 'application/pdf' })
}
