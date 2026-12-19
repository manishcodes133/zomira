import { useState } from 'react'
import { AddressForm } from '@/features/addresses/components/AddressForm'
import { useAddresses, useCreateAddress, useDeleteAddress, useUpdateAddress } from '@/features/addresses/useAddresses'
import { getErrorMessage } from '@/services/apiClient'
import type { AddressInput } from '@/types/commerce'

const MAX_ADDRESSES = 10

/** Saved delivery addresses at /account/addresses. Rendered inside ProtectedRoute. */
export default function AddressesPage() {
  const { data: addresses, isPending, isError, error, refetch } = useAddresses()
  const [mode, setMode] = useState<{ kind: 'new' } | { kind: 'edit'; id: string } | null>(null)
  const [confirmingId, setConfirmingId] = useState<string | null>(null)
  const createAddress = useCreateAddress()
  const updateAddress = useUpdateAddress()
  const deleteAddress = useDeleteAddress()
  const actionError = createAddress.error ?? updateAddress.error ?? deleteAddress.error

  const save = async (input: AddressInput) => {
    if (mode?.kind === 'edit') await updateAddress.mutateAsync({ id: mode.id, input })
    else await createAddress.mutateAsync(input)
    setMode(null)
  }

  const editing = mode?.kind === 'edit' ? addresses?.find((address) => address.id === mode.id) : undefined
  const atLimit = (addresses?.length ?? 0) >= MAX_ADDRESSES

  return (
    <section className="mx-auto flex max-w-4xl flex-col gap-6 px-4 py-10 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Your account</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Delivery addresses</h1>
          <p className="mt-1 text-muted">Up to {MAX_ADDRESSES} addresses. Pick one at checkout.</p>
        </div>
        {!mode && (
          <button
            type="button"
            onClick={() => setMode({ kind: 'new' })}
            disabled={atLimit}
            className="rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-50"
          >
            Add address
          </button>
        )}
      </header>

      {actionError && (
        <p role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
          {getErrorMessage(actionError)}
        </p>
      )}

      {mode && (
        <div className="rounded-card border border-secondary/10 bg-surface p-6 shadow-sm">
          <h2 className="mb-4 text-lg font-bold">{mode.kind === 'edit' ? 'Edit address' : 'New address'}</h2>
          <AddressForm
            key={mode.kind === 'edit' ? mode.id : 'new'}
            initial={editing}
            submitLabel="Save address"
            pending={createAddress.isPending || updateAddress.isPending}
            onSubmit={save}
            onCancel={() => setMode(null)}
          />
        </div>
      )}

      {isPending && (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true" aria-label="Loading addresses">
          <div className="h-36 animate-pulse rounded-card bg-secondary/5" />
        </div>
      )}

      {isError && (
        <div className="flex flex-col items-start gap-3">
          <p role="alert" className="text-error">
            {getErrorMessage(error)}
          </p>
          <button
            type="button"
            onClick={() => void refetch()}
            className="rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background"
          >
            Try again
          </button>
        </div>
      )}

      {addresses && addresses.length === 0 && !mode && (
        <div className="rounded-card border border-dashed border-secondary/20 px-6 py-14 text-center">
          <h2 className="text-lg font-bold">No addresses yet</h2>
          <p className="mt-1 text-muted">Add one to place orders for delivery.</p>
        </div>
      )}

      {addresses && addresses.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2">
          {addresses.map((address) => (
            <li key={address.id} className="flex flex-col gap-3 rounded-card border border-secondary/10 bg-surface p-5 shadow-sm">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-bold">{address.label ?? 'Address'}</h2>
                {address.is_default && (
                  <span className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-primary-dark">Default</span>
                )}
              </div>
              <div className="text-sm text-muted">
                <p className="font-semibold text-secondary">{address.recipient_name} · {address.phone}</p>
                <p>{[address.line1, address.line2].filter(Boolean).join(', ')}</p>
                {address.landmark && <p>Near {address.landmark}</p>}
                <p>
                  {address.city}, {address.state} {address.postal_code}
                </p>
              </div>

              {confirmingId === address.id ? (
                <div className="mt-auto flex flex-wrap items-center gap-2 text-sm">
                  <span>Delete this address?</span>
                  <button
                    type="button"
                    onClick={() => deleteAddress.mutate(address.id, { onSettled: () => setConfirmingId(null) })}
                    disabled={deleteAddress.isPending}
                    className="font-semibold text-error hover:underline disabled:opacity-60"
                  >
                    Yes, delete
                  </button>
                  <button type="button" onClick={() => setConfirmingId(null)} className="font-semibold hover:underline">
                    Keep it
                  </button>
                </div>
              ) : (
                <div className="mt-auto flex flex-wrap gap-4 text-sm font-semibold">
                  <button type="button" onClick={() => setMode({ kind: 'edit', id: address.id })} className="hover:underline">
                    Edit
                  </button>
                  {!address.is_default && (
                    <button
                      type="button"
                      onClick={() => updateAddress.mutate({ id: address.id, input: { is_default: true } })}
                      disabled={updateAddress.isPending}
                      className="hover:underline disabled:opacity-60"
                    >
                      Make default
                    </button>
                  )}
                  <button type="button" onClick={() => setConfirmingId(address.id)} className="text-error hover:underline">
                    Delete
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
