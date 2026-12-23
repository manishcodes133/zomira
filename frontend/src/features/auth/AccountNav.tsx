import { Link, useNavigate } from 'react-router'
import { useCurrentUser, useLogout } from '@/features/auth/useAuth'
import { useCart } from '@/features/cart/useCart'
import { useNotifications } from '@/features/notifications/useNotifications'

/** Header actions: sign-in links for visitors, account link and sign-out for signed-in users. */
export function AccountNav() {
  const navigate = useNavigate()
  const { data: user, isPending } = useCurrentUser()
  const logout = useLogout()
  const cart = useCart(Boolean(user))
  const notifications = useNotifications(Boolean(user))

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

  const itemCount = cart.data?.item_count ?? 0
  const unread = notifications.data?.unread_count ?? 0

  return (
    <div className="flex items-center gap-2 text-sm font-semibold">
      <Link to="/cart" className="flex items-center gap-1.5 rounded-lg px-3 py-2 hover:bg-background">
        Cart
        {itemCount > 0 && (
          <span aria-label={`${itemCount} items in cart`} className="rounded-full bg-primary px-2 py-0.5 text-xs text-white">
            {itemCount}
          </span>
        )}
      </Link>
      <Link to="/orders" className="rounded-lg px-3 py-2 hover:bg-background">
        Orders
      </Link>
      <Link to="/notifications" className="flex items-center gap-1.5 rounded-lg px-3 py-2 hover:bg-background">
        Updates
        {unread > 0 && (
          <span aria-label={`${unread} unread notifications`} className="rounded-full bg-primary px-2 py-0.5 text-xs text-white">
            {unread}
          </span>
        )}
      </Link>
      {user.permissions.includes('admin:dashboard:view') && (
        <Link to="/admin/dashboard" className="rounded-lg px-3 py-2 hover:bg-background">
          Admin
        </Link>
      )}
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
