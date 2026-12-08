import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Корзина',
  description: 'Корзина',
}

export default function CartLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <div>{children}</div>
}
