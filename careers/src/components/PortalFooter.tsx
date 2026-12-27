import type { ReactNode } from 'react'
import { Globe, Mail, MapPin, Phone, ShieldCheck } from 'lucide-react'
import { boot } from '@/lib/boot'

// Portal footer from Candidate Portal Settings (Portal Footer). The server sends
// only web links (http/https); empty parts are null and are left out here.

const iconClass = 'mt-0.5 h-4 w-4 shrink-0 text-muted'

const footerText = () => boot.footer?.text || [boot.company_name, boot.portal_title].filter(Boolean).join(' · ')

function host(url: string) {
	try {
		return new URL(url).host.replace(/^www\./, '')
	} catch {
		return url
	}
}

function External({ href, children, className = '' }: { href: string; children: ReactNode; className?: string }) {
	return (
		<a href={href} target="_blank" rel="noopener noreferrer" className={`hover:text-ink hover:underline ${className}`}>
			{children}
		</a>
	)
}

/** Privacy policy and social links, in one wrapping row. */
function LinkRow({ className = '' }: { className?: string }) {
	const footer = boot.footer || {}
	const social = footer.social || []
	if (!footer.privacy_url && !social.length) return null
	return (
		<p className={`flex flex-wrap gap-x-4 gap-y-1.5 ${className}`}>
			{footer.privacy_url && <External href={footer.privacy_url}>Privacy policy</External>}
			{social.map((link) => (
				<External key={link.label} href={link.url}>
					{link.label}
				</External>
			))}
		</p>
	)
}

/**
 * Full footer with contact details and links; `compact` (sign in / register)
 * shows only the footer text and the link row.
 * `inner` sets the content width so it lines up with the page above.
 */
export default function PortalFooter({ compact = false, inner = 'max-w-[1200px] px-4 sm:px-6', className = '' }: { compact?: boolean; inner?: string; className?: string }) {
	const footer = boot.footer || {}
	const social = footer.social || []
	const contact = !!(footer.address || footer.email || footer.phone || footer.website)
	const links = !!(footer.privacy_url || social.length)
	const text = footerText()

	if (compact)
		return (
			<footer className={`text-center text-xs text-muted ${className}`}>
				{text && <p className="whitespace-pre-line">{text}</p>}
				<LinkRow className="mt-2 justify-center" />
			</footer>
		)

	if (!contact && !links)
		return (
			<footer className={`border-t border-line py-6 text-xs text-muted ${className}`}>
				<p className={`mx-auto text-center whitespace-pre-line ${inner}`}>{text}</p>
			</footer>
		)

	return (
		<footer className={`border-t border-line bg-white text-[13px] text-muted ${className}`}>
			<div className={`mx-auto grid gap-8 py-8 sm:grid-cols-2 lg:grid-cols-3 ${inner}`}>
				<div>
					<p className="text-sm font-semibold text-ink">{boot.company_name || boot.portal_title}</p>
					{footer.address && (
						<p className="mt-2.5 flex gap-2 whitespace-pre-line">
							<MapPin className={iconClass} />
							<span>{footer.address}</span>
						</p>
					)}
				</div>
				{(footer.email || footer.phone || footer.website) && (
					<div>
						<p className="eyebrow">Contact</p>
						<ul className="mt-2.5 flex flex-col gap-2">
							{footer.email && (
								<li className="flex gap-2">
									<Mail className={iconClass} />
									<a href={`mailto:${footer.email}`} className="break-all hover:text-ink hover:underline">
										{footer.email}
									</a>
								</li>
							)}
							{footer.phone && (
								<li className="flex gap-2">
									<Phone className={iconClass} />
									<a href={`tel:${footer.phone.replace(/[^\d+]/g, '')}`} className="hover:text-ink hover:underline">
										{footer.phone}
									</a>
								</li>
							)}
							{footer.website && (
								<li className="flex gap-2">
									<Globe className={iconClass} />
									<External href={footer.website} className="break-all">
										{host(footer.website)}
									</External>
								</li>
							)}
						</ul>
					</div>
				)}
				{links && (
					<div>
						<p className="eyebrow">{footer.privacy_url ? 'Links' : 'Follow us'}</p>
						{footer.privacy_url && (
							<p className="mt-2.5 flex gap-2">
								<ShieldCheck className={iconClass} />
								<External href={footer.privacy_url}>Privacy policy</External>
							</p>
						)}
						{!!social.length && (
							<ul className="mt-2.5 flex flex-wrap gap-2">
								{social.map((link) => (
									<li key={link.label}>
										<a href={link.url} target="_blank" rel="noopener noreferrer" className="chip hover:border-brand-line hover:text-link">
											{link.label}
										</a>
									</li>
								))}
							</ul>
						)}
					</div>
				)}
			</div>
			{text && (
				<div className="border-t border-line-soft">
					<p className={`mx-auto py-4 text-xs whitespace-pre-line ${inner}`}>{text}</p>
				</div>
			)}
		</footer>
	)
}
