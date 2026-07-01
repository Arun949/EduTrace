import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { api } from '../api/client'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState('login') // 'login' | 'register'
  const [form, setForm] = useState({ email: '', password: '', name: '', role: 'teacher', student_code: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [codePreview, setCodePreview] = useState(null)   // {student_name} if code is valid
  const [codeChecking, setCodeChecking] = useState(false)

  const handleCodeBlur = async () => {
    const code = form.student_code.trim().toUpperCase()
    if (!code || form.role !== 'parent') return
    setCodeChecking(true)
    try {
      const res = await api.verifyCode(code)
      setCodePreview(res.data)
    } catch {
      setCodePreview(null)
    } finally {
      setCodeChecking(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      if (mode === 'register') {
        if (form.role === 'parent' && !form.student_code.trim()) {
          setError('Parent registration requires an invite code from your child\'s teacher.')
          setLoading(false)
          return
        }
        await api.register({
          ...form,
          student_code: form.student_code.trim().toUpperCase() || undefined,
        })
      }
      const role = await login(form.email, form.password)
      navigate(role === 'teacher' ? '/dashboard' : '/parent')
    } catch (err) {
      setError(err.response?.data?.detail || 'Something went wrong')
    } finally {
      setLoading(false)
    }
  }

  const inputCls = 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400'

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-indigo-50 to-blue-100">
      <div className="bg-white rounded-2xl shadow-lg p-8 w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-indigo-700">EduTrace</h1>
          <p className="text-gray-500 mt-1">AI-powered learning diagnostics</p>
        </div>

        <div className="flex rounded-lg overflow-hidden border border-gray-200 mb-6">
          {['login', 'register'].map((m) => (
            <button
              key={m}
              onClick={() => { setMode(m); setError(''); setCodePreview(null) }}
              className={`flex-1 py-2 text-sm font-medium transition-colors ${mode === m ? 'bg-indigo-600 text-white' : 'bg-white text-gray-600 hover:bg-gray-50'}`}
            >
              {m === 'login' ? 'Sign In' : 'Register'}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <>
              <input
                type="text"
                placeholder="Full name"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
                className={inputCls}
              />
              <select
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value, student_code: '' })}
                className={inputCls}
              >
                <option value="teacher">Teacher</option>
                <option value="parent">Parent (I have an invite code)</option>
              </select>

              {/* Parent invite code field */}
              {form.role === 'parent' && (
                <div>
                  <div className="relative">
                    <input
                      type="text"
                      placeholder="Invite code from teacher (e.g. A1B2C3D4)"
                      value={form.student_code}
                      onChange={(e) => {
                        setForm({ ...form, student_code: e.target.value.toUpperCase() })
                        setCodePreview(null)
                      }}
                      onBlur={handleCodeBlur}
                      required
                      maxLength={8}
                      className={`${inputCls} font-mono tracking-wider`}
                    />
                    {codeChecking && (
                      <span className="absolute right-3 top-2.5 text-xs text-gray-400 animate-pulse">Checking…</span>
                    )}
                  </div>
                  {codePreview && (
                    <p className="text-green-600 text-sm mt-1 flex items-center gap-1">
                      ✓ Linked to: <strong>{codePreview.student_name}</strong>
                    </p>
                  )}
                  {form.student_code.length === 8 && !codePreview && !codeChecking && (
                    <p className="text-red-500 text-sm mt-1">Invalid code — check with your child's teacher</p>
                  )}
                </div>
              )}
            </>
          )}

          <input
            type="email"
            placeholder="Email address"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            required
            className={inputCls}
          />
          <input
            type="password"
            placeholder="Password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
            className={inputCls}
          />
          {error && <p className="text-red-500 text-sm">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-indigo-600 text-white rounded-lg py-2.5 font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {loading ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>
      </div>
    </div>
  )
}
