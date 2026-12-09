import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from '@/App'
import { api, ApiError } from '@/api/client'
import { useAuthStore } from '@/features/auth/store'

vi.mock('@/features/crew/CrewDashboard', () => ({
  default: () => <h1>Crew dashboard</h1>,
}))
vi.mock('@/features/dispatch/DispatchDashboard', () => ({
  default: () => <h1>Dispatch dashboard</h1>,
}))
vi.mock('@/features/hospital/HospitalDashboard', () => ({
  default: () => <h1>Hospital dashboard</h1>,
}))
vi.mock('@/features/admin/AdminDashboard', () => ({
  default: () => <h1>Admin dashboard</h1>,
}))

function renderApp(path = '/login') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('App', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    useAuthStore.getState().logout()
    vi.spyOn(api, 'getMe').mockRejectedValue(new ApiError('Not authenticated', 401, null))
  })

  it('renders login after checking the session', async () => {
    renderApp()

    expect(await screen.findByRole('button', { name: 'Sign In' })).toBeInTheDocument()
  })

  it('hides local fixed-password shortcuts when hosted WebSocket polling mode is active', async () => {
    vi.stubEnv('VITE_DISABLE_WEBSOCKET', 'true')
    try {
      renderApp()

      expect(await screen.findByRole('button', { name: 'Sign In' })).toBeInTheDocument()
      expect(screen.queryByText('demo123')).not.toBeInTheDocument()
      expect(screen.getByText(/private credentials initialized for this environment/i)).toBeInTheDocument()
    } finally {
      vi.unstubAllEnvs()
    }
  })

  it('shows demo mode before the server responds', () => {
    vi.mocked(api.getMe).mockImplementation(() => new Promise(() => {}))
    renderApp()

    expect(screen.getByText(/SYNTHETIC DEMO MODE/i)).toBeInTheDocument()
  })

  it('restores an authenticated deep link from the server session', async () => {
    vi.mocked(api.getMe).mockResolvedValue({
      id: 'synthetic-admin',
      login: 'admin',
      role: 'ADMIN',
      facility_id: null,
      active: true,
      created_at: '2026-12-08T00:00:00Z',
    })
    window.localStorage.setItem('pranaroute-auth', '{"state":{"isAuthenticated":true}}')
    renderApp('/admin')

    expect(await screen.findByRole('heading', { name: 'Admin dashboard' })).toBeInTheDocument()
    expect(window.localStorage.getItem('pranaroute-auth')).toBeNull()
  })

  it.each([
    ['CREW', '/crew', 'Crew dashboard'],
    ['DISPATCH', '/dispatch', 'Dispatch dashboard'],
    ['HOSPITAL', '/hospital', 'Hospital dashboard'],
    ['ADMIN', '/admin', 'Admin dashboard'],
  ] as const)('renders %s dashboard through Layout', async (role, path, heading) => {
    vi.mocked(api.getMe).mockResolvedValue({
      id: `synthetic-${role.toLowerCase()}`,
      login: role.toLowerCase(),
      role,
      facility_id: role === 'HOSPITAL' ? 'fac-1' : null,
      active: true,
      created_at: '2026-12-08T00:00:00Z',
    })
    renderApp(path)

    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
    expect(screen.getByRole('complementary', { name: 'Main navigation' })).toBeInTheDocument()
  })
})
