import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Товар',
  description: 'Просмотр товара',
}

export default function ProductLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <div>{children}</div>
}
