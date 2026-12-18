import { Outlet } from 'react-router'
import { Logo } from '@/components/common/Logo'
import { AccountNav } from '@/features/auth/AccountNav'

/** Shell shared by all public pages. Role-specific layouts are added in later phases. */
export function RootLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-secondary/5 bg-surface">
        <nav aria-label="Main" className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <AccountNav />
        </nav>
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-secondary/5 bg-surface">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 py-6 text-sm text-muted sm:flex-row sm:px-6">
          <p>© {new Date().getFullYear()} ZOMIRA. Cravings Deserve Better.</p>
        </div>
      </footer>
    </div>
  )
}
