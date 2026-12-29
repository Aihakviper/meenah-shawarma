import { useMemo, useState } from 'react'
import {
  ArrowRight,
  Clock,
  Flame,
  MapPin,
  MessageSquareText,
  Plus,
  Search,
  ShoppingBag,
  Sparkles,
  Truck,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira } from '../services/api'

export default function StorefrontPage({
  onSelectItem,
  onOpenCart,
  onOpenWhatsAppDemo,
  onOpenActiveOrder,
}) {
  const { activeBranch, menu, isItemAvailable, cart, orders, activeOrderCode } = useStore()
  const [selectedCategory, setSelectedCategory] = useState('All')
  const [search, setSearch] = useState('')

  const categories = useMemo(
    () => ['All', ...Array.from(new Set(menu.map((item) => item.category)))],
    [menu],
  )

  const filteredMenu = useMemo(() => {
    return menu.filter((item) => {
      const matchCat = selectedCategory === 'All' || item.category === selectedCategory
      const q = search.trim().toLowerCase()
      const matchQuery =
        !q ||
        item.name.toLowerCase().includes(q) ||
        item.description.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q)
      return matchCat && matchQuery
    })
  }, [menu, selectedCategory, search])

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0)
  const cartSubtotal = cart.reduce((sum, item) => sum + item.lineTotal, 0)
  const activeOrder = orders.find((o) => o.orderCode === activeOrderCode)

  const featuredItem = menu[0] || null
  const minZoneFee =
    activeBranch.deliveryZones.length > 0
      ? Math.min(...activeBranch.deliveryZones.map((z) => z.fee))
      : 0

  return (
    <div>
      {/* Hero Banner */}
      <section className="hero-section">
        <div className="container hero-grid">
          <div>
            <div className="hero-eyebrow">
              <span className="live-dot" />
              <span>{activeBranch.hours}</span>
            </div>

            <h1 className="hero-title">
              Flame-Grilled <span>Meenah Shawarma</span>, Delivered Hot in Minutes.
            </h1>

            <p className="hero-desc">
              Skip missed DMs and slow back-and-forth. Customize your wrap, pick your exact{' '}
              <strong>{activeBranch.state}</strong> delivery zone, transfer directly to our branch
              account, and track your order straight from the grill.
            </p>

            <div className="hero-cta-row">
              <a href="#menu-grid" className="btn btn-primary">
                Order Now <ArrowRight size={17} />
              </a>
              <button type="button" className="btn btn-ghost-light" onClick={onOpenWhatsAppDemo}>
                <MessageSquareText size={17} /> Try WhatsApp AI Link
              </button>
              {activeOrder && (
                <button
                  type="button"
                  className="btn btn-ghost-light"
                  style={{ borderColor: '#f5b949', color: '#f8c668' }}
                  onClick={() => onOpenActiveOrder(activeOrder.orderCode)}
                >
                  Track {activeOrder.orderCode}
                </button>
              )}
            </div>

            <div className="hero-meta-strip">
              <div className="hero-meta-item">
                <MapPin size={15} color="#f5b949" />
                <span>
                  Branch: <strong>{activeBranch.name}</strong>
                </span>
              </div>
              <div className="hero-meta-item">
                <Truck size={15} color="#f5b949" />
                <span>
                  Zones from <strong>{formatNaira(minZoneFee)}</strong>
                </span>
              </div>
              <div className="hero-meta-item">
                <Sparkles size={15} color="#f5b949" />
                <span>
                  <strong>Direct Bank Transfer</strong> Verified Fast
                </span>
              </div>
            </div>
          </div>

          {featuredItem && (
            <div className="hero-visual">
              <div className="hero-image-card">
                <img
                  src={featuredItem.image}
                  alt={featuredItem.name}
                  onError={(e) => {
                    e.currentTarget.style.display = 'none'
                  }}
                />
                <div className="hero-floating-card">
                  <div>
                    <div className="hero-float-label">
                      <Flame size={12} style={{ display: 'inline', verticalAlign: '-2px' }} /> Most Ordered Today
                    </div>
                    <div className="hero-float-name">{featuredItem.name}</div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    disabled={!isItemAvailable(featuredItem.id)}
                    onClick={() => onSelectItem(featuredItem)}
                  >
                    {isItemAvailable(featuredItem.id)
                      ? `Add · ${formatNaira(featuredItem.basePrice)}`
                      : 'Sold Out'}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Menu Section */}
      <section className="menu-section" id="menu-grid">
        <div className="container">
          {/* Transparent Location-Based Delivery Pricing Strip */}
          <div className="zone-strip">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Truck size={19} color="var(--accent)" />
              <div>
                <div style={{ fontWeight: 800, fontSize: '0.9rem' }}>
                  {activeBranch.state} Delivery Zone Rates
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  Exact transparent rider fee auto-applied at checkout (or free kitchen pickup)
                </div>
              </div>
            </div>
            <div className="zone-chips">
              {activeBranch.deliveryZones.map((zone) => (
                <span key={zone.id} className="zone-chip">
                  {zone.name}: <strong>{formatNaira(zone.fee)}</strong>
                </span>
              ))}
            </div>
          </div>

          {/* Categories + Search */}
          <div className="toolbar">
            <div className="category-tabs">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  className={`cat-tab ${selectedCategory === cat ? 'active' : ''}`}
                  onClick={() => setSelectedCategory(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>

            <div className="search-box">
              <Search size={16} color="var(--text-muted)" />
              <input
                type="text"
                placeholder="Search beef, cheese, zobo..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          {/* Menu Grid */}
          <div className="menu-grid">
            {filteredMenu.map((item) => {
              const available = isItemAvailable(item.id)
              return (
                <article key={item.id} className={`menu-card ${!available ? 'sold-out' : ''}`}>
                  <div className="menu-card-media">
                    <img
                      src={item.image}
                      alt={item.name}
                      loading="lazy"
                      onError={(e) => {
                        e.currentTarget.style.display = 'none'
                      }}
                    />
                    <div className="card-badges">
                      {item.tag ? (
                        <span className="badge badge-gold">{item.tag}</span>
                      ) : (
                        <span />
                      )}
                      {available ? (
                        <span className="badge badge-dark">
                          <Clock size={12} /> {item.prepMins} mins
                        </span>
                      ) : (
                        <span className="badge badge-danger">SOLD OUT</span>
                      )}
                    </div>
                  </div>

                  <div className="menu-card-body">
                    <div className="menu-card-cat">{item.category}</div>
                    <h3 className="menu-card-title">{item.name}</h3>
                    <p className="menu-card-desc">{item.description}</p>

                    <div className="menu-card-footer">
                      <span className="price-tag">{formatNaira(item.basePrice)}</span>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        disabled={!available}
                        onClick={() => onSelectItem(item)}
                      >
                        {available ? (
                          <>
                            <Plus size={15} /> Customize
                          </>
                        ) : (
                          'Unavailable'
                        )}
                      </button>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        </div>
      </section>

      {/* Mobile Floating Cart Bar */}
      {cartCount > 0 && (
        <div className="mobile-cart-bar" onClick={onOpenCart}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span className="cart-badge">{cartCount}</span>
            <span style={{ fontWeight: 700, fontSize: '0.9rem' }}>View Bag &amp; Checkout</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 800 }}>
            <ShoppingBag size={16} />
            {formatNaira(cartSubtotal)}
          </div>
        </div>
      )}
    </div>
  )
}
