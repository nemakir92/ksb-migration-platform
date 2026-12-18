import type { ReactNode } from 'react'
import { useMe } from '../auth/me'

export default function Layout({ children }: { children: ReactNode }) {
  const me = useMe()
  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">{'{{APP_NAME}}'}</span>
        <span className="user">{me ? me.username : ''}</span>
      </header>
      <main className="content">{children}</main>
    </div>
  )
}
