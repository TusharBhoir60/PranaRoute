import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { User, UserRole } from '@/api/types'

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  accessToken: string | null
  login: (user: User, token: string) => void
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
    'incident:events',
  ],
  ADMIN: [
    'incident:create',
    'incident:read',
    'incident:update',
    'incident:delete',
    'incident:rank',
    'incident:destination',
    'incident:request',
    'incident:diversion',
    'incident:vitals',
    'incident:arrive',
    'incident:handover',
    'incident:cancel',
    'incident:events',
    'hospital:read',
    'hospital:readiness',
    'request:read',
    'request:accept',
    'request:reject',
    'hold:renew',
    'hold:release',
    'admin:reset',
    'admin:simulation',
  ],
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      isAuthenticated: false,
      accessToken: null,

      login: (user: User, token: string) => set({ user, isAuthenticated: true, accessToken: token }),

      logout: () => set({ user: null, isAuthenticated: false, accessToken: null }),

      hasPermission: (permission: string) => {
        const { user } = get()
        if (!user) return false
        return ROLE_PERMISSIONS[user.role]?.includes(permission) ?? false
      },

      hasRole: (roles: UserRole[]) => {
        const { user } = get()
        if (!user) return false
        return roles.includes(user.role)
      },
    }),
    {
      name: 'pranaroute-auth',
      partialize: (state) => ({ user: state.user, isAuthenticated: state.isAuthenticated, accessToken: state.accessToken }),
    }
  )
)