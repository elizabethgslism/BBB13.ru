import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Админ панель',
  description: 'Админ панель',
}

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <div>{children}</div>
}
