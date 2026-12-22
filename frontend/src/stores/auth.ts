import { create } from 'zustand'
import type { Clinic, User } from '../types'

type AuthState = { token: string | null; user: User | null; clinicId: string | null; role: string | null; clinic: Clinic | null; setSession: (data: { access_token: string; user: User; clinic_id: string; role: string }) => void; setClinic: (clinic: Clinic) => void; clear: () => void }
const stored = localStorage.getItem('carepilot-session')
export const useAuth = create<AuthState>((set) => ({
  ...(stored ? JSON.parse(stored) : { token: null, user: null, clinicId: null, role: null, clinic: null }),
  setSession: (data) => set((state) => { const next = { ...state, token: data.access_token, user: data.user, clinicId: data.clinic_id, role: data.role }; localStorage.setItem('carepilot-session', JSON.stringify(next)); return next }),
  setClinic: (clinic) => set((state) => { const next = { ...state, clinic }; localStorage.setItem('carepilot-session', JSON.stringify(next)); return next }),
  clear: () => { localStorage.removeItem('carepilot-session'); set({ token: null, user: null, clinicId: null, role: null, clinic: null }) },
}))
