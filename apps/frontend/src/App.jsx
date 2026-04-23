import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

const fmtCost = v => v != null ? `$${Number(v).toFixed(2)}` : '—'
const fmtInt  = v => v != null ? Number(v).toLocaleString() : '—'

function App() {
  const [message, setMessage] = useState('Loading...')
  const [quotes, setQuotes] = useState(null)
  const [orders, setOrders] = useState(null)
  const navigate = useNavigate()

  // --- Create-quote form state ---
  const [quoteText, setQuoteText] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  // --- Recommend form state ---
  const [brief, setBrief] = useState('')
  const [recommending, setRecommending] = useState(false)
  const [recommendError, setRecommendError] = useState(null)
  const [recommendations, setRecommendations] = useState(null)
  const [recommendedFor, setRecommendedFor] = useState(null)

  const loadQuotes = () =>
    fetch('/api/quotes/')
      .then(res => res.json())
      .then(data => setQuotes(data))
      .catch(() => setQuotes([]))

  useEffect(() => {
    fetch('/api/time/')
      .then(res => res.json())
      .then(data => setMessage(data.message))
      .catch(() => setMessage('Failed to fetch from backend.'))

    loadQuotes()

    fetch('/api/orders/')
      .then(res => res.json())
      .then(data => setOrders(data))
      .catch(() => setOrders([]))
  }, [])

  const submitQuote = async (e) => {
    e.preventDefault()
    if (!quoteText.trim()) return
    setSubmitting(true)
    setError(null)
    try {
      const res = await fetch('/api/quotes/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: quoteText }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || body.error || `HTTP ${res.status}`)
      }
      const created = await res.json()
      setQuoteText('')
      await loadQuotes()
      navigate(`/quotes/${created.id}`)
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const submitBrief = async (e) => {
    e.preventDefault()
    if (!brief.trim()) return
    setRecommending(true)
    setRecommendError(null)
    try {
      const res = await fetch('/api/quotes/recommend/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: brief }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || body.error || `HTTP ${res.status}`)
      }
      const data = await res.json()
      setRecommendations(data.recommendations)
      setRecommendedFor(data.query)
    } catch (err) {
      setRecommendError(err.message)
    } finally {
      setRecommending(false)
    }
  }

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem' }}>
      <p style={{ color: '#888', fontSize: '0.9rem' }}>{message}</p>

      <h1>Recommend a quote</h1>
      <form onSubmit={submitBrief} style={{ marginBottom: '1rem' }}>
        <textarea
          value={brief}
          onChange={e => setBrief(e.target.value)}
          placeholder='Describe what you need, e.g. "3500 custom printed gift boxes for a promo campaign, under $2 each"'
          rows={3}
          style={{ width: '100%', padding: '0.6rem', fontFamily: 'inherit', fontSize: '0.95rem' }}
          disabled={recommending}
        />
        <div style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <button type="submit" disabled={recommending || brief.trim().length < 3}>
            {recommending ? 'Asking Claude...' : 'Recommend quotes'}
          </button>
          {recommendError && <span style={{ color: 'crimson' }}>Error: {recommendError}</span>}
        </div>
      </form>

      {recommendations !== null && (
        <div style={{ marginBottom: '2.5rem' }}>
          <p style={{ color: '#666', fontSize: '0.9rem', marginTop: 0 }}>
            For: <em>{recommendedFor}</em>
          </p>
          {recommendations.length === 0 ? (
            <div style={{ padding: '0.9rem', background: '#fff8e0', border: '1px solid #e8d878', borderRadius: '4px', fontSize: '0.95rem' }}>
              No quotes in the catalog fit this brief. Try loosening the constraints (MOQ, timeline, budget), or add a new quote that fits.
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '1rem' }}>
              {recommendations.map((r, i) => (
                <div
                  key={r.quote.id}
                  onClick={() => navigate(`/quotes/${r.quote.id}`)}
                  style={{
                    padding: '1rem',
                    border: '1px solid #ddd',
                    borderRadius: '4px',
                    cursor: 'pointer',
                    background: '#fafafa',
                  }}
                >
                  <div style={{ fontSize: '0.75rem', color: '#888', marginBottom: '0.3rem' }}>
                    #{i + 1} pick
                  </div>
                  <div style={{ fontWeight: 600, fontSize: '1.05rem' }}>
                    {r.quote.supplier_name} — {r.quote.product_name}
                  </div>
                  <div style={{ marginTop: '0.4rem', color: '#555', fontSize: '0.9rem' }}>
                    Unit {fmtCost(r.quote.unit_cost)} · MOQ {fmtInt(r.quote.minimum_order_quantity)} · Lead {r.quote.production_time != null ? `${r.quote.production_time} days` : '—'}
                  </div>
                  <div style={{ marginTop: '0.4rem', fontSize: '0.95rem' }}>
                    Min commit cost: <strong>{fmtCost(r.min_commit_cost)}</strong>
                  </div>
                  <div style={{ marginTop: '0.6rem', fontSize: '0.9rem', color: '#333', fontStyle: 'italic' }}>
                    Why this fits: {r.reason}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <h1>Create a quote from text</h1>
      <form onSubmit={submitQuote} style={{ marginBottom: '2rem' }}>
        <textarea
          value={quoteText}
          onChange={e => setQuoteText(e.target.value)}
          placeholder="Paste the supplier's email, WhatsApp message, or notes here..."
          rows={6}
          style={{ width: '100%', padding: '0.6rem', fontFamily: 'inherit', fontSize: '0.95rem' }}
          disabled={submitting}
        />
        <div style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <button type="submit" disabled={submitting || quoteText.trim().length < 10}>
            {submitting ? 'Extracting with Claude...' : 'Create quote'}
          </button>
          {error && <span style={{ color: 'crimson' }}>Error: {error}</span>}
        </div>
      </form>

      <h1>Quotes</h1>
      {quotes === null ? (
        <p>Loading quotes...</p>
      ) : quotes.length === 0 ? (
        <p>No quotes yet.</p>
      ) : (
        <table style={{ borderCollapse: 'collapse', width: '100%' }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '2px solid #ddd' }}>
              <th style={th}>Status</th>
              <th style={th}>Supplier</th>
              <th style={th}>Product</th>
              <th style={th}>Unit cost</th>
              <th style={th}>Created</th>
              <th style={th}>Updated</th>
            </tr>
          </thead>
          <tbody>
            {quotes.map(q => (
              <tr key={q.id} onClick={() => navigate(`/quotes/${q.id}`)} style={{ borderBottom: '1px solid #eee', cursor: 'pointer' }}>
                <td style={td}>{q.status}</td>
                <td style={td}>{q.supplier_name}</td>
                <td style={td}>{q.product_name}</td>
                <td style={td}>{q.unit_cost != null ? `$${Number(q.unit_cost).toFixed(2)}` : '—'}</td>
                <td style={td}>{new Date(q.created_at).toLocaleString()}</td>
                <td style={td}>{new Date(q.updated_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h1 style={{ marginTop: '2.5rem' }}>Orders</h1>
      {orders === null ? (
        <p>Loading orders...</p>
      ) : orders.length === 0 ? (
        <p>No orders yet.</p>
      ) : (
        <table style={{ borderCollapse: 'collapse', width: '100%' }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '2px solid #ddd' }}>
              <th style={th}>Order ID</th>
              <th style={th}>Product</th>
              <th style={th}>Supplier</th>
              <th style={th}>Units</th>
              <th style={th}>Unit Cost</th>
              <th style={th}>Created</th>
            </tr>
          </thead>
          <tbody>
            {orders.map(o => (
              <tr key={o.id} onClick={() => navigate(`/orders/${o.id}`)} style={{ borderBottom: '1px solid #eee', cursor: 'pointer' }}>
                <td style={td}>{o.id}</td>
                <td style={td}>{o.product_name}</td>
                <td style={td}>{o.supplier_name}</td>
                <td style={td}>{o.units ?? '—'}</td>
                <td style={td}>{o.unit_cost != null ? `$${Number(o.unit_cost).toFixed(2)}` : '—'}</td>
                <td style={td}>{new Date(o.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

const th = { padding: '0.6rem 1rem' }
const td = { padding: '0.6rem 1rem' }

export default App