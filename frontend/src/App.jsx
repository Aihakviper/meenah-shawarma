import { useState } from 'react'
import { CheckCircle2 } from 'lucide-react'
import CartDrawer from './components/CartDrawer'
import ModifierModal from './components/ModifierModal'
import Navbar from './components/Navbar'
import OrderTransferModal from './components/OrderTransferModal'
import { StoreProvider, useStore } from './context/StoreContext'
import CateringInvoicePage from './pages/CateringInvoicePage'
import StaffOpsPage from './pages/StaffOpsPage'
import StorefrontPage from './pages/StorefrontPage'
import WhatsAppDraftPage from './pages/WhatsAppDraftPage'

function getInitialRouteOrderCode() {
  const match = window.location.pathname.match(/^\/o\/([A-Za-z0-9-]+)$/)
  return match ? match[1].toUpperCase() : null
}

function AppContent() {
  const { toast } = useStore()
  const initialDraftCode = getInitialRouteOrderCode()
  const [activeTab, setActiveTab] = useState(initialDraftCode ? 'whatsapp' : 'storefront')
  const [selectedItem, setSelectedItem] = useState(null)
  const [cartOpen, setCartOpen] = useState(false)
  const [transferOrderCode, setTransferOrderCode] = useState(null)

  return (
    <div className="app-shell">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenCart={() => setCartOpen(true)}
      />

      <main style={{ flex: 1 }}>
        {activeTab === 'storefront' && (
          <StorefrontPage
            onSelectItem={setSelectedItem}
            onOpenCart={() => setCartOpen(true)}
            onOpenWhatsAppDemo={() => setActiveTab('whatsapp')}
            onOpenActiveOrder={(code) => setTransferOrderCode(code)}
          />
        )}

        {activeTab === 'whatsapp' && (
          <WhatsAppDraftPage
            initialOrderCode={initialDraftCode}
            onOrderConfirmed={(code) => setTransferOrderCode(code)}
          />
        )}

        {activeTab === 'staff' && <StaffOpsPage />}

        {activeTab === 'catering' && <CateringInvoicePage />}
      </main>

      {selectedItem && (
        <ModifierModal item={selectedItem} onClose={() => setSelectedItem(null)} />
      )}

      {cartOpen && (
        <CartDrawer
          onClose={() => setCartOpen(false)}
          onOrderCreated={(code) => setTransferOrderCode(code)}
        />
      )}

      {transferOrderCode && (
        <OrderTransferModal
          orderCode={transferOrderCode}
          onClose={() => setTransferOrderCode(null)}
          onJumpToStaff={() => setActiveTab('staff')}
        />
      )}

      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={17} color="#30d17b" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  )
}

export default function App() {
  return (
    <StoreProvider>
      <AppContent />
    </StoreProvider>
  )
}
