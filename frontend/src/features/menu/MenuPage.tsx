import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { useRestaurant } from '@/features/restaurants/useRestaurants'
import { AddDishForm } from '@/features/menu/components/AddDishForm'
import { ItemEditor } from '@/features/menu/components/ItemEditor'
import { useMenu, useMenuMutations, type MenuMutations } from '@/features/menu/useMenu'
import { getErrorMessage } from '@/services/apiClient'
import type { FoodType, MenuCategory, MenuItem } from '@/types/menu'

const FOOD_TYPE_LABELS: Record<FoodType, string> = { veg: 'Veg', non_veg: 'Non-veg', egg: 'Egg' }

export default function MenuPage() {
  const { id = '' } = useParams()
  const restaurant = useRestaurant(id)
  const menu = useMenu(id)
  const mutations = useMenuMutations(id)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  if (restaurant.isPending || menu.isPending) {
    return <PageMessage>Loading menu…</PageMessage>
  }
  if (restaurant.isError || menu.isError) {
    return <PageMessage tone="error">{getErrorMessage(restaurant.error ?? menu.error)}</PageMessage>
  }

  const canEdit = restaurant.data.my_role === 'owner' || restaurant.data.my_role === 'manager'
  const categories = menu.data.categories
  const selected = categories.flatMap((category) => category.items).find((item) => item.id === selectedId) ?? null
  const showEditor = canEdit && selected !== null

  return (
    <section className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-12 sm:px-6">
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link to={`/partner/restaurants/${id}`} className="font-semibold text-primary-dark hover:underline">
          {restaurant.data.name}
        </Link>{' '}
        / Menu
      </nav>

      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-extrabold tracking-tight">Menu</h1>
        <p className="text-muted">
          {canEdit
            ? 'Add categories and dishes. Use the switch to mark a dish sold out or unavailable straight away.'
            : 'You can view the menu. Only owners and managers can change it.'}
        </p>
      </header>

      <div className={showEditor ? 'grid gap-8 lg:grid-cols-[1fr_400px]' : 'flex flex-col gap-8'}>
        <div className="flex flex-col gap-8">
          {canEdit && <AddCategoryForm mutations={mutations} />}
          <OperationErrors mutations={mutations} />

          {categories.length === 0 && (
            <p className="rounded-card bg-surface p-6 text-muted">
              {canEdit ? 'No categories yet. Add a category such as Starters or Mains to begin.' : 'No menu yet.'}
            </p>
          )}

          {categories.map((category) => (
            <CategorySection
              key={category.id}
              category={category}
              canEdit={canEdit}
              mutations={mutations}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          ))}
        </div>

        {showEditor && (
          <ItemEditor
            key={selected.id}
            item={selected}
            categories={categories.map(({ id: categoryId, name, sort_order }) => ({ id: categoryId, name, sort_order }))}
            mutations={mutations}
            onClose={() => setSelectedId(null)}
          />
        )}
      </div>
    </section>
  )
}

function CategorySection({
  category,
  canEdit,
  mutations,
  selectedId,
  onSelect,
}: {
  category: MenuCategory
  canEdit: boolean
  mutations: MenuMutations
  selectedId: string | null
  onSelect: (id: string) => void
}) {
  return (
    <section aria-labelledby={`category-${category.id}`} className="flex flex-col gap-4 rounded-card bg-surface p-6 shadow-sm">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={`category-${category.id}`} className="text-xl font-bold">
          {category.name}
          <span className="ml-2 text-sm font-normal text-muted">{category.items.length} dishes</span>
        </h2>
        {canEdit && (
          <div className="flex items-center gap-4">
            <RenameCategory category={category} mutations={mutations} />
            <button
              type="button"
              onClick={() => mutations.deleteCategory.mutate(category.id)}
              disabled={mutations.deleteCategory.isPending}
              className="text-sm font-semibold text-error hover:underline disabled:opacity-60"
            >
              Delete category
            </button>
          </div>
        )}
      </header>

      {category.items.length === 0 ? (
        <p className="text-sm text-muted">No dishes in this category yet.</p>
      ) : (
        <ul className="divide-y divide-secondary/10">
          {category.items.map((item) => (
            <DishRow
              key={item.id}
              item={item}
              canEdit={canEdit}
              selected={item.id === selectedId}
              mutations={mutations}
              onSelect={() => onSelect(item.id)}
            />
          ))}
        </ul>
      )}

      {canEdit && <AddDishForm categoryId={category.id} mutations={mutations} />}
    </section>
  )
}

function DishRow({
  item,
  canEdit,
  selected,
  mutations,
  onSelect,
}: {
  item: MenuItem
  canEdit: boolean
  selected: boolean
  mutations: MenuMutations
  onSelect: () => void
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-4 py-3">
      <div className="flex min-w-0 flex-col">
        <span className="font-semibold">{item.name}</span>
        <span className="text-sm text-muted">
          {FOOD_TYPE_LABELS[item.food_type]} · ₹{item.base_price}
          {item.variants.length > 0 && ` · ${item.variants.length} variant${item.variants.length === 1 ? '' : 's'}`}
          {item.addon_groups.length > 0 &&
            ` · ${item.addon_groups.length} add-on group${item.addon_groups.length === 1 ? '' : 's'}`}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <StatusChip item={item} />
        {canEdit && (
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={item.is_available}
              disabled={mutations.updateItem.isPending}
              onChange={(event) =>
                mutations.updateItem.mutate({ itemId: item.id, input: { is_available: event.target.checked } })
              }
            />
            On menu
          </label>
        )}
        {canEdit && (
          <button
            type="button"
            onClick={onSelect}
            aria-pressed={selected}
            className={`rounded-lg border px-3.5 py-1.5 text-sm font-semibold transition ${
              selected ? 'border-primary bg-primary/10 text-primary-dark' : 'border-secondary/20 hover:bg-background'
            }`}
          >
            Edit
          </button>
        )}
      </div>
    </li>
  )
}

function StatusChip({ item }: { item: MenuItem }) {
  const label = item.orderable ? 'Orderable' : !item.is_available ? 'Off the menu' : 'Sold out'
  const tone = item.orderable ? 'bg-success/15 text-success' : 'bg-error/10 text-error'
  return <span className={`rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide ${tone}`}>{label}</span>
}

function RenameCategory({ category, mutations }: { category: MenuCategory; mutations: MenuMutations }) {
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(category.name)
  const valid = name.trim().length >= 2 && name.trim().length <= 60

  if (!editing) {
    return (
      <button type="button" onClick={() => setEditing(true)} className="text-sm font-semibold text-primary-dark hover:underline">
        Rename
      </button>
    )
  }
  return (
    <form
      className="flex items-center gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        if (!valid) return
        mutations.updateCategory.mutate(
          { categoryId: category.id, input: { name: name.trim() } },
          { onSuccess: () => setEditing(false) },
        )
      }}
    >
      <label className="sr-only" htmlFor={`rename-${category.id}`}>
        Category name
      </label>
      <input
        id={`rename-${category.id}`}
        value={name}
        onChange={(event) => setName(event.target.value)}
        className="rounded-lg border border-secondary/20 px-3 py-1.5 text-sm"
      />
      <button
        type="submit"
        disabled={!valid || mutations.updateCategory.isPending}
        className="text-sm font-semibold text-primary-dark disabled:opacity-60"
      >
        Save
      </button>
      <button type="button" onClick={() => setEditing(false)} className="text-sm text-muted">
        Cancel
      </button>
    </form>
  )
}

function AddCategoryForm({ mutations }: { mutations: MenuMutations }) {
  const [name, setName] = useState('')
  const valid = name.trim().length >= 2 && name.trim().length <= 60
  return (
    <form
      aria-label="Add a category"
      className="flex flex-wrap items-end gap-3 rounded-card bg-surface p-6 shadow-sm"
      onSubmit={(event) => {
        event.preventDefault()
        if (!valid) return
        mutations.createCategory.mutate({ name: name.trim() }, { onSuccess: () => setName('') })
      }}
    >
      <div className="flex min-w-[16rem] flex-1 flex-col gap-1.5">
        <label htmlFor="new-category" className="text-sm font-semibold">
          New category
        </label>
        <input
          id="new-category"
          value={name}
          placeholder="Starters"
          onChange={(event) => setName(event.target.value)}
          className="rounded-lg border border-secondary/20 bg-surface px-3.5 py-2.5"
        />
      </div>
      <button
        type="submit"
        disabled={!valid || mutations.createCategory.isPending}
        className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark disabled:opacity-60"
      >
        Add category
      </button>
    </form>
  )
}

function OperationErrors({ mutations }: { mutations: MenuMutations }) {
  const errors = [
    mutations.createCategory.error,
    mutations.updateCategory.error,
    mutations.deleteCategory.error,
    mutations.updateItem.error,
  ].filter(Boolean)
  if (errors.length === 0) return null
  return (
    <div role="alert" className="rounded-lg bg-error/10 px-4 py-3 text-sm text-error">
      {getErrorMessage(errors[0])}
    </div>
  )
}

function PageMessage({ children, tone }: { children: ReactNode; tone?: 'error' }) {
  return (
    <section className="mx-auto max-w-3xl px-4 py-16">
      <p role={tone === 'error' ? 'alert' : undefined} className={tone === 'error' ? 'text-error' : 'text-muted'}>
        {children}
      </p>
    </section>
  )
}
