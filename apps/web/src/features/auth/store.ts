import { create } from 'zustand'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/client'
import { User, UserRole } from '@/api/types'

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  login: (user: User) => void
  logout: () => void
  hasPermission: (permission: string) => boolean
  hasRole: (roles: UserRole[]) => boolean
}

const ROLE_PERMISSIONS: Record<UserRole, string[]> = {
  CREW: [
    'incident:create',
    'incident:read',
    'incident:update',
    'incident:rank',
    'incident:destination',
    'incident:request',
    'incident:diversion',
    'incident:vitals',
    'incident:arrive',
    'incident:cancel',
    'incident:events',
    'hospital:read',
    'request:read',
    'hold:release',
  ],
  DISPATCH: [
    'incident:create',
    'incident:read',
    'incident:update',
    'incident:rank',
    'incident:request',
    'incident:diversion',
    'incident:cancel',
    'incident:events',
    'hospital:read',
    'request:read',
  ],
  HOSPITAL: [
    'incident:read',
    'hospital:read',
    'hospital:readiness',
    'request:read',
    'request:accept',
    'request:reject',
    'hold:renew',
    'hold:release',
    'incident:handover',
  ],
  ADMIN: ['hospital:read', 'admin:reset', 'admin:simulation'],
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  isAuthenticated: false,

  login: (user: User) => set({ user, isAuthenticated: true }),
  logout: () => set({ user: null, isAuthenticated: false }),

  hasPermission: (permission: string) => {
    const { user } = get()
    return Boolean(user && ROLE_PERMISSIONS[user.role]?.includes(permission))
  },

  hasRole: (roles: UserRole[]) => {
    const { user } = get()
    return Boolean(user && roles.includes(user.role))
  },
}))

export function useSignOut() {
  const logout = useAuthStore((state) => state.logout)
  const queryClient = useQueryClient()
  return async () => {
    await api.logout()
    logout()
    queryClient.clear()
  }
}
