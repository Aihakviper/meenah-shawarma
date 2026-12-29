import {
  ChefHat,
  FileText,
  Flame,
  MapPin,
  MessageSquareText,
  ShoppingBag,
  Store,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'

export default function Navbar({ activeTab, setActiveTab, onOpenCart }) {
  const { branches, activeBranchId, setActiveBranchId, cart, orders } = useStore()

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0)
  const pendingVerifications = orders.filter(
    (o) => o.branchId === activeBranchId && o.status === 'awaiting_verification',
  ).length

  return (
    <header className="top-nav">
      <div className="top-nav-inner">
        <div className="brand-mark" onClick={() => setActiveTab('storefront')}>
          <div className="brand-emblem">
            <Flame size={20} />
          </div>
          <div>
            <div className="brand-title">Meenah Shawarma</div>
            <div className="brand-sub">Flame-Grilled · Fast Delivery</div>
          </div>
        </div>

        <nav className="mode-pills" aria-label="Workspace Views">
          <button
            type="button"
            className={`mode-pill ${activeTab === 'storefront' ? 'active' : ''}`}
            onClick={() => setActiveTab('storefront')}
          >
            <Store size={15} />
            Storefront
          </button>
          <button
            type="button"
            className={`mode-pill ${activeTab === 'whatsapp' ? 'active' : ''}`}
            onClick={() => setActiveTab('whatsapp')}
          >
            <MessageSquareText size={15} />
            WhatsApp AI Link
          </button>
          <button
            type="button"
            className={`mode-pill ${activeTab === 'staff' ? 'active' : ''}`}
            onClick={() => setActiveTab('staff')}
          >
            <ChefHat size={15} />
            Staff Ops
            {pendingVerifications > 0 && <span className="pill-count">{pendingVerifications}</span>}
          </button>
          <button
            type="button"
            className={`mode-pill ${activeTab === 'catering' ? 'active' : ''}`}
            onClick={() => setActiveTab('catering')}
          >
            <FileText size={15} />
            Catering Invoice
          </button>
        </nav>

        <div className="nav-actions">
          <div className="branch-select-wrap" title="Switch active branch">
            <MapPin size={14} color="#f5b949" />
            <select
              className="branch-select"
              value={activeBranchId}
              onChange={(e) => setActiveBranchId(e.target.value)}
              aria-label="Select Branch"
            >
              {branches.map((branch) => (
                <option key={branch.id} value={branch.id}>
                  {branch.name}
                </option>
              ))}
            </select>
          </div>

          <button type="button" className="cart-trigger" onClick={onOpenCart}>
            <ShoppingBag size={16} />
            <span>Bag</span>
            <span className="cart-badge">{cartCount}</span>
          </button>
        </div>
      </div>
    </header>
  )
}
