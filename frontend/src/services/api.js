const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export function formatNaira(amount) {
  const value = Number(amount || 0)
  return `₦${value.toLocaleString('en-NG', { maximumFractionDigits: 0 })}`
}

export function generateOrderCode() {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  let out = 'MS-'
  for (let i = 0; i < 6; i += 1) {
    out += chars[Math.floor(Math.random() * chars.length)]
  }
  return out
}

export function generateInvoiceNumber() {
  const year = new Date().getFullYear()
  const seq = String(Math.floor(1000 + Math.random() * 9000))
  return `INV-MS-${year}-${seq}`
}

export async function apiRequest(path, options = {}) {
  if (!API_BASE) {
    throw new Error('Running in standalone interactive demo mode (no VITE_API_BASE_URL configured).')
  }
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Request failed (${response.status})`)
  }
  return response.json()
}
