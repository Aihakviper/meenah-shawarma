export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

export function formatNaira(amount) {
  const value = Number(amount || 0)
  return `₦${value.toLocaleString('en-NG', { maximumFractionDigits: 0 })}`
}

export function formatQty(value) {
  const num = Number(value || 0)
  return Number.isInteger(num) ? String(num) : num.toFixed(2).replace(/\.?0+$/, '')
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

export function resolveAssetUrl(path) {
  if (!path) return null
  if (path.startsWith('http://') || path.startsWith('https://') || path.startsWith('blob:')) {
    return path
  }
  if (path.startsWith('/uploads/') && API_BASE_URL) {
    return `${API_BASE_URL}${path}`
  }
  return path
}

async function parseError(response) {
  try {
    const body = await response.json()
    if (typeof body?.detail === 'string') return body.detail
    if (Array.isArray(body?.detail)) {
      return body.detail.map((e) => e.msg || JSON.stringify(e)).join('; ')
    }
    return JSON.stringify(body)
  } catch {
    return `Request failed (${response.status})`
  }
}

export async function apiRequest(path, { method = 'GET', token = null, body = null, isFormData = false } = {}) {
  if (!API_BASE_URL) {
    throw new Error('VITE_API_BASE_URL is not configured.')
  }
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body && !isFormData) headers['Content-Type'] = 'application/json'

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
  })

  if (!response.ok) {
    const message = await parseError(response)
    const err = new Error(message)
    err.status = response.status
    throw err
  }
  return response.json()
}

// --- Public Storefront & Orders ---
export const fetchBranches = () => apiRequest('/api/v1/branches')
export const fetchBranchMenu = (slug) => apiRequest(`/api/v1/branches/${slug}/menu`)
export const createPublicOrder = (payload) =>
  apiRequest('/api/v1/orders', { method: 'POST', body: payload })
export const fetchPublicOrder = (orderCode) => apiRequest(`/api/v1/orders/${orderCode}`)
export const confirmDraftOrder = (orderCode, payload) =>
  apiRequest(`/api/v1/orders/${orderCode}/confirm`, { method: 'PATCH', body: payload })
export const uploadReceiptFile = (orderCode, file) => {
  const form = new FormData()
  form.append('file', file)
  return apiRequest(`/api/v1/orders/${orderCode}/receipt`, {
    method: 'POST',
    body: form,
    isFormData: true,
  })
}

// --- Staff Auth ---
export const staffLogin = (email, password) =>
  apiRequest('/api/v1/auth/login', { method: 'POST', body: { email, password } })
export const fetchCurrentStaff = (token) => apiRequest('/api/v1/auth/me', { token })

// --- Staff Orders & Stock ---
export const fetchAdminOrders = (token, branchId = null) => {
  const qs = branchId ? `?branch_id=${encodeURIComponent(branchId)}` : ''
  return apiRequest(`/api/v1/admin/orders${qs}`, { token })
}
export const verifyAdminOrder = (token, orderId, approved, rejectionReason = null) =>
  apiRequest(`/api/v1/admin/orders/${orderId}/verify`, {
    method: 'POST',
    token,
    body: { approved, rejection_reason: rejectionReason },
  })
export const updateAdminOrderStatus = (token, orderId, status) =>
  apiRequest(`/api/v1/admin/orders/${orderId}/status`, {
    method: 'PATCH',
    token,
    body: { status },
  })
export const toggleBranchMenuStockApi = (token, branchId, itemId, isAvailable) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/stock/${itemId}`, {
    method: 'PATCH',
    token,
    body: { is_available: isAvailable },
  })

// --- Raw Material Inventory ---
export const fetchBranchInventory = (token, branchId, lowStockOnly = false) =>
  apiRequest(
    `/api/v1/admin/branches/${branchId}/inventory${lowStockOnly ? '?low_stock_only=true' : ''}`,
    { token },
  )
export const createBranchRawMaterial = (token, branchId, payload) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/inventory/items`, {
    method: 'POST',
    token,
    body: payload,
  })
export const recordInventoryMovementApi = (token, branchId, rawMaterialId, payload) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/inventory/${rawMaterialId}/movements`, {
    method: 'POST',
    token,
    body: payload,
  })
export const fetchInventoryMovements = (token, branchId, limit = 40) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/inventory/movements?limit=${limit}`, { token })

// --- Bulk Catering Invoices (Phase 2) ---
export const fetchCateringInvoices = (token, branchId = null) => {
  const qs = branchId ? `?branch_id=${encodeURIComponent(branchId)}` : ''
  return apiRequest(`/api/v1/admin/catering/invoices${qs}`, { token })
}
export const createCateringInvoiceApi = (token, payload) =>
  apiRequest('/api/v1/admin/catering/invoices', { method: 'POST', token, body: payload })
export const recordCateringPaymentApi = (token, invoiceId, paymentAmount) =>
  apiRequest(`/api/v1/admin/catering/invoices/${invoiceId}/payment`, {
    method: 'PATCH',
    token,
    body: { payment_amount: Number(paymentAmount) },
  })
export const getCateringInvoicePdfUrl = (invoiceNumber) =>
  `${API_BASE_URL}/api/v1/catering/invoices/${encodeURIComponent(invoiceNumber)}/pdf`

// --- AI WhatsApp Intake & Human Review (Phase 3) ---
export const fetchWhatsAppReviewLogs = (token, needsHumanReview = null) => {
  const qs =
    needsHumanReview !== null ? `?needs_human_review=${needsHumanReview ? 'true' : 'false'}` : ''
  return apiRequest(`/api/v1/admin/whatsapp/review${qs}`, { token })
}
export const resolveWhatsAppLogApi = (token, logId) =>
  apiRequest(`/api/v1/admin/whatsapp/logs/${logId}/resolve`, { method: 'PATCH', token })
export const simulateWhatsAppIntakeApi = (token, payload) =>
  apiRequest('/api/v1/admin/whatsapp/simulate', { method: 'POST', token, body: payload })

// --- Admin Management CRUD (Branches, Zones, Menu, Recipes, Staff) ---
export const fetchAdminBranches = (token) => apiRequest('/api/v1/admin/branches', { token })
export const createAdminBranch = (token, payload) =>
  apiRequest('/api/v1/admin/branches', { method: 'POST', token, body: payload })
export const updateAdminBranch = (token, branchId, payload) =>
  apiRequest(`/api/v1/admin/branches/${branchId}`, { method: 'PATCH', token, body: payload })
export const createDeliveryZoneApi = (token, branchId, payload) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/zones`, { method: 'POST', token, body: payload })
export const updateDeliveryZoneApi = (token, branchId, zoneId, payload) =>
  apiRequest(`/api/v1/admin/branches/${branchId}/zones/${zoneId}`, {
    method: 'PATCH',
    token,
    body: payload,
  })
export const fetchAdminMenuItems = (token) => apiRequest('/api/v1/admin/menu-items', { token })
export const createAdminMenuItem = (token, payload) =>
  apiRequest('/api/v1/admin/menu-items', { method: 'POST', token, body: payload })
export const updateAdminMenuItem = (token, itemId, payload) =>
  apiRequest(`/api/v1/admin/menu-items/${itemId}`, { method: 'PATCH', token, body: payload })
export const fetchMenuItemRecipe = (token, itemId) =>
  apiRequest(`/api/v1/admin/menu-items/${itemId}/recipe`, { token })
export const replaceMenuItemRecipe = (token, itemId, ingredients) =>
  apiRequest(`/api/v1/admin/menu-items/${itemId}/recipe`, {
    method: 'PUT',
    token,
    body: { ingredients },
  })
export const fetchAdminStaffUsers = (token) => apiRequest('/api/v1/admin/users', { token })
export const createAdminStaffUser = (token, payload) =>
  apiRequest('/api/v1/admin/users', { method: 'POST', token, body: payload })
export const updateAdminStaffUser = (token, userId, payload) =>
  apiRequest(`/api/v1/admin/users/${userId}`, { method: 'PATCH', token, body: payload })
