import {
  Bell,
  ChevronDown,
  CircleUserRound,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

const navigation = [
  {
    label: 'Dashboard',
    path: '/dashboard',
    icon: 'dashboard',
    available: true,
  },
  { label: 'Learning Hub', path: '/learning', icon: 'learning' },
  {
    label: 'Assessments & Mock Tests',
    path: '/assessments',
    icon: 'assessment',
  },
  { label: 'Jobs & Internships', path: '/jobs', icon: 'jobs' },
  { label: 'Resume Analyzer', path: '/resume', icon: 'resume' },
  { label: 'My Profile', path: '/profile', icon: 'profile' },
]

const navIcons = {
  dashboard: '▦',
  learning: '▤',
  assessment: '✓',
  jobs: '⌁',
  resume: '▧',
  profile: '○',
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
  const [notice, setNotice] = useState('')

  function handleLogout() {
    setProfileOpen(false)
    setNotice(
      'Preview only: logout will be connected to the authentication service later.',
    )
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
              >
                <span className="portal-nav-icon" aria-hidden="true">
                  {navIcons[item.icon]}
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
                  {navIcons[item.icon]}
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
                <span className="student-avatar">{student.initials}</span>
                <span className="student-name">{student.name}</span>
                <ChevronDown aria-hidden="true" />
              </button>
              {profileOpen && (
                <div className="profile-menu" role="menu">
                  <Link
                    to="/dashboard"
                    role="menuitem"
                    onClick={() => setProfileOpen(false)}
                  >
                    <CircleUserRound aria-hidden="true" /> Profile preview
                  </Link>
                  <button type="button" role="menuitem" onClick={handleLogout}>
                    <LogOut aria-hidden="true" /> Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        {notice && (
          <div className="portal-notice" role="status">
            {notice}
            <button type="button" onClick={() => setNotice('')}>
              Dismiss
            </button>
          </div>
        )}
        <main className="portal-content" data-preview-state={pageState}>
          {children}
        </main>
      </div>
    </div>
  )
}
