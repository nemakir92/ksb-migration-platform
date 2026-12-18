import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MeProvider } from '../auth/me'
import Home from './Home'

describe('Home', () => {
  it('greets the signed-in user with their roles', () => {
    render(<MeProvider value={{ username: 'admin', roles: ['Administrator'] }}><Home /></MeProvider>)
    expect(screen.getByRole('heading')).toHaveTextContent('admin')
    expect(screen.getByText(/Administrator/)).toBeInTheDocument()
  })

  it('asks anonymous users to sign in', () => {
    render(<MeProvider value={null}><Home /></MeProvider>)
    expect(screen.getByText(/sign in/i)).toBeInTheDocument()
  })
})
