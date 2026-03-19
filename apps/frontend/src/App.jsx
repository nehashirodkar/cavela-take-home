import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

function App() {
  const [message, setMessage] = useState('Loading...')
  const [quotes, setQuotes] = useState(null)
  const [orders, setOrders] = useState(null)
  const navigate = useNavigate()

  useEffect(() => {
    fetch('/api/time/')
      .then(res => res.json())
      .then(data => setMessage(data.message))
      .catch(() => setMessage('Failed to fetch from backend.'))

    fetch('/api/quotes/')
      .then(res => res.json())
      .then(data => setQuotes(data))
      .catch(() => setQuotes([]))

    fetch('/api/orders/')
      .then(res => res.json())
      .then(data => setOrders(data))
      .catch(() => setOrders([]))
  }, [])

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem' }}>
      <p style={{ color: '#888', fontSize: '0.9rem' }}>{message}</p>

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
                <td style={td}>${Number(q.unit_cost).toFixed(2)}</td>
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
