import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { useAuth } from './state/auth'

// Rendering App's whole route tree is heavy, so the gate itself is imported.
import { RequireAuth } from './App'

function renderGate() {
  render(
    <MemoryRouter initialEntries={['/secret']}>
      <Routes>
        <Route path="/login" element={<div>login page</div>} />
        <Route path="/secret" element={<RequireAuth><div>secret</div></RequireAuth>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('RequireAuth', () => {
  beforeEach(() => {
    useAuth.setState({ isLoggedIn: false, loginExpired: false })
    localStorage.clear()
  })

  it('redirects to /login when not signed in', () => {
    renderGate()
    expect(screen.getByText('login page')).toBeInTheDocument()
  })

  it('no longer lets a device through because it was once in offline mode', () => {
    localStorage.setItem('autism-offline', JSON.stringify({ state: { offlineMode: true }, version: 0 }))
    renderGate()
    expect(screen.getByText('login page')).toBeInTheDocument()
  })

  it('does not pull the child out of a game when the login expires under them', () => {
    useAuth.setState({ isLoggedIn: true, loginExpired: true })
    renderGate()
    expect(screen.getByText('secret')).toBeInTheDocument()
  })
})
