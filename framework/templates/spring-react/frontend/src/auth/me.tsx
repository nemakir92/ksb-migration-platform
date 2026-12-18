import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '../api/client'

export type Me = { username: string; roles: string[] }
const MeContext = createContext<Me | null | undefined>(undefined)

export function MeProvider({ children, value }: { children: ReactNode; value?: Me | null }) {
  const [me, setMe] = useState<Me | null | undefined>(value)
  useEffect(() => {
    if (value !== undefined) return
    api.GET('/api/me').then(r => setMe(r.data ?? null)).catch(() => setMe(null))
  }, [value])
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>
}

/** undefined while loading, null when not signed in. */
export const useMe = () => useContext(MeContext)

export function hasRole(me: Me | null | undefined, ...roles: string[]) {
  return !!me && roles.some(r => me.roles.includes(r))
}

/** Shows children only to the given roles (mirrors Mendix page and widget access). */
export function RequireRole({ roles, children, fallback = null }: { roles: string[]; children: ReactNode; fallback?: ReactNode }) {
  const me = useMe()
  return <>{hasRole(me, ...roles) ? children : fallback}</>
}
