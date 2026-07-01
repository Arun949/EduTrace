import { createContext, useContext, useState, useEffect } from 'react'
import { api } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('edutrace_token')
    if (token) {
      api.me()
        .then((res) => setUser(res.data))
        .catch(() => localStorage.removeItem('edutrace_token'))
        .finally(() => setLoading(false))
    } else {
      setLoading(false)
    }
  }, [])

  const login = async (email, password) => {
    const res = await api.login(email, password)
    localStorage.setItem('edutrace_token', res.data.access_token)
    setUser({ id: res.data.user_id, name: res.data.name, role: res.data.role, email })
    return res.data.role
  }

  const logout = () => {
    localStorage.removeItem('edutrace_token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
