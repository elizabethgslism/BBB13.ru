export type OrderStatus =
  'pending' | 'confirmed' | 'processing' | 'shipped' | 'delivered' | 'cancelled'

export type PaymentStatus = 'pending' | 'paid' | 'failed' | 'refunded'

export type OrderItem = {
  id: string
  productId: string
  variantId: string
  productName: string
  sku: string
  size: string
  color: string
  imageUrl?: string
  priceInMinorUnits: number
  quantity: number
  totalInMinorUnits: number
}

export type DeliveryAddress = {
  country: string
  city: string
  street: string
  house: string
  apartment?: string
  postalCode?: string
}

export type Order = {
  id: string
  orderNumber: string
  userId?: string
  customerName: string
  customerPhone: string
  customerEmail?: string
  items: OrderItem[]
  subtotalInMinorUnits: number
  deliveryCostInMinorUnits: number
  totalInMinorUnits: number
  status: OrderStatus
  paymentStatus: PaymentStatus
  deliveryAddress: DeliveryAddress
  createdAt: string
  updatedAt: string
}
