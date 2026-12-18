import { useState } from 'react'
import type { CatalogItem, CatalogRef } from '@/types/restaurant'

interface Props {
  legend: string
  options: CatalogItem[] | undefined
  selected: CatalogRef[]
  saving: boolean
  onSave: (ids: string[]) => Promise<unknown>
}

/**
 * Checkbox group for categories or cuisines. Mount with a key derived from the saved selection,
 * so local edits reset whenever the server copy changes.
 */
export function CatalogPicker({ legend, options, selected, saving, onSave }: Props) {
  const [picked, setPicked] = useState<Set<string>>(() => new Set(selected.map((item) => item.id)))
  const [error, setError] = useState<string | null>(null)

  const toggle = (id: string) => {
    setPicked((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const dirty = (() => {
    const saved = new Set(selected.map((item) => item.id))
    return saved.size !== picked.size || [...picked].some((id) => !saved.has(id))
  })()

  const save = async () => {
    setError(null)
    try {
      await onSave([...picked])
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not save. Please try again.')
    }
  }

  return (
    <fieldset className="flex flex-col gap-3">
      <legend className="text-sm font-semibold">{legend}</legend>
      {!options && <p className="text-sm text-muted">Loading options…</p>}
      {options && options.length === 0 && <p className="text-sm text-muted">No options are available yet.</p>}
      {options && options.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {options.map((option) => {
            const checked = picked.has(option.id)
            return (
              <label
                key={option.id}
                className={`flex cursor-pointer items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition ${
                  checked ? 'border-primary bg-primary/10 font-semibold text-primary-dark' : 'border-secondary/20 hover:bg-background'
                }`}
              >
                <input
                  type="checkbox"
                  className="sr-only"
                  checked={checked}
                  onChange={() => toggle(option.id)}
                />
                {option.name}
              </label>
            )
          })}
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => void save()}
          disabled={!dirty || saving || picked.size === 0}
          className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary-dark hover:bg-primary/5 disabled:opacity-50"
        >
          {saving ? 'Saving…' : `Save ${legend.toLowerCase()}`}
        </button>
      </div>
    </fieldset>
  )
}
