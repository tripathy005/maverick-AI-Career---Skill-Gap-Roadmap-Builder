import { useCallback, useEffect, useState } from 'react'
import { Outlet, Route, Routes } from 'react-router-dom'
import ForgotPassword from './pages/ForgotPassword.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Home from './pages/Home.jsx'
import Login from './pages/Login.jsx'
import Learning from './pages/Learning.jsx'
import Jobs from './pages/Jobs.jsx'
import ResumeAnalyzer from './pages/ResumeAnalyzer.jsx'
import Profile from './pages/Profile.jsx'
import NotFound from './pages/NotFound.jsx'
import Assessments from './pages/Assessments.jsx'
import Onboarding from './pages/Onboarding.jsx'
import ResetPassword from './pages/ResetPassword.jsx'
import Signup from './pages/Signup.jsx'
import { BRANDING } from './config/branding.js'
import ProtectedRoute from './routes/ProtectedRoute.jsx'
import SessionLoader from './components/loading/SessionLoader.jsx'
import { useAuth } from './hooks/useAuth.js'
import './App.css'
import './features/studentProfile/studentProfile.css'

export default function App() {
  const [starting, setStarting] = useState(true)
  const finishStartup = useCallback(() => setStarting(false), [])
  useEffect(() => {
    document.title = BRANDING.name
  }, [])

  return (
    <Routes>
      <Route element={<ProtectedRoute starting={starting} onReady={finishStartup} />}>
        <Route path="/" element={<Home />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/onboarding" element={<Onboarding />} />
        <Route path="/learning" element={<Learning />} />
        <Route path="/assessments" element={<Assessments />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/resume" element={<ResumeAnalyzer />} />
        <Route path="/profile" element={<Profile />} />
      </Route>
      <Route element={<PublicEntry starting={starting} onReady={finishStartup} />}>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

function PublicEntry({ starting, onReady }) {
  const { status } = useAuth()
  const pending = starting && status === 'initializing'
  useEffect(() => {
    if (!pending) onReady()
  }, [pending, onReady])
  return pending ? <SessionLoader /> : <Outlet />
}
