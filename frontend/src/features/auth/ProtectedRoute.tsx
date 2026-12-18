import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useCurrentUser } from '@/features/auth/useAuth'

interface ProtectedRouteProps {
  /** Optional UI gate. The backend enforces the same permission on every endpoint. */
  requiredPermission?: string
  children?: ReactNode
}

/** Redirects anonymous visitors to /login and remembers where they were going. */
export function ProtectedRoute({ requiredPermission }: ProtectedRouteProps) {
  const location = useLocation()
  const { data: user, isPending, isError, refetch } = useCurrentUser()

  if (isPending) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-16" aria-busy="true" aria-label="Loading your account">
        <div className="h-8 w-1/3 animate-pulse rounded bg-secondary/10" />
        <div className="h-40 animate-pulse rounded-card bg-secondary/5" />
      </div>
    )
  }

  if (isError) {
    return (
      <div className="mx-auto flex max-w-md flex-col items-center gap-4 px-4 py-24 text-center">
        <p role="alert" className="text-error">
          We could not check your session. Check your connection and try again.
        </p>
        <button
          type="button"
          onClick={() => void refetch()}
          className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
        >
          Try again
        </button>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  if (requiredPermission && !user.permissions.includes(requiredPermission)) {
    return (
      <section className="mx-auto max-w-md px-4 py-24 text-center">
        <h1 className="text-2xl font-bold">Access denied</h1>
        <p className="mt-2 text-muted">Your account does not have access to this page.</p>
      </section>
    )
  }

  return <Outlet />
}
