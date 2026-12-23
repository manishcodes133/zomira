import { NavLink } from 'react-router'
import { useCurrentUser } from '@/features/auth/useAuth'

const TABS = [
  { to: '/admin/dashboard', label: 'Dashboard', permission: 'admin:dashboard:view' },
  { to: '/admin/restaurants', label: 'Restaurants', permission: 'admin:restaurants:review' },
  { to: '/admin/partners', label: 'Delivery partners', permission: 'admin:delivery_partners:review' },
  { to: '/admin/users', label: 'Users', permission: 'admin:users:manage' },
  { to: '/admin/coupons', label: 'Coupons', permission: 'admin:coupons:manage' },
  { to: '/admin/commissions', label: 'Commissions', permission: 'admin:commissions:manage' },
  { to: '/admin/monitor', label: 'Orders & payments', permission: 'admin:orders:view' },
  { to: '/admin/audit', label: 'Audit log', permission: 'admin:audit:view' },
] as const

/** Navigation between admin areas. Only areas the signed-in user may open are listed. */
export function AdminTabs() {
  const { data: user } = useCurrentUser()
  const visible = TABS.filter((tab) => user?.permissions.includes(tab.permission))

  return (
    <nav aria-label="Admin areas" className="flex flex-wrap gap-2">
      {visible.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          className={({ isActive }) =>
            `rounded-full border px-4 py-1.5 text-sm font-semibold transition ${
              isActive ? 'border-primary bg-primary/10 text-primary-dark' : 'border-secondary/20 hover:bg-background'
            }`
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  )
}

export function AdminHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">{title}</h1>
        <p className="text-muted">{description}</p>
      </div>
      <AdminTabs />
    </header>
  )
}
