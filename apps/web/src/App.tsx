import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import { useAuthStore } from '@/features/auth/store'
import { api } from '@/api/client'
import LoginPage from '@/pages/LoginPage'
import CrewDashboard from '@/features/crew/CrewDashboard'
import DispatchDashboard from '@/features/dispatch/DispatchDashboard'
import HospitalDashboard from '@/features/hospital/HospitalDashboard'
import AdminDashboard from '@/features/admin/AdminDashboard'
import DemoBanner from '@/components/DemoBanner'
import Layout from '@/components/Layout'
import { ErrorBoundary } from '@/components/ErrorBoundary'

function PrivateRoute({ children, allowedRoles }: { children: React.ReactNode; allowedRoles?: string[] }) {
  const { isAuthenticated, user, hasRole } = useAuthStore()

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (allowedRoles && user && !hasRole(allowedRoles as any)) {
    return <Navigate to="/unauthorized" replace />
  }

  return <>{children}</>
}

function App() {
  const { isAuthenticated, user, login } = useAuthStore()

  // Check auth on mount
  useEffect(() => {
    const checkAuth = async () => {
      if (isAuthenticated) return
      try {
        // Sync CSRF token from cookie before making requests
        api.syncCsrfTokenFromCookie()
        const response = await api.getMe()
        const user = (response as any).data?.user || (response as any).data
        if (user) {
          // In preview mode, getMe returns user without token
          // In backend mode, token is in cookie, not returned by getMe
          // For rehydration, we just need the user object; token will be in cookie
          login(user, '')
        }
      } catch {
        // Not authenticated
      }
    }
    checkAuth()
  }, [isAuthenticated, login])

  // Sync CSRF token on every mount (in case it was set by a previous response)
  useEffect(() => {
    api.syncCsrfTokenFromCookie()
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      <DemoBanner />
      {isAuthenticated && user ? (
        <Layout user={user}>
          <ErrorBoundary>
            <Routes>
              <Route
                path="/crew"
                element={
                  <PrivateRoute allowedRoles={['CREW']}>
                    <CrewDashboard />
                  </PrivateRoute>
                }
              />
              <Route
                path="/dispatch"
                element={
                  <PrivateRoute allowedRoles={['DISPATCH']}>
                    <DispatchDashboard />
                  </PrivateRoute>
                }
              />
              <Route
                path="/hospital"
                element={
                  <PrivateRoute allowedRoles={['HOSPITAL']}>
                    <HospitalDashboard />
                  </PrivateRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <PrivateRoute allowedRoles={['ADMIN']}>
                    <AdminDashboard />
                  </PrivateRoute>
                }
              />
              <Route path="/unauthorized" element={<div className="p-8 text-center">Unauthorized</div>} />
              <Route path="*" element={<Navigate to={getDefaultRoute(user.role)} replace />} />
            </Routes>
          </ErrorBoundary>
        </Layout>
      ) : (
        <LoginPage />
      )}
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
      return '/login'
  }
}

export default App