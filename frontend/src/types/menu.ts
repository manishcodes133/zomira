/** Money is a decimal string from the API, e.g. "249.00". */
export type FoodType = 'veg' | 'non_veg' | 'egg'

export interface MenuVariant {
  id: string
  name: string
  price_delta: string
  is_available: boolean
  sort_order: number
}

export interface MenuAddon {
  id: string
  name: string
  price: string
  is_available: boolean
  sort_order: number
}

export interface MenuAddonGroup {
  id: string
  name: string
  min_select: number
  max_select: number
  sort_order: number
  addons: MenuAddon[]
}

export interface MenuInventory {
  quantity: number | null
  low_stock_threshold: number
}

export interface MenuItem {
  id: string
  food_category_id: string
  name: string
  description: string | null
  food_type: FoodType
  base_price: string
  image_url: string | null
  /** Manual switch (the "86" button). */
  is_available: boolean
  /** False when tracked stock is zero. */
  in_stock: boolean
  /** True only when switched on and in stock. This is what customers can order. */
  orderable: boolean
  sort_order: number
  inventory: MenuInventory | null
  variants: MenuVariant[]
  addon_groups: MenuAddonGroup[]
}

export interface MenuCategoryHeader {
  id: string
  name: string
  sort_order: number
}

export interface MenuCategory extends MenuCategoryHeader {
  items: MenuItem[]
}

export interface Menu {
  categories: MenuCategory[]
}

export interface ItemInput {
  food_category_id: string
  name: string
  description: string | null
  food_type: FoodType
  base_price: string
  is_available: boolean
  sort_order: number
}

export type ItemPatch = Partial<ItemInput>

export interface OptionInput {
  name: string
  sort_order?: number
}
