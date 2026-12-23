import { lazy, Suspense, type ReactNode } from 'react'
import { createBrowserRouter, Link, RouterProvider } from 'react-router'
import { RootLayout } from '@/app/layouts/RootLayout'
import { ProtectedRoute } from '@/features/auth/ProtectedRoute'

// Route-level code splitting: each page is its own chunk.
const HomePage = lazy(() => import('@/features/home/HomePage'))
const LoginPage = lazy(() => import('@/features/auth/LoginPage'))
const RegisterPage = lazy(() => import('@/features/auth/RegisterPage'))
const AccountPage = lazy(() => import('@/features/account/AccountPage'))
const RestaurantListPage = lazy(() => import('@/features/restaurants/RestaurantListPage'))
const NewRestaurantPage = lazy(() => import('@/features/restaurants/NewRestaurantPage'))
const RestaurantDetailPage = lazy(() => import('@/features/restaurants/RestaurantDetailPage'))
const ReviewQueuePage = lazy(() => import('@/features/admin/ReviewQueuePage'))
const AdminDashboardPage = lazy(() => import('@/features/admin/platform/AdminDashboardPage'))
const AdminPartnersPage = lazy(() => import('@/features/admin/platform/AdminPartnersPage'))
const AdminUsersPage = lazy(() => import('@/features/admin/platform/AdminUsersPage'))
const AdminCouponsPage = lazy(() => import('@/features/admin/platform/AdminCouponsPage'))
const AdminCommissionsPage = lazy(() => import('@/features/admin/platform/AdminCommissionsPage'))
const AdminMonitorPage = lazy(() => import('@/features/admin/platform/AdminMonitorPage'))
const AdminAuditPage = lazy(() => import('@/features/admin/platform/AdminAuditPage'))
const MenuPage = lazy(() => import('@/features/menu/MenuPage'))
const RestaurantsPage = lazy(() => import('@/features/discovery/RestaurantsPage'))
const RestaurantProfilePage = lazy(() => import('@/features/discovery/RestaurantProfilePage'))
const FavouritesPage = lazy(() => import('@/features/discovery/FavouritesPage'))
const CartPage = lazy(() => import('@/features/cart/CartPage'))
const CheckoutPage = lazy(() => import('@/features/checkout/CheckoutPage'))
const AddressesPage = lazy(() => import('@/features/addresses/AddressesPage'))
const OrdersPage = lazy(() => import('@/features/orders/OrdersPage'))
const RestaurantOrdersPage = lazy(() => import('@/features/partner/orders/RestaurantOrdersPage'))
const RestaurantDashboardPage = lazy(() => import('@/features/partner/orders/RestaurantDashboardPage'))
const DeliveryPage = lazy(() => import('@/features/partner/delivery/DeliveryPage'))
const NotificationsPage = lazy(() => import('@/features/notifications/NotificationsPage'))
const OrderDetailPage = lazy(() => import('@/features/orders/OrderDetailPage'))

function PageFallback() {
  return <div className="p-10 text-center text-muted">Loading…</div>
}

function withSuspense(page: ReactNode) {
  return <Suspense fallback={<PageFallback />}>{page}</Suspense>
}

function NotFoundPage() {
  return (
    <section className="flex flex-col items-center gap-4 px-4 py-24 text-center">
      <h1 className="text-3xl font-extrabold">Page not found</h1>
      <p className="text-muted">The page you are looking for does not exist.</p>
      <Link to="/" className="font-semibold text-primary-dark underline underline-offset-4">
        Back to home
      </Link>
    </section>
  )
}

const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { index: true, element: withSuspense(<HomePage />) },
      { path: 'login', element: withSuspense(<LoginPage />) },
      { path: 'register', element: withSuspense(<RegisterPage />) },
      { path: 'restaurants', element: withSuspense(<RestaurantsPage />) },
      { path: 'restaurants/:slug', element: withSuspense(<RestaurantProfilePage />) },
      {
        element: <ProtectedRoute />,
        children: [
          { path: 'account', element: withSuspense(<AccountPage />) },
          { path: 'account/favourites', element: withSuspense(<FavouritesPage />) },
          { path: 'account/addresses', element: withSuspense(<AddressesPage />) },
          { path: 'cart', element: withSuspense(<CartPage />) },
          { path: 'checkout', element: withSuspense(<CheckoutPage />) },
          { path: 'orders', element: withSuspense(<OrdersPage />) },
          { path: 'orders/:id', element: withSuspense(<OrderDetailPage />) },
          { path: 'notifications', element: withSuspense(<NotificationsPage />) },
        ],
      },
      {
        element: <ProtectedRoute requiredPermission="restaurant:view" />,
        children: [
          { path: 'partner/restaurants', element: withSuspense(<RestaurantListPage />) },
          { path: 'partner/restaurants/:id', element: withSuspense(<RestaurantDetailPage />) },
          { path: 'partner/restaurants/:id/menu', element: withSuspense(<MenuPage />) },
          { path: 'partner/restaurants/:id/orders', element: withSuspense(<RestaurantOrdersPage />) },
          { path: 'partner/restaurants/:id/dashboard', element: withSuspense(<RestaurantDashboardPage />) },
        ],
      },
      {
        element: <ProtectedRoute requiredPermission="profile:read" />,
        children: [{ path: 'partner/delivery', element: withSuspense(<DeliveryPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="restaurant:create" />,
        children: [{ path: 'partner/restaurants/new', element: withSuspense(<NewRestaurantPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:restaurants:review" />,
        children: [{ path: 'admin/restaurants', element: withSuspense(<ReviewQueuePage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:dashboard:view" />,
        children: [{ path: 'admin/dashboard', element: withSuspense(<AdminDashboardPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:delivery_partners:review" />,
        children: [{ path: 'admin/partners', element: withSuspense(<AdminPartnersPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:users:manage" />,
        children: [{ path: 'admin/users', element: withSuspense(<AdminUsersPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:coupons:manage" />,
        children: [{ path: 'admin/coupons', element: withSuspense(<AdminCouponsPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:commissions:manage" />,
        children: [{ path: 'admin/commissions', element: withSuspense(<AdminCommissionsPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:orders:view" />,
        children: [{ path: 'admin/monitor', element: withSuspense(<AdminMonitorPage />) }],
      },
      {
        element: <ProtectedRoute requiredPermission="admin:audit:view" />,
        children: [{ path: 'admin/audit', element: withSuspense(<AdminAuditPage />) }],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])

export function AppRouter() {
  return <RouterProvider router={router} />
}
