import { useState } from 'react'
import { Lock, LogIn } from 'lucide-react'
import { useStore } from '../context/StoreContext'

export default function StaffLoginCard() {
  const { loginStaff } = useStore()
  const [email, setEmail] = useState('manager.kano@meenah.ng')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (!email.trim() || !password) {
      setError('Enter your staff email and password.')
      return
    }
    setLoading(true)
    try {
      await loginStaff(email.trim(), password)
    } catch (err) {
      setError(err.message || 'Sign-in failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="panel-card" style={{ maxWidth: 440, margin: '28px auto' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
        <div className="brand-emblem" style={{ width: 40, height: 40 }}>
          <Lock size={19} />
        </div>
        <div>
          <h3 style={{ margin: 0, fontSize: '1.15rem' }}>Staff Operations Sign-In</h3>
          <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Connected to live FastAPI RBAC backend
          </div>
        </div>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="field-group">
          <label className="field-label" htmlFor="staff-email">
            Staff Email
          </label>
          <input
            id="staff-email"
            type="email"
            className="input-control"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="manager.kano@meenah.ng"
            autoComplete="username"
          />
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="staff-password">
            Password
          </label>
          <input
            id="staff-password"
            type="password"
            className="input-control"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter password"
            autoComplete="current-password"
          />
        </div>

        {error && (
          <div
            style={{
              background: 'var(--danger-soft)',
              color: 'var(--danger)',
              padding: '10px 12px',
              borderRadius: 10,
              fontSize: '0.82rem',
              fontWeight: 600,
              marginBottom: 14,
            }}
          >
            {error}
          </div>
        )}

        <button
          type="submit"
          className="btn btn-primary"
          style={{ width: '100%' }}
          disabled={loading}
        >
          <LogIn size={16} />
          {loading ? 'Signing in...' : 'Sign In to Staff Ops'}
        </button>
      </form>

      <div
        style={{
          marginTop: 16,
          paddingTop: 12,
          borderTop: '1px solid var(--border)',
          fontSize: '0.76rem',
          color: 'var(--text-muted)',
          lineHeight: 1.5,
        }}
      >
        <strong>Seeded dev emails:</strong> <code>admin@meenah.ng</code>,{' '}
        <code>manager.kano@meenah.ng</code>, <code>cashier.kano@meenah.ng</code>,{' '}
        <code>kitchen.kano@meenah.ng</code>
      </div>
    </div>
  )
}
