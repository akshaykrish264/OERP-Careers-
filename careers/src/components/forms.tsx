import { useState, type ReactNode } from 'react'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import type { FormOptions } from '@/lib/types'
import { errorMessage } from '@/lib/api'
import { CardHeader, Field, Notice, Spinner } from './ui'

/* Small spec-driven forms for the profile and joining sections. */

export interface FieldSpec {
	key: string
	label: string
	type?: 'text' | 'email' | 'tel' | 'url' | 'date' | 'number' | 'select' | 'textarea' | 'check' | 'skill'
	options?: keyof FormOptions | string[]
	required?: boolean
	hint?: string
	wide?: boolean
	min?: string | number
	max?: string | number
	step?: string
	placeholder?: string
	disabledWhen?: string
}

export type Values = Record<string, string | number | null>

export function optionList(spec: FieldSpec, options?: FormOptions): string[] {
	if (Array.isArray(spec.options)) return spec.options
	return spec.options && options ? options[spec.options] || [] : []
}

/** Form values from a record: null -> "" so inputs stay controlled. */
export function toValues(specs: FieldSpec[], record: Record<string, unknown> | null | undefined): Values {
	return Object.fromEntries(specs.map((s) => [s.key, s.type === 'check' ? (record?.[s.key] ? 1 : 0) : record?.[s.key] == null ? '' : String(record[s.key])]))
}

/** Values for the API: "" -> null, numbers as numbers. */
export function fromValues(specs: FieldSpec[], values: Values): Values {
	return Object.fromEntries(
		specs.map((s) => {
			const raw = values[s.key]
			if (s.type === 'check') return [s.key, raw ? 1 : 0]
			const text = raw == null ? '' : String(raw).trim()
			if (!text) return [s.key, null]
			return [s.key, s.type === 'number' ? Number(text) : text]
		}),
	)
}

export function missingRequired(specs: FieldSpec[], values: Values): string[] {
	return specs.filter((s) => s.required && !(s.disabledWhen && values[s.disabledWhen]) && !String(values[s.key] ?? '').trim()).map((s) => s.label)
}

export function Input({ spec, value, onChange, options, disabled }: { spec: FieldSpec; value: string | number | null; onChange: (v: string | number) => void; options?: FormOptions; disabled?: boolean }) {
	const text = value == null ? '' : String(value)
	if (spec.type === 'check') {
		return (
			<label className="flex h-10 items-center gap-2.5 text-sm text-ink-2">
				<input type="checkbox" className="h-4 w-4 accent-[#2563eb]" checked={!!value} onChange={(e) => onChange(e.target.checked ? 1 : 0)} disabled={disabled} />
				{spec.placeholder || spec.label}
			</label>
		)
	}
	if (spec.type === 'select') {
		return (
			<select className="input" value={text} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
				<option value="">Select</option>
				{optionList(spec, options).map((o) => (
					<option key={o} value={o}>
						{o}
					</option>
				))}
			</select>
		)
	}
	if (spec.type === 'textarea') {
		return <textarea className="input" rows={3} value={text} onChange={(e) => onChange(e.target.value)} disabled={disabled} maxLength={2000} placeholder={spec.placeholder} />
	}
	if (spec.type === 'skill') {
		return (
			<>
				<input className="input" list="cr-skill-list" value={text} onChange={(e) => onChange(e.target.value)} disabled={disabled} maxLength={140} placeholder={spec.placeholder} />
				<datalist id="cr-skill-list">
					{(options?.skills || []).map((s) => (
						<option key={s} value={s} />
					))}
				</datalist>
			</>
		)
	}
	return (
		<input
			className={`input ${spec.type === 'number' ? 'num' : ''}`}
			type={spec.type || 'text'}
			value={text}
			min={spec.min}
			max={spec.max}
			step={spec.step}
			placeholder={spec.placeholder}
			onChange={(e) => onChange(e.target.value)}
			disabled={disabled}
			maxLength={spec.type === 'number' || spec.type === 'date' ? undefined : 240}
		/>
	)
}

export function FieldGrid({ specs, values, onChange, options }: { specs: FieldSpec[]; values: Values; onChange: (key: string, v: string | number) => void; options?: FormOptions }) {
	return (
		<div className="grid gap-4 sm:grid-cols-2">
			{specs.map((spec) =>
				spec.type === 'check' ? (
					<div key={spec.key} className={spec.wide ? 'sm:col-span-2' : ''}>
						<Input spec={spec} value={values[spec.key]} onChange={(v) => onChange(spec.key, v)} options={options} />
					</div>
				) : (
					<Field key={spec.key} label={spec.label} required={spec.required} hint={spec.hint} className={spec.wide ? 'sm:col-span-2' : ''}>
						<Input spec={spec} value={values[spec.key]} onChange={(v) => onChange(spec.key, v)} options={options} disabled={!!(spec.disabledWhen && values[spec.disabledWhen])} />
					</Field>
				),
			)}
		</div>
	)
}

/** Card with a read view and an edit form, saved as one profile section. */
export function SectionCard({
	id,
	title,
	subtitle,
	editing,
	onEdit,
	onCancel,
	onSave,
	view,
	form,
}: {
	id: string
	title: string
	subtitle?: string
	editing: boolean
	onEdit: () => void
	onCancel: () => void
	onSave: () => Promise<void>
	view: ReactNode
	form: ReactNode
}) {
	const [busy, setBusy] = useState(false)
	const [error, setError] = useState('')
	const save = async () => {
		setBusy(true)
		setError('')
		try {
			await onSave()
		} catch (err) {
			setError(errorMessage(err))
		}
		setBusy(false)
	}
	return (
		<section id={id} className="card scroll-mt-24">
			<CardHeader
				title={title}
				subtitle={subtitle}
				action={
					!editing && (
						<button className="btn btn-default btn-sm" onClick={onEdit}>
							<Pencil className="h-3.5 w-3.5" /> Edit
						</button>
					)
				}
			/>
			<div className="p-5">
				{editing ? (
					<div className="flex flex-col gap-4">
						{error && <Notice tone="red">{error}</Notice>}
						{form}
						<div className="flex gap-2 border-t border-line-soft pt-4">
							<button className="btn btn-primary" disabled={busy} onClick={save}>
								{busy && <Spinner />}
								Save
							</button>
							<button className="btn btn-default" disabled={busy} onClick={onCancel}>
								Cancel
							</button>
						</div>
					</div>
				) : (
					view
				)}
			</div>
		</section>
	)
}

/** Repeating rows (skills, experience, education). */
export function RowsEditor({
	specs,
	rows,
	onChange,
	options,
	addLabel,
	grid = 'sm:grid-cols-2',
}: {
	specs: FieldSpec[]
	rows: Values[]
	onChange: (rows: Values[]) => void
	options?: FormOptions
	addLabel: string
	grid?: string
}) {
	const blank = () => toValues(specs, null)
	return (
		<div className="flex flex-col gap-3">
			{rows.map((row, index) => (
				<div key={index} className="relative rounded-xl border border-line bg-hover p-4 pr-12">
					<div className={`grid gap-3 ${grid}`}>
						{specs.map((spec) =>
							spec.type === 'check' ? (
								<div key={spec.key} className={`self-end ${spec.wide ? 'sm:col-span-2' : ''}`}>
									<Input spec={spec} value={row[spec.key]} onChange={(v) => onChange(rows.map((r, i) => (i === index ? { ...r, [spec.key]: v } : r)))} options={options} />
								</div>
							) : (
								<Field key={spec.key} label={spec.label} required={spec.required} className={spec.wide ? 'sm:col-span-2' : ''}>
									<Input
										spec={spec}
										value={row[spec.key]}
										options={options}
										disabled={!!(spec.disabledWhen && row[spec.disabledWhen])}
										onChange={(v) => onChange(rows.map((r, i) => (i === index ? { ...r, [spec.key]: v } : r)))}
									/>
								</Field>
							),
						)}
					</div>
					<button className="absolute top-3 right-3 rounded-lg p-2 text-muted hover:bg-bad-soft hover:text-bad" aria-label="Remove row" onClick={() => onChange(rows.filter((_, i) => i !== index))}>
						<Trash2 className="h-4 w-4" />
					</button>
				</div>
			))}
			<button className="btn btn-default self-start" onClick={() => onChange([...rows, blank()])}>
				<Plus className="h-4 w-4" /> {addLabel}
			</button>
		</div>
	)
}
