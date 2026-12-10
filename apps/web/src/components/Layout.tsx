import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Menu, X, LogOut, User, Shield, MapPin, HeartPulse, Settings, Copy, Check } from 'lucide-react'
import { useState } from 'react'
import { useSignOut } from '@/features/auth/store'
import { UserRole } from '@/api/types'
import { ConnectionStatusIndicator, StaleDataBanner, ConnectionModeToggle } from './ConnectionStatus'

interface LayoutProps {
  user: {
    id: string
    login: string
    role: UserRole
    facility_id: string | null
    is_public_demo?: boolean
    workspace_code?: string | null
    workspace_expires_at?: string | null
  }
  children: React.ReactNode
}

const ROLE_NAV: Record<UserRole, { path: string; label: string; icon: React.ReactNode }[]> = {
  CREW: [
    { path: '/crew', label: 'Dashboard', icon: <HeartPulse className="w-5 h-5" /> },
  ],
  DISPATCH: [
    { path: '/dispatch', label: 'Dashboard', icon: <MapPin className="w-5 h-5" /> },
  ],
  HOSPITAL: [
    { path: '/hospital', label: 'Dashboard', icon: <Shield className="w-5 h-5" /> },
  ],
  ADMIN: [
    { path: '/admin', label: 'Dashboard', icon: <Settings className="w-5 h-5" /> },
  ],
}

export default function Layout({ user, children }: LayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [userMenuOpen, setUserMenuOpen] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const signOut = useSignOut()
  const [signOutError, setSignOutError] = useState('')
  const [copiedCode, setCopiedCode] = useState(false)

  const handleCopyWorkspaceCode = async () => {
    if (!user.workspace_code || !navigator.clipboard?.writeText) return
    try {
      await navigator.clipboard.writeText(user.workspace_code)
      setCopiedCode(true)
      window.setTimeout(() => setCopiedCode(false), 2000)
    } catch {
      setCopiedCode(false)
    }
  }

  const handleLogout = async () => {
    setSignOutError('')
    try {
      await signOut()
      navigate('/login')
    } catch {
      setSignOutError('Could not sign out. Check your connection and retry.')
    }
  }

  const navItems = ROLE_NAV[user.role] || []

  return (
    <div className="min-h-screen flex">
      {/* Mobile sidebar backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 shrink-0 bg-white border-r border-gray-200 lg:visible lg:sticky lg:top-0 lg:h-screen lg:self-start lg:translate-x-0 ${
          sidebarOpen ? 'visible translate-x-0' : 'invisible -translate-x-full'
        }`}
        id="main-navigation"
        aria-label="Main navigation"
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="p-4 border-b border-gray-200 flex justify-between items-start">
            <div>
              <p className="text-xl font-bold text-primary-700">PranaRoute</p>
              <p className="text-xs text-gray-500 mt-1">Synthetic Demo</p>
            </div>
            <button className="btn-ghost lg:hidden" onClick={() => setSidebarOpen(false)} aria-label="Close menu">
              <X size={18} />
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 p-4 space-y-1 overflow-y-auto" role="navigation" aria-label="Main">
            {navItems.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-primary-50 text-primary-700'
                      : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
                  }`
                }
                onClick={() => setSidebarOpen(false)}
              >
                {item.icon}
                {item.label}
              </NavLink>
            ))}
          </nav>

          {/* User info */}
          <div className="p-4 border-t border-gray-200">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                <User className="w-5 h-5 text-primary-700" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 truncate">{user.login}</p>
                <p className="text-xs text-gray-500 capitalize">
                  {user.is_public_demo ? `Public Demo · ${user.role.toLowerCase()}` : user.role.toLowerCase()}
                </p>
              </div>
            </div>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="sticky top-0 z-30 bg-white border-b border-gray-200">
          <div className="flex items-center justify-between min-h-[4rem] py-2 px-3 gap-2 sm:px-4 sm:gap-4">
            {/* Mobile menu button */}
            <button
              className="lg:hidden p-2 rounded-lg text-gray-600 hover:bg-gray-100"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
              aria-expanded={sidebarOpen}
              aria-controls="main-navigation"
            >
              <Menu className="w-6 h-6" />
            </button>

            {/* Page title */}
            <h2 className="text-lg font-semibold text-gray-900 lg:ml-4 flex-1 truncate">
              {navItems.find((n) => n.path === location.pathname)?.label || 'Dashboard'}
            </h2>

            {/* Connection status & mode toggle */}
            <div className="flex items-center gap-2 shrink-0">
              <ConnectionStatusIndicator />
              <ConnectionModeToggle />
            </div>

            {/* User menu */}
            <div className="relative">
              <button
                className="flex items-center gap-2 p-1.5 rounded-lg hover:bg-gray-100"
                onClick={() => setUserMenuOpen(!userMenuOpen)}
                aria-expanded={userMenuOpen}
                aria-label="Account menu"
              >
                <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                  <User className="w-5 h-5 text-primary-700" />
                </div>
                <span className="hidden sm:block text-sm font-medium text-gray-700">{user.login}</span>
              </button>

              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 py-1 z-50">
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-700 hover:bg-gray-100"
                  >
                    <LogOut className="w-4 h-4" />
                    Sign out
                  </button>
                  {signOutError && <p className="px-3 py-2 text-sm text-danger-700" role="alert">{signOutError}</p>}
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Shared Public Demo Workspace Bar */}
        {user.is_public_demo && user.workspace_code && (
          <section
            aria-label="Public demo workspace"
            className="bg-primary-50 border-b border-primary-200 px-3 py-2 sm:px-4 flex flex-wrap items-center justify-between gap-2 text-xs text-primary-900"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">Isolated Public Demo Workspace</span>
              <span className="text-primary-700">·</span>
              <span>
                Share code:{' '}
                <code data-testid="workspace-code" className="font-mono font-semibold bg-white px-1.5 py-0.5 rounded border border-primary-200">
                  {user.workspace_code}
                </code>
              </span>
              {user.workspace_expires_at && (
                <>
                  <span className="text-primary-700">·</span>
                  <span>Expires {new Date(user.workspace_expires_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                </>
              )}
            </div>
            <button
              type="button"
              onClick={handleCopyWorkspaceCode}
              className="btn-secondary btn-sm text-xs inline-flex items-center gap-1"
            >
              {copiedCode ? <Check className="w-3.5 h-3.5 text-success-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copiedCode ? 'Copied' : 'Copy Code'}
            </button>
          </section>
        )}

        {/* Stale data banner */}
        <StaleDataBanner onRefresh={() => window.location.reload()} />

        {/* Content */}
        <main className="flex-1 p-4 lg:p-6 overflow-auto">
          {children}
        </main>
      </div>
    </div>
  )
}