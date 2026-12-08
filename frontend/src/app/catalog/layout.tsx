import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Каталог',
  description: 'Просмотр товаров',
}

export default function CatalogLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <div>{children}</div>
}
