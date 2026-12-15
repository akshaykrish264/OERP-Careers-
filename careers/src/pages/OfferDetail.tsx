import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CheckCircle2, Download, ExternalLink, FileCheck2, SearchX, Trash2, XCircle } from 'lucide-react'
import { call, errorMessage, isNotFound, uploadFile, useApi, useRefreshAll } from '@/lib/api'
import type { FormOptions, Offer, RequiredDocument } from '@/lib/types'
import { formatDate, formatMoney } from '@/lib/format'
import { Card, CardHeader, EmptyState, ErrorState, Field, Notice, PageHeader, PageSkeleton, Spinner, StatusPill } from '@/components/ui'
import { FileLink, UploadButton } from '@/components/profile'
import { Dialog, useToast } from '@/components/feedback'
import { offerNote } from './Offers'

const JOINING: { key: string; label: string; type?: 'textarea' | 'select'; options?: keyof FormOptions; hint?: string; wide?: boolean }[] = [
	{ key: 'permanent_address', label: 'Permanent address', type: 'textarea', wide: true },
	{ key: 'marital_status', label: 'Marital status', type: 'select', options: 'marital_status' },
	{ key: 'blood_group', label: 'Blood group', type: 'select', options: 'blood_groups' },
	{ key: 'emergency_contact_name', label: 'Emergency contact name' },
	{ key: 'emergency_contact_phone', label: 'Emergency contact phone' },
	{ key: 'emergency_contact_relation', label: 'Relation to you', hint: 'For example: father, spouse' },
	{ key: 'pan_number', label: 'PAN number', hint: 'India only' },
	{ key: 'bank_name', label: 'Bank name' },
	{ key: 'bank_account_no', label: 'Bank account number' },
	{ key: 'ifsc_code', label: 'IFSC code', hint: 'India only' },
	{ key: 'iban', label: 'IBAN', hint: 'Outside India' },
]
const DOC_TYPES = ['pdf', 'jpg', 'jpeg', 'png', 'doc', 'docx']

function DocumentRow({ doc, offer, editable, onChanged }: { doc: RequiredDocument; offer: string; editable: boolean; onChanged: () => void }) {
	const toast = useToast()
	const [removing, setRemoving] = useState(false)
	const up = doc.uploaded
	const remove = async () => {
		if (!up) return
		setRemoving(true)
		try {
			await call('remove_document', { row: up.name })
			onChanged()
		} catch (err) {
			toast('error', errorMessage(err))
		}
		setRemoving(false)
	}
	return (
		<li className="flex flex-wrap items-center gap-3 px-5 py-3.5">
			{up?.file ? <FileCheck2 className="h-5 w-5 shrink-0 text-ok" /> : <span className="h-5 w-5 shrink-0 rounded-full border-2 border-dashed border-[#cbd5e1]" aria-hidden="true" />}
			<div className="min-w-0 flex-1">
				<p className="text-sm font-semibold">
					{doc.document_type}
					{doc.mandatory ? <span className="ml-1 text-bad">*</span> : <span className="ml-1.5 text-xs font-normal text-muted">(optional)</span>}
				</p>
				{doc.description && <p className="text-[12.5px] text-muted">{doc.description}</p>}
				{up?.file && (
					<div className="mt-1 flex flex-wrap items-center gap-2">
						<FileLink file={up.file} />
						<StatusPill status={up.status} />
					</div>
				)}
				{up?.remarks && <p className="mt-1 text-[12.5px] text-bad">HR: {up.remarks}</p>}
			</div>
			{editable && (
				<div className="flex gap-2">
					<UploadButton
						accept={DOC_TYPES}
						label={up?.file ? 'Replace' : 'Upload'}
						onError={(message) => toast('error', message)}
						onPick={async (file) => {
							try {
								await uploadFile(file, { kind: 'document', document_type: doc.document_type, job_offer: offer })
								toast('success', `${doc.document_type} uploaded.`)
								onChanged()
							} catch (err) {
								toast('error', errorMessage(err))
							}
						}}
					/>
					{up?.file && (
						<button className="btn btn-ghost btn-sm text-bad" aria-label={`Remove ${doc.document_type}`} disabled={removing} onClick={remove}>
							{removing ? <Spinner /> : <Trash2 className="h-4 w-4" />}
						</button>
					)}
				</div>
			)}
		</li>
	)
}

export default function OfferDetail() {
	const { name = '' } = useParams()
	const toast = useToast()
	const refreshAll = useRefreshAll()
	const { data: offer, error, isLoading, mutate } = useApi<Offer>('get_offer', { name })
	const { data: options } = useApi<FormOptions>('get_form_options', undefined, !!offer?.needs_joining)
	const [action, setAction] = useState<'accept' | 'reject' | null>(null)
	const [remarks, setRemarks] = useState('')
	const [agree, setAgree] = useState(false)
	const [busy, setBusy] = useState(false)
	const [problem, setProblem] = useState('')
	// what the candidate typed, over the saved profile values (kept across refetches after uploads)
	const [edits, setEdits] = useState<Record<string, string>>({})
	const [confirmSubmit, setConfirmSubmit] = useState(false)
	const joining: Record<string, string> = {
		...Object.fromEntries(Object.entries(offer?.joining || {}).map(([k, v]) => [k, v == null ? '' : String(v)])),
		...edits,
	}
	const setJoining = (key: string, value: string) => setEdits((e) => ({ ...e, [key]: value }))

	if (isLoading && !offer) return <PageSkeleton />
	if (isNotFound(error)) {
		return (
			<Card>
				<EmptyState icon={<SearchX className="h-6 w-6" />} title="Offer not found" action={<Link to="/offers" className="btn btn-default">My offers</Link>} />
			</Card>
		)
	}
	if (error || !offer) return <ErrorState error={error} onRetry={() => mutate()} />

	const note = offerNote(offer)
	const required = offer.required_joining || []
	const docs = offer.required_documents || []
	const missingFields = JOINING.filter((f) => required.includes(f.key) && !(joining[f.key] || '').trim()).map((f) => f.label)
	const missingDocs = docs.filter((d) => d.mandatory && !d.uploaded?.file).map((d) => d.document_type)

	const respond = async () => {
		if (!action) return
		if (action === 'accept' && !agree) return setProblem('Please confirm that you accept the terms of the offer.')
		setBusy(true)
		setProblem('')
		try {
			const updated = await call<Offer>('respond_offer', { name: offer.name, action, remarks: remarks.trim() || null })
			await mutate({ message: updated }, { revalidate: false })
			toast('success', action === 'accept' ? 'Congratulations! You accepted the offer. Next, submit your joining details.' : 'You declined the offer. HR has been told.')
			setAction(null)
			refreshAll()
		} catch (err) {
			setProblem(errorMessage(err))
		}
		setBusy(false)
	}

	const submitJoining = async () => {
		setBusy(true)
		try {
			const updated = await call<Offer>('submit_joining', { name: offer.name, details: joining })
			await mutate({ message: updated }, { revalidate: false })
			toast('success', 'Joining details submitted. Welcome aboard!')
			setConfirmSubmit(false)
			refreshAll()
		} catch (err) {
			toast('error', errorMessage(err))
			setConfirmSubmit(false)
		}
		setBusy(false)
	}

	const facts: [string, string | null][] = [
		['Position', offer.job_title],
		['Designation', offer.designation !== offer.job_title ? offer.designation : null],
		['Department', offer.department],
		['Work location', offer.branch],
		['Employment type', offer.employment_type],
		['Annual CTC', offer.ctc ? formatMoney(offer.ctc, offer.currency) : null],
		['Date of joining', formatDate(offer.joining_date) || null],
		['Offer date', formatDate(offer.offer_date) || null],
		['Respond by', formatDate(offer.valid_till) || null],
	]

	return (
		<>
			<PageHeader
				back={{ to: '/offers', label: 'My offers' }}
				title={`Offer: ${offer.job_title}`}
				subtitle={offer.company}
				actions={
					<>
						<a className="btn btn-default" href={offer.pdf_url} target="_blank" rel="noopener noreferrer">
							<ExternalLink className="h-4 w-4" /> Open PDF
						</a>
						<a className="btn btn-default" href={`${offer.pdf_url}&download=1`}>
							<Download className="h-4 w-4" /> Download PDF
						</a>
					</>
				}
			/>

			{offer.can_respond && (
				<div className="mb-5 flex flex-wrap items-center gap-4 rounded-[14px] border border-[#bfd3fb] bg-[#f1f6ff] px-5 py-4">
					<div className="min-w-0 flex-1">
						<p className="font-semibold text-[#1e3a8a]">Please read the letter and respond</p>
						{note && <p className="text-sm text-[#1e3a8a]/80">{note.text}</p>}
					</div>
					<button className="btn btn-danger" onClick={() => (setAction('reject'), setRemarks(''), setProblem(''))}>
						<XCircle className="h-4 w-4" /> Decline
					</button>
					<button className="btn btn-success" onClick={() => (setAction('accept'), setRemarks(''), setAgree(false), setProblem(''))}>
						<CheckCircle2 className="h-4 w-4" /> Accept offer
					</button>
				</div>
			)}
			{!offer.can_respond && note && (
				<div className="mb-5">
					<Notice tone={offer.expired || offer.needs_joining ? 'amber' : offer.status === 'Accepted' ? 'green' : 'blue'}>{note.text}</Notice>
				</div>
			)}

			<div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
				<div className="flex min-w-0 flex-col gap-5">
					{offer.needs_joining && (
						<Card>
							<CardHeader title="Joining details" subtitle="HR uses these to set up your employee record. Fields marked * are required." />
							<div className="grid gap-4 p-5 sm:grid-cols-2">
								{JOINING.map((field) => {
									const value = joining[field.key] || ''
									const set = (v: string) => setJoining(field.key, v)
									return (
										<Field key={field.key} label={field.label} required={required.includes(field.key)} hint={field.hint} className={field.wide ? 'sm:col-span-2' : ''}>
											{field.type === 'textarea' ? (
												<textarea className="input" rows={3} value={value} onChange={(e) => set(e.target.value)} maxLength={500} />
											) : field.type === 'select' ? (
												<select className="input" value={value} onChange={(e) => set(e.target.value)}>
													<option value="">Select</option>
													{(options?.[field.options!] || []).map((o) => (
														<option key={o}>{o}</option>
													))}
												</select>
											) : (
												<input className="input" value={value} onChange={(e) => set(e.target.value)} maxLength={140} />
											)}
										</Field>
									)
								})}
							</div>
						</Card>
					)}

					{(offer.needs_joining || offer.documents_submitted > 0) && docs.length > 0 && (
						<Card>
							<CardHeader
								title="Joining documents"
								subtitle={offer.needs_joining ? 'Upload a clear scan or photo of each document (PDF, JPG, PNG or Word).' : 'Documents you submitted. HR verifies each one.'}
							/>
							<ul className="divide-y divide-line-soft">
								{docs.map((doc) => (
									<DocumentRow key={doc.document_type} doc={doc} offer={offer.name} editable={offer.needs_joining} onChanged={() => mutate()} />
								))}
							</ul>
						</Card>
					)}

					{offer.needs_joining && (
						<Card className="p-5">
							{missingFields.length || missingDocs.length ? (
								<Notice tone="amber" title="Before you submit">
									{missingFields.length ? <p>Fill in: {missingFields.join(', ')}.</p> : null}
									{missingDocs.length ? <p>Upload: {missingDocs.join(', ')}.</p> : null}
								</Notice>
							) : (
								<Notice tone="green">Everything needed is filled in. Submit to send your joining details to HR.</Notice>
							)}
							<button className="btn btn-success mt-4 h-11 px-6" disabled={!!missingFields.length || !!missingDocs.length || busy} onClick={() => setConfirmSubmit(true)}>
								Submit joining details
							</button>
						</Card>
					)}

					<div>
						<p className="eyebrow mb-2">Offer letter</p>
						{offer.letter_html ? (
							<div className="letter-sheet" dangerouslySetInnerHTML={{ __html: offer.letter_html }} />
						) : (
							<Card className="p-5 text-sm text-muted">The letter could not be shown here. Use Open PDF above.</Card>
						)}
					</div>
				</div>

				<div className="flex flex-col gap-5 xl:sticky xl:top-24 xl:self-start">
					<Card>
						<CardHeader title="Offer summary" action={<StatusPill status={offer.expired ? 'Cancelled' : offer.status} label={offer.expired ? 'Expired' : undefined} />} />
						<dl className="flex flex-col divide-y divide-line-soft">
							{facts
								.filter(([, v]) => v)
								.map(([key, value]) => (
									<div key={key} className="flex items-center justify-between gap-3 px-5 py-2.5 text-sm">
										<dt className="text-muted">{key}</dt>
										<dd className="num text-right font-medium">{value}</dd>
									</div>
								))}
						</dl>
					</Card>
					{!!offer.terms?.length && (
						<Card>
							<CardHeader title="Offer terms" />
							<dl className="flex flex-col divide-y divide-line-soft">
								{offer.terms.map((term) => (
									<div key={term.term} className="px-5 py-2.5 text-sm">
										<dt className="text-muted">{term.term}</dt>
										<dd className="mt-0.5 font-medium whitespace-pre-line">{term.value}</dd>
									</div>
								))}
							</dl>
						</Card>
					)}
					{offer.remarks && (
						<Card className="p-5 text-sm">
							<p className="eyebrow mb-1">Your note to HR</p>
							<p className="whitespace-pre-line text-ink-2">{offer.remarks}</p>
						</Card>
					)}
				</div>
			</div>

			<Dialog
				open={!!action}
				title={action === 'accept' ? 'Accept this offer' : 'Decline this offer'}
				onClose={() => setAction(null)}
				footer={
					<>
						<button className="btn btn-default" onClick={() => setAction(null)}>
							Cancel
						</button>
						<button className={`btn ${action === 'accept' ? 'btn-success' : 'btn-danger'}`} disabled={busy} onClick={respond}>
							{busy && <Spinner />}
							{action === 'accept' ? 'Accept offer' : 'Decline offer'}
						</button>
					</>
				}
			>
				<div className="flex flex-col gap-4">
					<p className="text-sm text-ink-2">
						{action === 'accept'
							? `You are accepting the offer for ${offer.job_title} at ${offer.company}. After this you will be asked for joining details and documents.`
							: 'HR will be told that you declined. This cannot be undone from the portal; contact HR if you change your mind.'}
					</p>
					{problem && <Notice tone="red">{problem}</Notice>}
					<Field label={action === 'accept' ? 'Message to HR (optional)' : 'Reason (optional, helps HR)'}>
						<textarea className="input" rows={3} maxLength={1000} value={remarks} onChange={(e) => setRemarks(e.target.value)} />
					</Field>
					{action === 'accept' && (
						<label className="flex items-start gap-2.5 text-[13.5px] text-ink-2">
							<input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#16a34a]" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
							<span>I have read the offer letter and accept its terms.</span>
						</label>
					)}
				</div>
			</Dialog>

			<Dialog
				open={confirmSubmit}
				title="Submit joining details"
				onClose={() => setConfirmSubmit(false)}
				footer={
					<>
						<button className="btn btn-default" onClick={() => setConfirmSubmit(false)}>
							Go back
						</button>
						<button className="btn btn-success" disabled={busy} onClick={submitJoining}>
							{busy && <Spinner />}
							Submit
						</button>
					</>
				}
			>
				<p className="text-sm text-ink-2">After you submit, the details and documents go to HR and can no longer be changed here. Check them once more before you continue.</p>
			</Dialog>
		</>
	)
}
