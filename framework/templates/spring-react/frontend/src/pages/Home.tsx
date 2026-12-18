import { useMe } from '../auth/me'

export default function Home() {
  const me = useMe()
  if (me === undefined) return <p>Loading…</p>
  if (me === null) return <p>Please sign in.</p>
  return (
    <section>
      <h1>Willkommen, {me.username}</h1>
      <p>Roles: {me.roles.join(', ')}</p>
    </section>
  )
}
