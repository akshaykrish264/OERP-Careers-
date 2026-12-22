import { useEffect, useState, type ReactNode } from 'react'
import { Check } from 'lucide-react'
import { call, errorMessage } from '@/lib/api'
import type { CvDraft, FormOptions, Profile } from '@/lib/types'
import { formatDate } from '@/lib/format'
import { CV_PERSONAL, CV_PROFESSIONAL, EDUCATION, EXPERIENCE, sixteenYearsAgo } from '@/lib/profileFields'
import { Dialog } from './feedback'
import { Field, Notice, Spinner } from './ui'
import { fromValues, Input, missingRequired, RowsEditor, toValues, type FieldSpec, type Values } from './forms'

/* After a CV upload: what oerp_careers.api.parse_cv read from the CV, to check,
   correct and untick before apply_cv_draft adds it to the profile. Empty profile
   fields are ticked, filled ones are not; rows are added, never replaced. */

type Phase = { state: 'reading' } | { state: 'failed'; message: string } | { state: 'ready'; draft: CvDraft }
type FieldPick = { value: string; use: boolean }
type SkillPick = { skill: string; use: boolean }

const norm = (value: unknown) => String(value ?? '').trim().toLowerCase().replace(/\s+/g, ' ')
const skillKey = (value: unknown) => String(value ?? '').toLowerCase().replace(/[^a-z0-9+#]/g, '')
const jobKey = (row: { company?: unknown; from_date?: unknown }) => `${norm(row.company)}|${String(row.from_date ?? '').slice(0, 7)}`
const degreeKey = (row: { qualification?: unknown }) => norm(row.qualification).replace(/[^a-z0-9]/g, '')

/** What the profile has now, short, for the hint under a field. */
function shown(spec: FieldSpec, value: unknown) {
	const text = String(value ?? '').trim()
	const out = spec.type === 'date' ? formatDate(text) || text : text
	return out.length > 80 ? `${out.slice(0, 80)}...` : out
}

function filledRows(specs: FieldSpec[], rows: Values[], label: string) {
	const filled = rows.filter((r) => specs.some((s) => s.type !== 'check' && String(r[s.key] ?? '').trim()))
	const bad = filled.findIndex((r) => missingRequired(specs, r).length)
	if (bad >= 0) throw new Error(`${label}, row ${bad + 1}: fill in ${missingRequired(specs, filled[bad]).join(', ')}.`)
	return filled.map((r) => fromValues(specs, r))
}

export function CvPreview({
	profile,
	options,
	onClose,
	onSaved,
}: {
	profile: Profile
	options?: FormOptions
	onClose: () => void
	onSaved: (updated: Profile) => Promise<void>
}) {
	const [phase, setPhase] = useState<Phase>({ state: 'reading' })
	const [fields, setFields] = useState<Record<string, FieldPick>>({})
	const [skills, setSkills] = useState<SkillPick[]>([])
	const [jobs, setJobs] = useState<Values[]>([])
	const [degrees, setDegrees] = useState<Values[]>([])
	const [useJobs, setUseJobs] = useState(false)
	const [useDegrees, setUseDegrees] = useState(false)
	const [busy, setBusy] = useState(false)
	const [problem, setProblem] = useState('')

	useEffect(() => {
		let live = true
		call<CvDraft>('parse_cv').then(
			(draft) => {
				if (!live) return
				const picks: Record<string, FieldPick> = {}
				for (const spec of [...CV_PERSONAL, ...CV_PROFESSIONAL]) {
					const found = draft.personal?.[spec.key] ?? draft.professional?.[spec.key]
					if (!found || norm(found) === norm(profile[spec.key])) continue // nothing new
					picks[spec.key] = { value: String(found), use: !String(profile[spec.key] ?? '').trim() }
				}
				const haveSkills = new Set(profile.skills.map((s) => skillKey(s.skill)))
				const haveJobs = new Set(profile.experience.map(jobKey))
				const haveDegrees = new Set(profile.education.map(degreeKey))
				setFields(picks)
				setSkills((draft.skills || []).filter((s) => !haveSkills.has(skillKey(s.skill))).map((s) => ({ skill: s.skill, use: true })))
				setJobs((draft.experience || []).filter((r) => !haveJobs.has(jobKey(r))).map((r) => toValues(EXPERIENCE, r as Record<string, unknown>)))
				setDegrees((draft.education || []).filter((r) => !haveDegrees.has(degreeKey(r))).map((r) => toValues(EDUCATION, r as Record<string, unknown>)))
				// rows go in by themselves only when the profile has none yet
				setUseJobs(!profile.experience.length)
				setUseDegrees(!profile.education.length)
				setPhase({ state: 'ready', draft })
			},
			(err) => live && setPhase({ state: 'failed', message: errorMessage(err) }),
		)
		return () => {
			live = false
		}
		// read once per preview: the profile page opens a new preview (key) for a new CV
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [])

	const fieldSpecs = [...CV_PERSONAL, ...CV_PROFESSIONAL].filter((spec) => fields[spec.key])
	const found = fieldSpecs.length + skills.length + jobs.length + degrees.length
	const chosen =
		Object.values(fields).filter((pick) => pick.use).length + skills.filter((s) => s.use).length + (useJobs ? jobs.length : 0) + (useDegrees ? degrees.length : 0)
	const setField = (key: string, patch: Partial<FieldPick>) => setFields((all) => ({ ...all, [key]: { ...all[key], ...patch } }))

	const save = async () => {
		setProblem('')
		try {
			const pick = (specs: FieldSpec[]) =>
				Object.fromEntries(specs.filter((s) => fields[s.key]?.use && fields[s.key].value.trim()).map((s) => [s.key, fields[s.key].value.trim()]))
			const personal = pick(CV_PERSONAL)
			if (personal.date_of_birth && personal.date_of_birth > sixteenYearsAgo()) throw new Error('Check the date of birth: you must be at least 16.')
			const data = {
				personal,
				professional: pick(CV_PROFESSIONAL),
				skills: skills.filter((s) => s.use).map((s) => ({ skill: s.skill })),
				experience: useJobs ? filledRows(EXPERIENCE, jobs, 'Work experience') : [],
				education: useDegrees ? filledRows(EDUCATION, degrees, 'Education') : [],
			}
			setBusy(true)
			await onSaved(await call<Profile>('apply_cv_draft', { data }))
		} catch (err) {
			setProblem(err instanceof Error ? err.message : errorMessage(err))
			setBusy(false)
		}
	}

	const ready = phase.state === 'ready' && phase.draft.readable && found > 0
	const footer = ready ? (
		<>
			<button type="button" className="btn btn-default" disabled={busy} onClick={onClose}>
				Skip
			</button>
			<button type="button" className="btn btn-primary" disabled={busy || !chosen} onClick={save}>
				{busy && <Spinner />}
				Save to my profile
			</button>
		</>
	) : (
		<button type="button" className="btn btn-default" onClick={onClose}>
			Close
		</button>
	)

	return (
		<Dialog open title="Check the details from your CV" onClose={busy ? () => undefined : onClose} footer={footer} wide="xl">
			{phase.state === 'reading' && (
				<div className="flex flex-col items-center gap-3 py-12 text-center">
					<Spinner className="h-6 w-6 text-link" />
					<p className="font-medium">Reading your CV...</p>
					<p className="text-sm text-muted">This takes a few seconds.</p>
				</div>
			)}

			{phase.state === 'failed' && <Notice tone="red">{phase.message}</Notice>}

			{phase.state === 'ready' && !phase.draft.readable && (
				<Notice tone="amber" title="We could not read the text in this CV">
					It may be a scanned image. Fill in your profile by hand, or upload the CV as a PDF or Word file saved from your CV document.
				</Notice>
			)}

			{phase.state === 'ready' && phase.draft.readable && !found && (
				<Notice tone="blue" title="Nothing new found">
					We did not find details in this CV that are not already in your profile.
				</Notice>
			)}

			{ready && (
				<div className="flex flex-col gap-6">
					<p className="text-[13.5px] text-ink-2">
						We read these details from your CV. Correct anything that is wrong and untick what you do not want. Nothing is saved until you press <b>Save to my profile</b>.
					</p>
					{problem && <Notice tone="red">{problem}</Notice>}

					{fieldSpecs.length > 0 && (
						<Section title="Your details">
							<div className="grid gap-4 sm:grid-cols-2">
								{fieldSpecs.map((spec) => {
									const pick = fields[spec.key]
									const now = shown(spec, profile[spec.key])
									return (
										<div key={spec.key} className={`flex items-start gap-2.5 ${spec.wide || spec.type === 'textarea' ? 'sm:col-span-2' : ''}`}>
											<input
												type="checkbox"
												className="mt-1 h-4 w-4 shrink-0 accent-[#2563eb]"
												checked={pick.use}
												aria-label={`Use ${spec.label} from the CV`}
												onChange={(e) => setField(spec.key, { use: e.target.checked })}
											/>
											<Field label={spec.label} hint={now ? `In your profile now: ${now}` : undefined} className={`min-w-0 flex-1 ${pick.use ? '' : 'opacity-60'}`}>
												<Input spec={spec} value={pick.value} options={options} onChange={(v) => setField(spec.key, { value: String(v), use: true })} />
											</Field>
										</div>
									)
								})}
							</div>
						</Section>
					)}

					{skills.length > 0 && (
						<Section title="Skills" note="Click a skill to leave it out. Skills already in your profile are not shown.">
							<div className="flex flex-wrap gap-2">
								{skills.map((s, i) => (
									<button
										key={s.skill}
										type="button"
										aria-pressed={s.use}
										onClick={() => setSkills((list) => list.map((x, j) => (j === i ? { ...x, use: !x.use } : x)))}
										className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[13px] font-medium ${
											s.use ? 'border-brand-line bg-brand-soft text-link' : 'border-line text-muted line-through'
										}`}
									>
										{s.use && <Check className="h-3.5 w-3.5" />}
										{s.skill}
									</button>
								))}
							</div>
						</Section>
					)}

					{jobs.length > 0 && (
						<RowsSection title="Work experience" label="Add these jobs to my profile" have={profile.experience.length} checked={useJobs} onCheck={setUseJobs}>
							<RowsEditor specs={EXPERIENCE} rows={jobs} onChange={setJobs} options={options} addLabel="Add a job" />
						</RowsSection>
					)}

					{degrees.length > 0 && (
						<RowsSection title="Education" label="Add these qualifications to my profile" have={profile.education.length} checked={useDegrees} onCheck={setUseDegrees}>
							<RowsEditor specs={EDUCATION} rows={degrees} onChange={setDegrees} options={options} addLabel="Add qualification" />
						</RowsSection>
					)}
				</div>
			)}
		</Dialog>
	)
}

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
	return (
		<section className="border-t border-line-soft pt-5 first:border-0 first:pt-0">
			<h3 className="text-sm font-semibold text-ink">{title}</h3>
			{note && <p className="mt-0.5 text-xs text-muted">{note}</p>}
			<div className="mt-3">{children}</div>
		</section>
	)
}

function RowsSection({
	title,
	label,
	have,
	checked,
	onCheck,
	children,
}: {
	title: string
	label: string
	have: number
	checked: boolean
	onCheck: (value: boolean) => void
	children: ReactNode
}) {
	return (
		<Section title={title} note={have ? `Your profile already has ${have}. These are added to them; nothing is replaced.` : undefined}>
			<label className="mb-3 flex items-center gap-2.5 text-sm font-medium text-ink-2">
				<input type="checkbox" className="h-4 w-4 accent-[#2563eb]" checked={checked} onChange={(e) => onCheck(e.target.checked)} />
				{label}
			</label>
			{checked && children}
		</Section>
	)
}
