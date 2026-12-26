import { useState, FormEvent } from 'react'
import { PackageCheck } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('admin@ndrrescue.com')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      await login(email, password)
      navigate('/conversations')
    } catch {
      setError('Invalid email or password')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login min-h-dvh flex items-center justify-center p-5">
      <div className="bg-white p-8 sm:p-11 rounded-2xl shadow-xl w-full max-w-md">
        <div className="mb-6">
          <div className="flex items-center gap-2 font-bold mb-8"><PackageCheck className="bg-red-600 rounded-xl text-white p-2" size={40}/>NDR Rescue</div>
          <h1 className="text-3xl font-semibold tracking-tight">Sign in to your desk</h1>
          <p className="text-sm text-gray-500 mt-0.5">Manage failed deliveries and customer replies.</p>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="email">Email</label>
            <input
              id="email" autoComplete="username" type="email" value={email}
              onChange={e => setEmail(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-red-400 focus:border-transparent"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="password">Password</label>
            <input
              id="password" autoComplete="current-password" type="password" value={password}
              onChange={e => setPassword(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-red-400 focus:border-transparent"
              required
            />
          </div>
          {error && (
            <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>
          )}
          <button
            type="submit" disabled={loading}
            className="w-full bg-red-500 hover:bg-red-600 disabled:opacity-50 text-white font-medium py-2 rounded-lg text-sm transition"
          >
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <section className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm" aria-labelledby="demo-login">
          <h2 id="demo-login" className="font-semibold text-slate-900">Demo login</h2>
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-slate-600">
            <dt>Email</dt>
            <dd className="select-all break-all font-medium text-slate-900">admin@ndrrescue.com</dd>
            <dt>Password</dt>
            <dd className="select-all break-all font-mono text-slate-900">NDRAdmin2025!</dd>
          </dl>
        </section>
      </div>
    </div>
  )
}
