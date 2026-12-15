import { Link, Navigate, useParams } from 'react-router-dom'
import { SearchX } from 'lucide-react'
import { useApi } from '@/lib/api'
import { EmptyState, Spinner } from '@/components/ui'

/** /careers/jobs/<company>/<job> (the HRMS job page link) -> the portal's opening page. */
export default function JobRoute() {
	const route = useParams()['*'] || ''
	const { data, isLoading, error } = useApi<string | null>('resolve_job_route', { route }, !!route)

	if (route && isLoading) {
		return (
			<div className="flex min-h-[60vh] items-center justify-center text-muted">
				<Spinner className="h-6 w-6" />
			</div>
		)
	}
	if (data) return <Navigate to={`/openings/${encodeURIComponent(data)}`} replace />
	return (
		<div className="mx-auto max-w-lg py-16">
			<div className="card">
				<EmptyState
					icon={<SearchX className="h-6 w-6" />}
					title="This job is no longer listed"
					text={error ? 'The link could not be opened.' : 'The opening may have been filled or closed.'}
					action={
						<Link to="/openings" className="btn btn-primary">
							See open jobs
						</Link>
					}
				/>
			</div>
		</div>
	)
}
