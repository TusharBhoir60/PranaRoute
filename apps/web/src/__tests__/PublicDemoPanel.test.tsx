import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from '@/App'
import { api, ApiError } from '@/api/client'
import type { DemoOptionsResponse, User } from '@/api/types'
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

const MOCK_OPTIONS: DemoOptionsResponse = {
  enabled: true,
  roles: ['CREW', 'DISPATCH', 'HOSPITAL'],
  facilities: [
    { fixture_key: 'HOSP_001', display_name: 'City Cardiac Center' },
    { fixture_key: 'HOSP_002', display_name: 'Metro Heart Institute' },
  ],
  crews: ['Ambulance 101', 'Ambulance 102'],
  workspace_ttl_seconds: 7200,
}

function renderWithRouter(path = '/login') {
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

describe('PublicDemoPanel and workspace session UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    useAuthStore.getState().logout()
    vi.spyOn(api, 'getMe').mockRejectedValue(new ApiError('Not authenticated', 401, null))
    vi.spyOn(api, 'getDemoOptions').mockResolvedValue(MOCK_OPTIONS)
  })

  it('offers Crew, Hospital, and Dispatcher public demo entry without Admin', async () => {
    const startSpy = vi.spyOn(api, 'startDemoSession').mockResolvedValue({
      user: {
        id: 'pub-crew-1',
        login: 'demo_crew_abcde',
        role: 'CREW',
        facility_id: null,
        crew_id: 'crew-102',
        crew_label: 'Ambulance 102',
        is_public_demo: true,
        workspace_id: 'ws-1',
        workspace_code: 'ABCD-2345-EFGH',
        workspace_expires_at: '2026-12-10T14:00:00Z',
        active: true,
        created_at: '2026-12-10T12:00:00Z',
      },
    })

    renderWithRouter('/login')

    expect(await screen.findByRole('heading', { name: 'Public Interactive Demo' })).toBeInTheDocument()
    const crewBtn = screen.getByRole('button', { name: /^Crew\b/i })
    const hospBtn = screen.getByRole('button', { name: /^Hospital\b/i })
    const dispBtn = screen.getByRole('button', { name: /^Dispatcher\b/i })
    expect(crewBtn).toBeInTheDocument()
    expect(hospBtn).toBeInTheDocument()
    expect(dispBtn).toBeInTheDocument()

    // Ensure the public demo panel never exposes an Admin role option.
    const roleGroup = screen.getByRole('group', { name: 'Choose demo role' })
    expect(roleGroup).not.toHaveTextContent(/\bAdmin\b/)
    expect(within(roleGroup).queryByRole('button', { name: /admin/i })).not.toBeInTheDocument()
    expect(within(roleGroup).getAllByRole('button')).toHaveLength(3)

    const unitSelect = screen.getByLabelText('Ambulance unit')
    fireEvent.change(unitSelect, { target: { value: 'Ambulance 102' } })
    fireEvent.click(screen.getByRole('button', { name: 'Start Public Demo' }))

    await waitFor(() => {
      expect(startSpy).toHaveBeenCalledWith({
        role: 'CREW',
        workspace_code: undefined,
        facility_fixture_key: undefined,
        crew_label: 'Ambulance 102',
      })
    })

    expect(await screen.findByRole('heading', { name: 'Crew dashboard' })).toBeInTheDocument()
    expect(screen.getByTestId('workspace-code')).toHaveTextContent('ABCD-2345-EFGH')
    expect(screen.getByRole('button', { name: 'Copy Code' })).toBeInTheDocument()
  })

  it('supports joining an existing shared workspace as Hospital', async () => {
    const startSpy = vi.spyOn(api, 'startDemoSession').mockResolvedValue({
      user: {
        id: 'pub-hosp-1',
        login: 'demo_hospital_xyz',
        role: 'HOSPITAL',
        facility_id: 'fac-2',
        is_public_demo: true,
        workspace_id: 'ws-1',
        workspace_code: 'ABCD-2345-EFGH',
        workspace_expires_at: '2026-12-10T14:00:00Z',
        active: true,
        created_at: '2026-12-10T12:00:00Z',
      },
    })

    renderWithRouter('/login')

    fireEvent.click(await screen.findByRole('button', { name: 'Join Shared Workspace' }))
    fireEvent.change(screen.getByLabelText('Shared workspace code'), {
      target: { value: 'abcd-2345-efgh' },
    })
    fireEvent.click(screen.getByRole('button', { name: /^Hospital\b/i }))
    fireEvent.change(screen.getByLabelText('Hospital facility'), {
      target: { value: 'HOSP_002' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Join Demo Workspace' }))

    await waitFor(() => {
      expect(startSpy).toHaveBeenCalledWith({
        role: 'HOSPITAL',
        workspace_code: 'abcd-2345-efgh',
        facility_fixture_key: 'HOSP_002',
        crew_label: undefined,
      })
    })

    expect(await screen.findByRole('heading', { name: 'Hospital dashboard' })).toBeInTheDocument()
    expect(screen.getByTestId('workspace-code')).toHaveTextContent('ABCD-2345-EFGH')
  })

  it('blocks a public demo user from accessing the admin route', async () => {
    const demoUser: User = {
      id: 'pub-disp-1',
      login: 'demo_dispatch_123',
      role: 'DISPATCH',
      facility_id: null,
      is_public_demo: true,
      workspace_id: 'ws-9',
      workspace_code: 'WXYZ-6789-JKLM',
      workspace_expires_at: '2026-12-10T14:00:00Z',
      active: true,
      created_at: '2026-12-10T12:00:00Z',
    }
    vi.mocked(api.getMe).mockResolvedValue(demoUser)

    renderWithRouter('/admin')

    expect(await screen.findByText('Unauthorized')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Admin dashboard' })).not.toBeInTheDocument()
  })
})
