import { useEffect } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import ForgotPassword from './pages/ForgotPassword.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Home from './pages/Home.jsx'
import Login from './pages/Login.jsx'
import ResetPassword from './pages/ResetPassword.jsx'
import Signup from './pages/Signup.jsx'
import { BRANDING } from './config/branding.js'
import './App.css'

export default function App() {
  useEffect(() => {
    document.title = BRANDING.name
  }, [])

  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/dashboard" element={<Dashboard />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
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
