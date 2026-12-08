export type ProductStatus = 'draft' | 'active' | 'archived'

export type ProductVariant = {
  id: string
  sku: string
  size: string
  color: string
  stockQuantity: number
}

export type ProductImage = {
  id: string
  url: string
  alt: string
  isMain: boolean
  sortOrder: number
}

export type Product = {
  id: string
  name: string
  slug: string
  description: string
  priceInMinorUnits: number
  status: ProductStatus
  categoryId: string
  images: ProductImage[]
  variants: ProductVariant[]
  createdAt: string
  updatedAt: string
}
