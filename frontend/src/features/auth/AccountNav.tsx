import { Link, useNavigate } from 'react-router'
import { useCurrentUser, useLogout } from '@/features/auth/useAuth'

/** Header actions: sign-in links for visitors, account link and sign-out for signed-in users. */
export function AccountNav() {
  const navigate = useNavigate()
  const { data: user, isPending } = useCurrentUser()
  const logout = useLogout()

  if (isPending) return <div className="h-9 w-40 animate-pulse rounded-lg bg-secondary/5" aria-hidden="true" />

  if (!user) {
    return (
      <div className="flex items-center gap-2 text-sm font-semibold">
        <Link to="/login" className="rounded-lg px-3 py-2 hover:bg-background">
          Sign in
        </Link>
        <Link to="/register" className="rounded-lg bg-primary px-3.5 py-2 text-white hover:bg-primary-dark">
          Sign up
        </Link>
      </div>
    )
  }

  const onSignOut = async () => {
    await logout.mutateAsync()
    navigate('/', { replace: true })
  }

  return (
    <div className="flex items-center gap-2 text-sm font-semibold">
      <Link to="/account" className="rounded-lg px-3 py-2 hover:bg-background">
        Account
      </Link>
      <button
        type="button"
        onClick={() => void onSignOut()}
        disabled={logout.isPending}
        className="rounded-lg border border-secondary/20 px-3 py-2 hover:bg-background disabled:opacity-60"
      >
        Sign out
      </button>
    </div>
  )
}
