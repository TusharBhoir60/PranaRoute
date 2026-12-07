import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import App from '@/App'
import { useAuthStore } from '@/features/auth/store'

// Mock the auth store
vi.mock('@/features/auth/store', () => ({
  useAuthStore: vi.fn(),
}))

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders login page when not authenticated', () => {
    const mockUseAuthStore = vi.mocked(useAuthStore)
    mockUseAuthStore.mockReturnValue({
      user: null,
      isAuthenticated: false,
      login: vi.fn(),
      logout: vi.fn(),
      hasPermission: vi.fn(() => false),
      hasRole: vi.fn(() => false),
    } as any)

    render(<App />)

    expect(screen.getByText(/PranaRoute/i)).toBeInTheDocument()
    expect(screen.getByText(/Sign In/i)).toBeInTheDocument()
  })

  it('shows demo mode banner', () => {
    const mockUseAuthStore = vi.mocked(useAuthStore)
    mockUseAuthStore.mockReturnValue({
      user: null,
      isAuthenticated: false,
      login: vi.fn(),
      logout: vi.fn(),
      hasPermission: vi.fn(() => false),
      hasRole: vi.fn(() => false),
    } as any)

    render(<App />)

    expect(screen.getByText(/SYNTHETIC DEMO MODE/i)).toBeInTheDocument()
  })
})