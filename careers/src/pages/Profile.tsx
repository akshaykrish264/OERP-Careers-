import { useEffect, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Briefcase, Camera, FileText, FolderLock, GraduationCap, IdCard, Link2, Mail, MapPin, Phone, UserRound } from 'lucide-react'
import { call, errorMessage, uploadFile, useApi, useRefreshAll } from '@/lib/api'
import type { FormOptions, Profile as ProfileData } from '@/lib/types'
import { formatDate, formatMoney, monthYear, relativeDay, todayIso, years } from '@/lib/format'
import { Avatar, Card, CardHeader, EmptyState, ErrorState, KeyValues, Notice, PageHeader, PageSkeleton, StatusPill, Tabs } from '@/components/ui'
import { FileLink, FileSize, ProfileCompletionCard, UploadButton } from '@/components/profile'
import { FieldGrid, fromValues, missingRequired, RowsEditor, SectionCard, toValues, type FieldSpec, type Values } from '@/components/forms'
import { useToast } from '@/components/feedback'

const sixteenYearsAgo = () => {
	const [y, m, d] = todayIso().split('-')
	return `${Number(y) - 16}-${m}-${d}`
}

const PERSONAL: FieldSpec[] = [
	{ key: 'first_name', label: 'First name', required: true },
	{ key: 'last_name', label: 'Last name' },
	{ key: 'phone', label: 'Mobile number', type: 'tel', required: true, placeholder: '+91 98765 43210' },
	{ key: 'gender', label: 'Gender', type: 'select', options: 'genders', required: true },
	{ key: 'date_of_birth', label: 'Date of birth', type: 'date', required: true },
	{ key: 'nationality', label: 'Nationality', type: 'select', options: 'countries' },
	{ key: 'current_city', label: 'Current city', required: true },
	{ key: 'current_country', label: 'Current country', type: 'select', options: 'countries', required: true },
	{ key: 'address', label: 'Current address', type: 'textarea', wide: true },
	{ key: 'linkedin', label: 'LinkedIn profile', type: 'url', placeholder: 'https://www.linkedin.com/in/...' },
	{ key: 'portfolio', label: 'Portfolio or website', type: 'url', placeholder: 'https://' },
]

const PROFESSIONAL: FieldSpec[] = [
	{ key: 'headline', label: 'Headline', wide: true, placeholder: 'e.g. Process Engineer with 6 years in refinery operations' },
	{ key: 'is_fresher', label: 'Fresher', type: 'check', placeholder: 'I am a fresher (no work experience yet)', wide: true },
	{ key: 'current_employer', label: 'Current employer', disabledWhen: 'is_fresher' },
	{ key: 'total_experience', label: 'Total experience (years)', type: 'number', min: 0, max: 60, step: '0.5', hint: 'Leave empty to calculate from your work history.', disabledWhen: 'is_fresher' },
	{ key: 'notice_period_days', label: 'Notice period (days)', type: 'number', min: 0, max: 365 },
	{ key: 'salary_currency', label: 'Salary currency', type: 'select', options: 'currencies' },
	{ key: 'current_salary', label: 'Current salary (per year)', type: 'number', min: 0, step: 'any', disabledWhen: 'is_fresher' },
	{ key: 'expected_salary', label: 'Expected salary (per year)', type: 'number', min: 0, step: 'any' },
	{ key: 'summary', label: 'About me', type: 'textarea', wide: true, placeholder: 'A short summary of your experience and strengths' },
]

const ID: FieldSpec[] = [
	{ key: 'id_type', label: 'ID type', type: 'select', options: 'id_types', required: true },
	{ key: 'id_number', label: 'ID number', required: true },
	{ key: 'id_expiry', label: 'Expiry date', type: 'date', hint: 'If your ID has one (passport, licence).' },
]

const SKILL: FieldSpec[] = [
	{ key: 'skill', label: 'Skill', type: 'skill', required: true, placeholder: 'e.g. Python, HAZOP, SAP MM' },
	{ key: 'level', label: 'Level', type: 'select', options: 'skill_levels' },
	{ key: 'years', label: 'Years', type: 'number', min: 0, max: 60, step: '0.5' },
]

const EXPERIENCE: FieldSpec[] = [
	{ key: 'company', label: 'Company', required: true },
	{ key: 'designation', label: 'Job title' },
	{ key: 'from_date', label: 'From', type: 'date' },
	{ key: 'to_date', label: 'To', type: 'date', disabledWhen: 'currently_working' },
	{ key: 'currently_working', label: 'Current job', type: 'check', placeholder: 'I currently work here' },
	{ key: 'location', label: 'Location' },
	{ key: 'description', label: 'What you did', type: 'textarea', wide: true },
]

const EDUCATION: FieldSpec[] = [
	{ key: 'qualification', label: 'Qualification', required: true, placeholder: 'e.g. B.Tech Chemical Engineering' },
	{ key: 'level', label: 'Level', type: 'select', options: 'education_levels' },
	{ key: 'institution', label: 'Institution' },
	{ key: 'specialisation', label: 'Specialisation' },
	{ key: 'year_of_passing', label: 'Year of passing', type: 'number', min: 1950, max: 2100 },
	{ key: 'score', label: 'Score / grade', placeholder: 'e.g. 8.2 CGPA or 76%' },
]

const TABLE_SPECS: Record<string, FieldSpec[]> = { skills: SKILL, experience: EXPERIENCE, education: EDUCATION }
const SECTION_SPECS: Record<string, FieldSpec[]> = { personal: PERSONAL, professional: PROFESSIONAL, id: ID }

type Tab = 'profile' | 'cv' | 'documents'

export default function Profile() {
	const [params, setParams] = useSearchParams()
	const tab = (params.get('tab') as Tab) || 'profile'
	const editParam = params.get('edit')
	const toast = useToast()
	const refreshAll = useRefreshAll()
	const { data: profile, error, isLoading, mutate } = useApi<ProfileData>('get_profile')
	const { data: options } = useApi<FormOptions>('get_form_options')
	const [editing, setEditing] = useState<string | null>(null)
	const [values, setValues] = useState<Values>({})
	const [rows, setRows] = useState<Values[]>([])

	const startEdit = (section: string, current: ProfileData) => {
		if (TABLE_SPECS[section]) {
			const list = (current[section] as Record<string, unknown>[]) || []
			setRows(list.length ? list.map((r) => toValues(TABLE_SPECS[section], r)) : [toValues(TABLE_SPECS[section], null)])
		} else {
			setValues(toValues(SECTION_SPECS[section], current))
		}
		setEditing(section)
	}

	// deep links from the checklist: /profile?edit=skills, /profile?tab=cv
	useEffect(() => {
		if (!profile || !editParam) return
		startEdit(editParam, profile)
		const next = new URLSearchParams(params)
		next.delete('edit')
		next.delete('tab')
		setParams(next, { replace: true })
		window.setTimeout(() => document.getElementById(`sec-${editParam}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60)
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [editParam, profile])

	if (isLoading && !profile) return <PageSkeleton />
	if (error || !profile) return <ErrorState error={error} onRetry={() => mutate()} />

	const applyUpdate = async (updated: ProfileData) => {
		await mutate({ message: updated }, { revalidate: false })
		refreshAll()
	}

	const saveSection = async (section: string) => {
		const specs = SECTION_SPECS[section]
		const missing = missingRequired(specs, values)
		if (missing.length) throw new Error(`Please fill in: ${missing.join(', ')}`)
		if (section === 'personal' && values.date_of_birth && String(values.date_of_birth) > sixteenYearsAgo()) throw new Error('Check your date of birth: you must be at least 16.')
		const updated = await call<ProfileData>('save_profile', { section, data: fromValues(specs, values) })
		await applyUpdate(updated)
		setEditing(null)
		toast('success', 'Profile saved.')
	}

	const saveRows = async (section: string) => {
		const specs = TABLE_SPECS[section]
		const filled = rows.filter((r) => specs.some((s) => s.type !== 'check' && String(r[s.key] ?? '').trim()))
		const bad = filled.findIndex((r) => missingRequired(specs, r).length)
		if (bad >= 0) throw new Error(`Row ${bad + 1}: fill in ${missingRequired(specs, filled[bad]).join(', ')}.`)
		const updated = await call<ProfileData>('save_profile', { section, data: { rows: filled.map((r) => fromValues(specs, r)) } })
		await applyUpdate(updated)
		setEditing(null)
		toast('success', 'Profile saved.')
	}

	const upload = (kind: 'resume' | 'id_proof' | 'photo', success: string) => async (file: File) => {
		try {
			const updated = await uploadFile<ProfileData>(file, { kind })
			await applyUpdate(updated)
			toast('success', success)
		} catch (err) {
			toast('error', errorMessage(err))
		}
	}

	const sectionProps = (section: string) => ({
		id: `sec-${section}`,
		editing: editing === section,
		onEdit: () => startEdit(section, profile),
		onCancel: () => setEditing(null),
	})

	const photoUrl = profile.photo?.url ? `${profile.photo.url}&inline=1` : null
	const location = [profile.current_city, profile.current_country].filter(Boolean).join(', ')
	const exp = profile.is_fresher ? 'Fresher' : years(profile.years)

	return (
		<>
			<PageHeader title="My profile" subtitle="Your details are sent with every application. Keep them up to date." />

			<div className="mb-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
				<Card className="p-5 sm:p-6">
					<div className="flex flex-col gap-5 sm:flex-row sm:items-center">
						<div className="relative self-start">
							<Avatar name={profile.full_name} src={photoUrl} size="h-24 w-24 text-2xl" />
							<div className="absolute -right-1 -bottom-1">
								<UploadButton
									accept={['jpg', 'jpeg', 'png', 'webp']}
									label="Change photo"
									iconOnly
									icon={<Camera className="h-4 w-4" />}
									className="flex h-9 w-9 items-center justify-center rounded-full border-2 border-white bg-brand text-white hover:bg-brand-dark"
									onPick={upload('photo', 'Photo updated.')}
									onError={(m) => toast('error', m)}
								/>
							</div>
						</div>
						<div className="min-w-0 flex-1">
							<h2 className="text-[22px] font-bold tracking-[-0.01em]">{profile.full_name}</h2>
							<p className="text-[14.5px] text-ink-2">{profile.headline || <span className="text-muted">Add a headline in Professional details</span>}</p>
							<div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[13.5px] text-ink-2">
								<Info icon={<Mail className="h-4 w-4" />}>{profile.email}</Info>
								{profile.phone && <Info icon={<Phone className="h-4 w-4" />}>{profile.phone}</Info>}
								{location && <Info icon={<MapPin className="h-4 w-4" />}>{location}</Info>}
								<Info icon={<Briefcase className="h-4 w-4" />}>{exp}</Info>
								{profile.linkedin && (
									<a href={profile.linkedin} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-link hover:underline">
										<Link2 className="h-4 w-4" /> LinkedIn
									</a>
								)}
							</div>
							{profile.skills.length > 0 && (
								<div className="mt-4 flex flex-wrap gap-1.5">
									{profile.skills.slice(0, 10).map((s) => (
										<span key={s.skill} className="rounded-md bg-brand-soft px-2 py-1 text-[12px] font-semibold text-link">
											{s.skill}
										</span>
									))}
									{profile.skills.length > 10 && <span className="px-1 py-1 text-xs text-muted">+{profile.skills.length - 10}</span>}
								</div>
							)}
						</div>
					</div>
				</Card>

				<ProfileCompletionCard completion={profile.completion} checklist={profile.checklist} />
			</div>

			<Tabs<Tab>
				value={tab}
				onChange={(key) => {
					setEditing(null)
					setParams(key === 'profile' ? {} : { tab: key }, { replace: true })
				}}
				tabs={[
					{ key: 'profile', label: 'Profile', icon: <UserRound className="h-4 w-4" /> },
					{ key: 'cv', label: 'CV & ID', icon: <FileText className="h-4 w-4" /> },
					{
						key: 'documents',
						label: 'Document vault',
						icon: <FolderLock className="h-4 w-4" />,
						badge: profile.documents.length ? <span className="num rounded-full bg-head px-1.5 text-xs text-muted">{profile.documents.length}</span> : undefined,
					},
				]}
			/>

			<div className="mt-5 flex flex-col gap-5">
				{tab === 'profile' && (
					<>
						<SectionCard
							{...sectionProps('personal')}
							title="Personal details"
							onSave={() => saveSection('personal')}
							form={<FieldGrid specs={PERSONAL} values={values} options={options} onChange={(k, v) => setValues((s) => ({ ...s, [k]: v }))} />}
							view={
								<KeyValues
									items={[
										['Full name', profile.full_name],
										['Email', profile.email],
										['Mobile number', profile.phone],
										['Gender', profile.gender],
										['Date of birth', formatDate(profile.date_of_birth)],
										['Nationality', profile.nationality],
										['Location', location],
										['Address', profile.address && <span className="whitespace-pre-line">{profile.address}</span>],
										['LinkedIn', profile.linkedin && <ExtLink href={profile.linkedin} />],
										['Portfolio', profile.portfolio && <ExtLink href={profile.portfolio} />],
									]}
								/>
							}
						/>

						<SectionCard
							{...sectionProps('professional')}
							title="Professional details"
							onSave={() => saveSection('professional')}
							form={<FieldGrid specs={PROFESSIONAL} values={values} options={options} onChange={(k, v) => setValues((s) => ({ ...s, [k]: v }))} />}
							view={
								<KeyValues
									items={[
										['Headline', profile.headline],
										['Experience', exp],
										['Current employer', profile.is_fresher ? 'Fresher' : profile.current_employer],
										['Notice period', profile.notice_period_days != null ? `${profile.notice_period_days} days` : null],
										['Current salary (per year)', profile.current_salary ? formatMoney(profile.current_salary, profile.salary_currency) : null],
										['Expected salary (per year)', profile.expected_salary ? formatMoney(profile.expected_salary, profile.salary_currency) : null],
										['About me', profile.summary && <span className="whitespace-pre-line">{profile.summary}</span>],
									]}
								/>
							}
						/>

						<SectionCard
							{...sectionProps('skills')}
							title="Skills"
							subtitle="Jobs are matched on these skills and on your CV."
							onSave={() => saveRows('skills')}
							form={<RowsEditor specs={SKILL} rows={rows} onChange={setRows} options={options} addLabel="Add skill" grid="sm:grid-cols-[minmax(0,1fr)_170px_110px]" />}
							view={
								profile.skills.length ? (
									<div className="flex flex-wrap gap-2">
										{profile.skills.map((s) => (
											<span key={s.skill} className="chip h-auto py-1.5">
												<span className="font-semibold text-ink">{s.skill}</span>
												{(s.level || s.years) && (
													<span className="text-muted">
														{[s.level, s.years ? `${s.years} yr${s.years === 1 ? '' : 's'}` : null].filter(Boolean).join(' · ')}
													</span>
												)}
											</span>
										))}
									</div>
								) : (
									<Empty text="No skills added yet." />
								)
							}
						/>

						<SectionCard
							{...sectionProps('experience')}
							title="Work experience"
							subtitle={profile.is_fresher ? 'You marked yourself as a fresher. Add internships here if you like.' : undefined}
							onSave={() => saveRows('experience')}
							form={<RowsEditor specs={EXPERIENCE} rows={rows} onChange={setRows} options={options} addLabel="Add a job" />}
							view={
								profile.experience.length ? (
									<ol className="flex flex-col gap-4">
										{profile.experience.map((row, i) => (
											<li key={i} className="flex gap-3.5">
												<span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-link">
													<Briefcase className="h-5 w-5" />
												</span>
												<div className="min-w-0">
													<p className="font-semibold">{row.designation || row.company}</p>
													<p className="text-[13.5px] text-ink-2">{[row.designation ? row.company : null, row.location].filter(Boolean).join(' · ')}</p>
													<p className="text-[12.5px] text-muted">
														{monthYear(row.from_date) || '?'} - {row.currently_working ? 'Present' : monthYear(row.to_date) || '?'}
													</p>
													{row.description && <p className="mt-1 text-[13.5px] whitespace-pre-line text-ink-2">{row.description}</p>}
												</div>
											</li>
										))}
									</ol>
								) : (
									<Empty text={profile.is_fresher ? 'No work experience (fresher).' : 'No work experience added yet. If you are a fresher, tick "I am a fresher" in Professional details.'} />
								)
							}
						/>

						<SectionCard
							{...sectionProps('education')}
							title="Education"
							onSave={() => saveRows('education')}
							form={<RowsEditor specs={EDUCATION} rows={rows} onChange={setRows} options={options} addLabel="Add qualification" />}
							view={
								profile.education.length ? (
									<ol className="flex flex-col gap-4">
										{profile.education.map((row, i) => (
											<li key={i} className="flex gap-3.5">
												<span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-soft text-violet">
													<GraduationCap className="h-5 w-5" />
												</span>
												<div className="min-w-0">
													<p className="font-semibold">{row.qualification}</p>
													<p className="text-[13.5px] text-ink-2">{[row.institution, row.specialisation].filter(Boolean).join(' · ')}</p>
													<p className="text-[12.5px] text-muted">{[row.level, row.year_of_passing, row.score].filter(Boolean).join(' · ')}</p>
												</div>
											</li>
										))}
									</ol>
								) : (
									<Empty text="No education added yet." />
								)
							}
						/>
					</>
				)}

				{tab === 'cv' && (
					<div className="grid gap-5 lg:grid-cols-2">
						<Card className="self-start">
							<CardHeader title="CV / Resume" subtitle="PDF or Word (.docx). The text is read to match you with jobs." />
							<div className="flex flex-col gap-4 p-5">
								{profile.resume ? (
									<div className="flex items-center gap-3 rounded-xl border border-line bg-hover p-3.5">
										<span className="flex h-10 w-10 items-center justify-center rounded-lg bg-bad-soft text-bad">
											<FileText className="h-5 w-5" />
										</span>
										<div className="min-w-0 flex-1">
											<FileLink file={profile.resume} />
											<p className="text-xs text-muted">
												<FileSize file={profile.resume} />
												{profile.resume_updated_on ? ` · Updated ${relativeDay(profile.resume_updated_on)}` : ''}
											</p>
										</div>
									</div>
								) : (
									<Notice tone="amber">Upload your CV. You cannot apply without one.</Notice>
								)}
								<UploadButton accept={['pdf', 'docx']} label={profile.resume ? 'Replace CV' : 'Upload CV'} className="btn btn-primary self-start" onPick={upload('resume', 'CV uploaded.')} onError={(m) => toast('error', m)} />
								<p className="text-xs text-muted">Applications you already sent keep the CV you used then.</p>
							</div>
						</Card>

						<div className="flex flex-col gap-5">
							<SectionCard
								{...sectionProps('id')}
								title="ID details"
								subtitle="Needed to apply. Shown only to HR."
								onSave={() => saveSection('id')}
								form={<FieldGrid specs={ID} values={values} options={options} onChange={(k, v) => setValues((s) => ({ ...s, [k]: v }))} />}
								view={
									<KeyValues
										items={[
											['ID type', profile.id_type],
											['ID number', profile.id_number],
											['Expiry date', formatDate(profile.id_expiry)],
										]}
									/>
								}
							/>
							<Card>
								<CardHeader title="ID proof" subtitle="A scan or photo of the ID above (PDF, JPG or PNG)." />
								<div className="flex flex-col gap-3 p-5">
									{profile.id_proof ? (
										<div className="flex items-center gap-3">
											<IdCard className="h-5 w-5 text-muted" />
											<FileLink file={profile.id_proof} />
											<FileSize file={profile.id_proof} />
										</div>
									) : (
										<Notice tone="amber">No ID proof uploaded yet.</Notice>
									)}
									<UploadButton accept={['pdf', 'jpg', 'jpeg', 'png']} label={profile.id_proof ? 'Replace ID proof' : 'Upload ID proof'} className="btn btn-default self-start" onPick={upload('id_proof', 'ID proof uploaded.')} onError={(m) => toast('error', m)} />
								</div>
							</Card>
						</div>
					</div>
				)}

				{tab === 'documents' && (
					<Card>
						<CardHeader title="Document vault" subtitle="Joining documents you uploaded for an accepted offer, with HR's verification status." />
						{profile.documents.length ? (
							<div className="overflow-x-auto">
								<table className="cr-table">
									<thead>
										<tr>
											<th>Document</th>
											<th>File</th>
											<th>Uploaded</th>
											<th>Status</th>
											<th>HR remarks</th>
										</tr>
									</thead>
									<tbody>
										{profile.documents.map((doc) => (
											<tr key={doc.name}>
												<td className="font-medium">{doc.document_type}</td>
												<td className="max-w-[260px]">{doc.file ? <FileLink file={doc.file} /> : '-'}</td>
												<td className="num text-ink-2">{formatDate(doc.uploaded_on)}</td>
												<td>
													<StatusPill status={doc.status} />
												</td>
												<td className="text-[13px] text-muted">{doc.remarks || '-'}</td>
											</tr>
										))}
									</tbody>
								</table>
							</div>
						) : (
							<EmptyState icon={<FolderLock className="h-6 w-6" />} title="No documents yet" text="After you accept an offer, you upload your joining documents from the offer page. They are kept here." />
						)}
					</Card>
				)}
			</div>
		</>
	)
}

function Info({ icon, children }: { icon: ReactNode; children: ReactNode }) {
	return (
		<span className="inline-flex min-w-0 items-center gap-1.5">
			<span className="text-muted">{icon}</span>
			<span className="truncate">{children}</span>
		</span>
	)
}

function ExtLink({ href }: { href: string }) {
	return /^https?:\/\//.test(href) ? (
		<a href={href} target="_blank" rel="noopener noreferrer" className="text-link hover:underline">
			{href.replace(/^https?:\/\/(www\.)?/, '')}
		</a>
	) : (
		<>{href}</>
	)
}

const Empty = ({ text }: { text: string }) => <p className="text-sm text-muted">{text}</p>
