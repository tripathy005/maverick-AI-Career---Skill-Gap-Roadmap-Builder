import { useEffect } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import Home from './pages/Home.jsx'
import { BRANDING } from './config/branding.js'
import './App.css'

export default function App() {
  useEffect(() => {
    document.title = BRANDING.name
  }, [])

  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route
        path="*"
        element={
          <main className="not-found">
            <h1>Page not found</h1>
            <Link to="/">Return to {BRANDING.name}</Link>
          </main>
        }
      />
    </Routes>
  )
}
