import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { TextField } from '@/components/forms/TextField'
import { useCurrentUser, useLogin } from '@/features/auth/useAuth'
import { loginSchema, type LoginFormValues } from '@/features/auth/schemas'
import { getErrorMessage } from '@/services/apiClient'

/** Where to go after sign-in: the page the user was redirected from, or the account page. */
function safeRedirect(from: unknown): string {
  return typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : '/account'
}

export default function LoginPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const { data: currentUser } = useCurrentUser()
  const login = useLogin()
  const redirectTo = safeRedirect((location.state as { from?: unknown } | null)?.from)

  const {
    register,
    handleSubmit,
    setFocus,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  if (currentUser) return <Navigate to={redirectTo} replace />

  const onSubmit = handleSubmit(
    async (values) => {
      try {
        await login.mutateAsync(values)
        navigate(redirectTo, { replace: true })
      } catch {
        setFocus('email')
      }
    },
  )

  return (
    <section className="mx-auto flex max-w-md flex-col gap-6 px-4 py-14 sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">Welcome back</h1>
        <p className="text-muted">Sign in to track orders and manage your addresses.</p>
      </header>

      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5 rounded-card bg-surface p-6 shadow-sm">
        {login.isError && (
          <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
            {getErrorMessage(login.error)}
          </p>
        )}

        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          inputMode="email"
          error={errors.email?.message}
          {...register('email')}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register('password')}
        />

        <button
          type="submit"
          disabled={isSubmitting || login.isPending}
          className="rounded-lg bg-primary px-5 py-3 font-semibold text-white transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {login.isPending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      <p className="text-center text-sm text-muted">
        New to ZOMIRA?{' '}
        <Link to="/register" className="font-semibold text-primary-dark underline underline-offset-4">
          Create an account
        </Link>
      </p>
    </section>
  )
}
