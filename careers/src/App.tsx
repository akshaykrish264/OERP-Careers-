import { FrappeProvider } from 'frappe-react-sdk'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { SearchX, UserX } from 'lucide-react'
import { BASE, boot, isGuest, logoUrl } from '@/lib/boot'
import { logout } from '@/lib/api'
import Layout, { PublicLayout } from '@/components/Layout'
import { ToastProvider } from '@/components/feedback'
import { Card, EmptyState } from '@/components/ui'
import Login from '@/pages/Login'
import Register from '@/pages/Register'
import Dashboard from '@/pages/Dashboard'
import Openings from '@/pages/Openings'
import OpeningDetail from '@/pages/OpeningDetail'
import Apply from '@/pages/Apply'
import Applications from '@/pages/Applications'
import ApplicationDetail from '@/pages/ApplicationDetail'
import Interviews from '@/pages/Interviews'
import Feedback from '@/pages/Feedback'
import Offers from '@/pages/Offers'
import OfferDetail from '@/pages/OfferDetail'
import Profile from '@/pages/Profile'
import Account from '@/pages/Account'
import JobRoute from '@/pages/JobRoute'

function RequireLogin() {
	const location = useLocation()
	const next = location.pathname + location.search
	return <Navigate to={`/login${next && next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`} replace />
}

function NotCandidate() {
	return (
		<div className="flex min-h-screen items-center justify-center p-6">
			<div className="card w-full max-w-md p-8 text-center">
				<img src={logoUrl()} alt="" className="mx-auto mb-6 h-9 w-auto max-w-[220px] object-contain" />
				<div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-link">
					<UserX className="h-6 w-6" />
				</div>
				<h1 className="text-lg font-semibold">This is not a candidate account</h1>
				<p className="mt-2 text-sm text-muted">
					You are signed in as {boot.email || boot.user}. The careers portal is for job candidates.
					{boot.is_system_user ? ' Staff can manage recruitment in the ERP.' : ''}
				</p>
				<div className="mt-6 flex justify-center gap-2">
					{boot.is_system_user && (
						<a className="btn btn-default" href="/desk/job-applicant">
							Go to ERP
						</a>
					)}
					<button className="btn btn-primary" onClick={() => logout()}>
						Log out
					</button>
				</div>
			</div>
		</div>
	)
}

function NotFound() {
	return (
		<Card>
			<EmptyState
				icon={<SearchX className="h-6 w-6" />}
				title="Page not found"
				text="The page you opened does not exist on the careers portal."
				action={
					<Link to="/" className="btn btn-default">
						Go to dashboard
					</Link>
				}
			/>
		</Card>
	)
}

function PortalRoutes() {
	if (isGuest()) {
		return (
			<Routes>
				<Route path="/login" element={<Login />} />
				<Route path="/register" element={<Register />} />
				<Route element={<PublicLayout />}>
					<Route path="/openings" element={<Openings />} />
					<Route path="/openings/:name" element={<OpeningDetail />} />
				</Route>
				<Route path="/jobs/*" element={<JobRoute />} />
				<Route path="/" element={<Navigate to="/openings" replace />} />
				<Route path="*" element={<RequireLogin />} />
			</Routes>
		)
	}
	if (!boot.is_candidate) return <NotCandidate />
	return (
		<Routes>
			<Route path="/login" element={<Navigate to="/" replace />} />
			<Route path="/register" element={<Navigate to="/" replace />} />
			<Route path="/jobs/*" element={<JobRoute />} />
			<Route element={<Layout />}>
				<Route index element={<Dashboard />} />
				<Route path="openings" element={<Openings />} />
				<Route path="openings/:name" element={<OpeningDetail />} />
				<Route path="openings/:name/apply" element={<Apply />} />
				<Route path="applications" element={<Applications />} />
				<Route path="applications/:name" element={<ApplicationDetail />} />
				<Route path="interviews" element={<Interviews />} />
				<Route path="feedback" element={<Feedback />} />
				<Route path="offers" element={<Offers />} />
				<Route path="offers/:name" element={<OfferDetail />} />
				<Route path="profile" element={<Profile />} />
				<Route path="account" element={<Account />} />
				<Route path="*" element={<NotFound />} />
			</Route>
		</Routes>
	)
}

export default function App() {
	return (
		<FrappeProvider enableSocket={false}>
			<ToastProvider>
				<BrowserRouter basename={BASE}>
					<PortalRoutes />
				</BrowserRouter>
			</ToastProvider>
		</FrappeProvider>
	)
}
