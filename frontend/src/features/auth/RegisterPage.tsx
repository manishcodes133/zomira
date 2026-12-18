import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router'
import { TextField } from '@/components/forms/TextField'
import { useCurrentUser, useRegister } from '@/features/auth/useAuth'
import { registerSchema, type RegisterFormValues } from '@/features/auth/schemas'
import { getErrorCode, getErrorMessage } from '@/services/apiClient'

export default function RegisterPage() {
  const navigate = useNavigate()
  const { data: currentUser } = useCurrentUser()
  const registerAccount = useRegister()

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { full_name: '', email: '', password: '' },
  })

  if (currentUser) return <Navigate to="/account" replace />

  const onSubmit = handleSubmit(async (values) => {
    try {
      await registerAccount.mutateAsync(values)
      navigate('/account', { replace: true })
    } catch (error) {
      // A taken email is a field-level problem; show it next to the field.
      if (getErrorCode(error) === 'email_taken') {
        setError('email', { message: getErrorMessage(error) })
      }
    }
  })

  const serverError = registerAccount.isError && getErrorCode(registerAccount.error) !== 'email_taken'

  return (
    <section className="mx-auto flex max-w-md flex-col gap-6 px-4 py-14 sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">Create your account</h1>
        <p className="text-muted">Order from restaurants near you in a few taps.</p>
      </header>

      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5 rounded-card bg-surface p-6 shadow-sm">
        {serverError && (
          <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
            {getErrorMessage(registerAccount.error)}
          </p>
        )}

        <TextField
          label="Full name"
          autoComplete="name"
          error={errors.full_name?.message}
          {...register('full_name')}
        />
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
          autoComplete="new-password"
          hint="At least 10 characters. A passphrase works well."
          error={errors.password?.message}
          {...register('password')}
        />

        <button
          type="submit"
          disabled={isSubmitting || registerAccount.isPending}
          className="rounded-lg bg-primary px-5 py-3 font-semibold text-white transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {registerAccount.isPending ? 'Creating account…' : 'Create account'}
        </button>
      </form>

      <p className="text-center text-sm text-muted">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-primary-dark underline underline-offset-4">
          Sign in
        </Link>
      </p>
    </section>
  )
}
