import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Корзина',
  description: 'Оформление заказа',
}

export default function CheckoutLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <div>{children}</div>
}
