import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'BBB13.ru',
  description: 'Clothes Brand',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="ru" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  )
}
