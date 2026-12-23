import { useState, type FormEvent } from 'react'
import { getErrorMessage } from '@/services/apiClient'
import { AdminHeader } from './AdminTabs'
import { formatDateTime, formatRupees } from './format'
import { useCoupons, useCreateCoupon, useSetCouponActive } from './usePlatformAdmin'
import type { CouponInput } from '@/types/platform'

const EMPTY_FORM = { code: '', description: '', discount_type: 'flat' as 'flat' | 'percent', value: '', min_order_amount: '', usage_limit: '' }

export default function AdminCouponsPage() {
  const query = useCoupons()
  const [form, setForm] = useState(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const create = useCreateCoupon()
  const setActive = useSetCouponActive()

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const input: CouponInput = {
      code: form.code.trim(),
      discount_type: form.discount_type,
      value: form.value.trim(),
    }
    if (form.description.trim()) input.description = form.description.trim()
    if (form.min_order_amount.trim()) input.min_order_amount = form.min_order_amount.trim()
    if (form.usage_limit.trim()) input.usage_limit = Number(form.usage_limit)
    create.mutate(input, {
      onSuccess: () => setForm(EMPTY_FORM),
      onError: (error) => setFormError(getErrorMessage(error)),
    })
  }

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-12 sm:px-6">
      <AdminHeader title="Coupons" description="Platform-wide coupons. Codes are stored in capitals and must be unique." />

      <form onSubmit={onSubmit} className="grid gap-4 rounded-card bg-surface p-6 shadow-sm sm:grid-cols-2 lg:grid-cols-3">
        <h2 className="text-lg font-bold sm:col-span-2 lg:col-span-3">New coupon</h2>
        <TextField label="Code" value={form.code} onChange={(code) => setForm({ ...form, code })} required />
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Type
          <select
            value={form.discount_type}
            onChange={(event) => setForm({ ...form, discount_type: event.target.value as 'flat' | 'percent' })}
            className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
          >
            <option value="flat">Flat amount (₹)</option>
            <option value="percent">Percent</option>
          </select>
        </label>
        <TextField label="Value" value={form.value} onChange={(value) => setForm({ ...form, value })} required inputMode="decimal" />
        <TextField label="Minimum order (₹)" value={form.min_order_amount} onChange={(v) => setForm({ ...form, min_order_amount: v })} inputMode="decimal" />
        <TextField label="Usage limit" value={form.usage_limit} onChange={(v) => setForm({ ...form, usage_limit: v })} inputMode="numeric" />
        <TextField label="Description" value={form.description} onChange={(v) => setForm({ ...form, description: v })} />
        {formError && (
          <p role="alert" className="text-sm text-error sm:col-span-2 lg:col-span-3">
            {formError}
          </p>
        )}
        <div className="flex justify-end sm:col-span-2 lg:col-span-3">
          <button
            type="submit"
            disabled={create.isPending}
            className="rounded-lg bg-primary px-5 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
          >
            Create coupon
          </button>
        </div>
      </form>

      {query.isPending && <p className="text-muted">Loading coupons…</p>}
      {query.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(query.error)}
        </p>
      )}
      {setActive.isError && (
        <p role="alert" className="text-error">
          {getErrorMessage(setActive.error)}
        </p>
      )}

      <div className="overflow-x-auto rounded-card bg-surface p-6 shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="text-muted">
            <tr>
              <th className="py-2 font-semibold">Code</th>
              <th className="py-2 font-semibold">Discount</th>
              <th className="py-2 font-semibold">Minimum</th>
              <th className="py-2 font-semibold">Used</th>
              <th className="py-2 font-semibold">Ends</th>
              <th className="py-2 font-semibold">Status</th>
              <th className="py-2" />
            </tr>
          </thead>
          <tbody>
            {query.data?.items.map((coupon) => (
              <tr key={coupon.id} className="border-t border-secondary/10">
                <td className="py-2 font-semibold">{coupon.code}</td>
                <td className="py-2">{coupon.discount_type === 'percent' ? `${coupon.value}%` : formatRupees(coupon.value)}</td>
                <td className="py-2">{formatRupees(coupon.min_order_amount)}</td>
                <td className="py-2">
                  {coupon.redemption_count}
                  {coupon.usage_limit ? ` / ${coupon.usage_limit}` : ''}
                </td>
                <td className="py-2">{formatDateTime(coupon.ends_at)}</td>
                <td className="py-2">{coupon.is_active ? 'Active' : 'Paused'}</td>
                <td className="py-2 text-right">
                  <button
                    type="button"
                    disabled={setActive.isPending}
                    onClick={() => setActive.mutate({ couponId: coupon.id, active: !coupon.is_active })}
                    className="rounded-lg border border-secondary/20 px-3 py-1 text-xs font-semibold hover:bg-background disabled:opacity-60"
                  >
                    {coupon.is_active ? 'Pause' : 'Resume'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {query.data && query.data.items.length === 0 && <p className="pt-4 text-muted">No coupons yet.</p>}
      </div>
    </section>
  )
}

function TextField({
  label,
  value,
  onChange,
  required,
  inputMode,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  required?: boolean
  inputMode?: 'decimal' | 'numeric'
}) {
  return (
    <label className="flex flex-col gap-1 text-sm font-semibold">
      {label}
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        required={required}
        inputMode={inputMode}
        className="rounded-lg border border-secondary/20 bg-surface px-3 py-2 font-normal"
      />
    </label>
  )
}
