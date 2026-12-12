import {
  Bell,
  BriefcaseBusiness,
  ChevronDown,
  ClipboardList,
  FileText,
  GraduationCap,
  LayoutDashboard,
  UserRound,
  CircleUserRound,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react'
import { createElement, useEffect, useRef, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'
import { useAuth } from '../../hooks/useAuth.js'

const navigation = [
  {
    label: 'Dashboard',
    path: '/dashboard',
    icon: 'dashboard',
    available: true,
  },
  {
    label: 'Learning Hub',
    path: '/learning',
    icon: 'learning',
    available: true,
  },
  {
    label: 'Assessments & Mock Tests',
    path: '/assessments',
    icon: 'assessment',
    available: true,
  },
  {
    label: 'Jobs & Internships',
    path: '/jobs',
    icon: 'jobs',
    available: true,
  },
  {
    label: 'Resume Analyzer',
    path: '/resume',
    icon: 'resume',
    available: true,
  },
  {
    label: 'My Profile',
    path: '/profile',
    icon: 'profile',
    available: true,
  },
]

const navIcons = {
  dashboard: LayoutDashboard,
  learning: GraduationCap,
  assessment: ClipboardList,
  jobs: BriefcaseBusiness,
  resume: FileText,
  profile: UserRound,
}

export default function StudentLayout({
  children,
  title = 'Dashboard',
  student,
  pageState,
}) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const closeMobileRef = useRef(null)
  const { logout, user } = useAuth()
  const navigate = useNavigate()
  const authenticatedStudent = user
    ? {
        name: user.full_name || 'Student',
        initials: (user.full_name || 'Student')
          .split(' ')
          .map((part) => part[0])
          .join('')
          .slice(0, 2)
          .toUpperCase(),
      }
    : student || { name: 'Student', initials: 'ST' }

  useEffect(() => {
    if (!mobileOpen) return undefined
    closeMobileRef.current?.focus()
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') setMobileOpen(false)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [mobileOpen])

  async function handleLogout() {
    setProfileOpen(false)
    try {
      await logout()
      navigate('/login', { replace: true })
    } catch {
      navigate('/login', {
        replace: true,
        state: {
          message:
            'Your local session ended, but server logout could not be confirmed. Please try again before signing in.',
        },
      })
    }
  }

  return (
    <div
      className={`portal-shell ${collapsed ? 'portal-shell--collapsed' : ''}`}
    >
      {mobileOpen && (
        <button
          className="portal-overlay"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside
        className={`portal-sidebar ${mobileOpen ? 'portal-sidebar--open' : ''}`}
        aria-label="Student portal navigation"
      >
        <div className="portal-sidebar-head">
          <Link
            to="/dashboard"
            className="portal-brand"
            onClick={() => setMobileOpen(false)}
          >
            <img src={logo} alt="" />
            <span>{BRANDING.name}</span>
          </Link>
          <button
            type="button"
            className="portal-close-mobile"
            ref={closeMobileRef}
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          >
            <X aria-hidden="true" />
          </button>
        </div>
        <p className="portal-nav-label">Your workspace</p>
        <nav className="portal-nav">
          {navigation.map((item) =>
            item.available ? (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `portal-nav-item ${isActive ? 'is-active' : ''}`
                }
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
              >
                <span className="portal-nav-icon" aria-hidden="true">
                  {createElement(navIcons[item.icon], { size: 18 })}
                </span>
                <span>{item.label}</span>
              </NavLink>
            ) : (
              <button
                key={item.path}
                type="button"
                className="portal-nav-item portal-nav-item--disabled"
                disabled
                title="Upcoming in a future phase"
              >
                <span className="portal-nav-icon" aria-hidden="true">
                  {createElement(navIcons[item.icon], { size: 18 })}
                </span>
                <span>{item.label}</span>
                <small>Upcoming</small>
              </button>
            ),
          )}
        </nav>
        <div className="portal-sidebar-bottom">
          <button
            type="button"
            className="portal-nav-item portal-logout"
            onClick={handleLogout}
          >
            <LogOut aria-hidden="true" />
            <span>Logout</span>
          </button>
          <button
            type="button"
            className="portal-collapse-button"
            onClick={() => setCollapsed((value) => !value)}
          >
            <span>
              {collapsed ? (
                <PanelLeftOpen aria-hidden="true" />
              ) : (
                <PanelLeftClose aria-hidden="true" />
              )}
            </span>
            <span>{collapsed ? 'Expand sidebar' : 'Collapse sidebar'}</span>
          </button>
        </div>
      </aside>
      <div className="portal-main">
        <header className="portal-topbar">
          <div className="portal-topbar-start">
            <button
              type="button"
              className="portal-icon-button portal-mobile-toggle"
              aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}
            >
              <Menu aria-hidden="true" />
            </button>
            <button
              type="button"
              className="portal-icon-button portal-desktop-toggle"
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              onClick={() => setCollapsed((value) => !value)}
            >
              {collapsed ? (
                <PanelLeftOpen aria-hidden="true" />
              ) : (
                <PanelLeftClose aria-hidden="true" />
              )}
            </button>
            <div>
              <p className="portal-kicker">Student workspace</p>
              <h1>{title}</h1>
            </div>
          </div>
          <div className="portal-topbar-actions">
            <button
              type="button"
              className="portal-notification"
              aria-label="Notifications: demo state"
            >
              <Bell aria-hidden="true" />
              <span className="notification-dot" />
              <small>Demo</small>
            </button>
            <div className="portal-profile-wrap">
              <button
                type="button"
                className="portal-profile-button"
                aria-expanded={profileOpen}
                aria-haspopup="menu"
                onClick={() => setProfileOpen((value) => !value)}
              >
                <span className="student-avatar">
                  {authenticatedStudent.initials}
                </span>
                <span className="student-name">
                  {authenticatedStudent.name}
                </span>
                <ChevronDown aria-hidden="true" />
              </button>
              {profileOpen && (
                <div className="profile-menu" role="menu">
                  <Link
                    to="/profile"
                    role="menuitem"
                    onClick={() => setProfileOpen(false)}
                  >
                    <CircleUserRound aria-hidden="true" /> Profile
                  </Link>
                  <button type="button" role="menuitem" onClick={handleLogout}>
                    <LogOut aria-hidden="true" /> Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className="portal-content" data-preview-state={pageState}>
          {children}
        </main>
      </div>
    </div>
  )
}
