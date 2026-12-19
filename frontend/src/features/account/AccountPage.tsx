import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { TextField } from '@/components/forms/TextField'
import { useCurrentUser, useLogout } from '@/features/auth/useAuth'
import { profileSchema, type ProfileFormValues } from '@/features/auth/schemas'
import { useUpdateProfile } from '@/features/account/useProfile'
import { getErrorMessage } from '@/services/apiClient'
import type { UserProfile } from '@/types/auth'

/** Rendered inside ProtectedRoute, so a signed-in user is always present. */
export default function AccountPage() {
  const { data: user } = useCurrentUser()
  if (!user) return null
  return <AccountContent user={user} />
}

function AccountContent({ user }: { user: UserProfile }) {
  const navigate = useNavigate()
  const updateProfile = useUpdateProfile()
  const logout = useLogout()
  const [saved, setSaved] = useState(false)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: { full_name: user.full_name, phone: user.phone ?? '' },
  })

  // Keep the form in step with the server copy after a save or a background refetch.
  useEffect(() => {
    reset({ full_name: user.full_name, phone: user.phone ?? '' })
  }, [user, reset])

  const onSubmit = handleSubmit(async (values) => {
    setSaved(false)
    await updateProfile.mutateAsync({
      full_name: values.full_name,
      // An empty field clears the stored number.
      phone: values.phone === '' ? null : values.phone,
    })
    setSaved(true)
  })

  const onSignOut = async () => {
    await logout.mutateAsync()
    navigate('/', { replace: true })
  }

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-8 px-4 py-12 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Your account</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Hi, {user.full_name.split(' ')[0]}</h1>
        </div>
        <button
          type="button"
          onClick={() => void onSignOut()}
          disabled={logout.isPending}
          className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
        >
          {logout.isPending ? 'Signing out…' : 'Sign out'}
        </button>
      </header>

      <div className="grid gap-6 md:grid-cols-[1fr_280px]">
        <form
          onSubmit={(event) => void onSubmit(event)}
          noValidate
          aria-labelledby="profile-heading"
          className="flex flex-col gap-5 rounded-card bg-surface p-6 shadow-sm"
        >
          <h2 id="profile-heading" className="text-lg font-bold">
            Personal details
          </h2>

          {updateProfile.isError && (
            <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
              {getErrorMessage(updateProfile.error)}
            </p>
          )}
          {saved && !updateProfile.isError && (
            <p role="status" className="rounded-lg bg-success/10 px-4 py-3 text-sm text-success">
              Your details have been saved.
            </p>
          )}

          <TextField
            label="Full name"
            autoComplete="name"
            error={errors.full_name?.message}
            {...register('full_name')}
          />
          <TextField
            label="Mobile number"
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            hint="Optional. Digits only, with an optional +91 prefix."
            error={errors.phone?.message}
            {...register('phone')}
          />
          <TextField label="Email" value={user.email} readOnly disabled className="bg-background text-muted" />

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={!isDirty || isSubmitting || updateProfile.isPending}
              className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-50"
            >
              {updateProfile.isPending ? 'Saving…' : 'Save changes'}
            </button>
          </div>
        </form>

        <aside className="flex flex-col gap-3 rounded-card bg-surface p-6 shadow-sm" aria-label="Account summary">
          <h2 className="text-lg font-bold">Account</h2>
          <nav aria-label="Account sections" className="flex flex-col gap-1 text-sm font-semibold">
            <Link to="/account/addresses" className="rounded-lg px-3 py-2 hover:bg-background">
              Delivery addresses
            </Link>
            <Link to="/account/favourites" className="rounded-lg px-3 py-2 hover:bg-background">
              Saved restaurants
            </Link>
          </nav>
          <dl className="space-y-3 text-sm">
            <div>
              <dt className="text-muted">Role</dt>
              <dd className="mt-1 flex flex-wrap gap-1.5">
                {user.roles.map((role) => (
                  <span key={role} className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-primary-dark">
                    {role.replaceAll('_', ' ')}
                  </span>
                ))}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Member since</dt>
              <dd className="mt-1 font-semibold">
                {new Date(user.created_at).toLocaleDateString('en-IN', { year: 'numeric', month: 'long' })}
              </dd>
            </div>
          </dl>
        </aside>
      </div>
    </section>
  )
}
