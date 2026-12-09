import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import type { UserRole } from '@/api/types'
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

function PrivateRoute({ children, allowedRoles }: { children: React.ReactNode; allowedRoles?: UserRole[] }) {
  const { isAuthenticated, user, hasRole } = useAuthStore()

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (allowedRoles && user && !hasRole(allowedRoles)) {
    return <Navigate to="/unauthorized" replace />
  }

  return <>{children}</>
}

function App() {
  const { isAuthenticated, user, login, logout } = useAuthStore()
  const queryClient = useQueryClient()
  const [rehydrating, setRehydrating] = useState(true)

  useEffect(() => {
    window.localStorage.removeItem('pranaroute-auth')
    const abort = new AbortController()
    api.getMe(abort.signal)
      .then((session) => { if (!abort.signal.aborted) login(session) })
      .catch(() => { if (!abort.signal.aborted) logout() })
      .finally(() => { if (!abort.signal.aborted) setRehydrating(false) })
    return () => abort.abort()
  }, [login, logout])

  useEffect(() => api.onUnauthorized(() => {
    logout()
    queryClient.clear()
  }), [logout, queryClient])

  return (
    <div className="min-h-screen bg-gray-50">
      <DemoBanner />
      {rehydrating ? <p className="p-6 text-center" role="status">Checking session…</p> : isAuthenticated && user ? (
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