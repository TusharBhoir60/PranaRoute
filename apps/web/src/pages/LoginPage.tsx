import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { HeartPulse, AlertTriangle } from 'lucide-react'
import { useAuthStore } from '@/features/auth/store'
import { api } from '@/api/client'
import LoadingSpinner from '@/components/LoadingSpinner'

const DEMO_ACCOUNTS = [
  { login: 'crew1', password: 'demo123', role: 'Crew', description: 'Ambulance crew member' },
  { login: 'crew2', password: 'demo123', role: 'Crew', description: 'Ambulance crew member' },
  { login: 'dispatch1', password: 'demo123', role: 'Dispatch', description: 'Emergency dispatcher' },
  { login: 'hospital1', password: 'demo123', role: 'Hospital', description: 'ER charge nurse (City Cardiac Center)' },
  { login: 'hospital2', password: 'demo123', role: 'Hospital', description: 'ER charge nurse (Metro Heart Institute)' },
  { login: 'admin', password: 'demo123', role: 'Admin', description: 'System administrator' },
]

export default function LoginPage() {
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const loginUser = useAuthStore((state) => state.login)
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await api.login(login, password)
      loginUser(response.user, response.access_token)
      navigate(getDefaultRoute(response.user.role))
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Invalid credentials')
    } finally {
      setLoading(false)
    }
  }

  const handleDemoLogin = async (demoLogin: string, demoPassword: string) => {
    setLogin(demoLogin)
    setPassword(demoPassword)
    setError('')
    setLoading(true)

    try {
      const response = await api.login(demoLogin, demoPassword)
      loginUser(response.user, response.access_token)
      navigate(getDefaultRoute(response.user.role))
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Demo login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary-600 mb-4">
            <HeartPulse className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-3xl font-bold text-gray-900">PranaRoute</h1>
          <p className="text-gray-600 mt-2">Intelligent Emergency Routing Demo</p>
          <div className="mt-4 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-warning-50 text-warning-700 text-sm font-medium">
            <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
            Synthetic Demo Mode
          </div>
        </div>

        {/* Login Form */}
        <div className="card">
          <div className="card-body">
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div className="p-3 rounded-lg bg-danger-50 text-danger-700 text-sm" role="alert">
                  {error}
                </div>
              )}

              <div>
                <label htmlFor="login" className="label">Username</label>
                <input
                  id="login"
                  type="text"
                  value={login}
                  onChange={(e) => setLogin(e.target.value)}
                  className="input"
                  placeholder="Enter username"
                  required
                  disabled={loading}
                  autoComplete="username"
                />
              </div>

              <div>
                <label htmlFor="password" className="label">Password</label>
                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input"
                  placeholder="Enter password"
                  required
                  disabled={loading}
                  autoComplete="current-password"
                />
              </div>

              <button
                type="submit"
                className="btn-primary w-full btn-lg"
                disabled={loading}
              >
                {loading ? <LoadingSpinner size="sm" /> : 'Sign In'}
              </button>
            </form>
          </div>
        </div>

        {/* Demo Accounts */}
        <div className="mt-6 card">
          <div className="card-header">
            <h3 className="text-sm font-semibold text-gray-900">Demo Accounts</h3>
            <p className="text-xs text-gray-500 mt-1">Click to auto-fill and login</p>
          </div>
          <div className="card-body">
            <div className="grid gap-2">
              {DEMO_ACCOUNTS.map((account) => (
                <button
                  key={account.login}
                  type="button"
                  onClick={() => handleDemoLogin(account.login, account.password)}
                  disabled={loading}
                  className="btn-secondary text-left justify-start gap-3"
                >
                  <div className="w-8 h-8 rounded-lg bg-primary-100 flex items-center justify-center flex-shrink-0">
                    <HeartPulse className="w-5 h-5 text-primary-700" />
                  </div>
                  <div className="flex-1 text-left">
                    <p className="font-medium text-gray-900">{account.login}</p>
                    <p className="text-xs text-gray-500">{account.role} • {account.description}</p>
                  </div>
                  <p className="text-xs text-gray-400 font-mono">demo123</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function getDefaultRoute(role: string): string {
  switch (role) {
    case 'CREW':
      return '/crew'
    case 'DISPATCH':
      return '/dispatch'
    case 'HOSPITAL':
      return '/hospital'
    case 'ADMIN':
      return '/admin'
    default:
      return '/crew'
  }
}