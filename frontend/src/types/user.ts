export type UserRole = 'owner' | 'admin' | 'manager' | 'customer'

export type User = {
  id: string
  email: string
  phone?: string
  firstName: string
  lastName: string
  role: UserRole
  isActive: boolean
  createdAt: string
  updatedAt: string
}

export type LoginRequest = {
  login: string
  password: string
}

export type AuthResponse = {
  accessToken: string
  expiresAt: string
  user: User
}
