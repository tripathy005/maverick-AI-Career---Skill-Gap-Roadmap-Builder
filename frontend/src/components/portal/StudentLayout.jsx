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
import InstallAppButton from '../common/InstallAppButton.jsx'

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
    label: 'Assessments',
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

const mobileSidebar = '(max-width: 820px)'

export default function StudentLayout({
  children,
  title = 'Dashboard',
  student,
  pageState,
}) {
  const [collapsed, setCollapsed] = useState(false)
  const [isMobile, setIsMobile] = useState(() => window.matchMedia(mobileSidebar).matches)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const closeMobileRef = useRef(null)
  const openMobileRef = useRef(null)
  const sidebarRef = useRef(null)
  const drawerOpen = isMobile && mobileOpen
  const desktopCollapsed = !isMobile && collapsed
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
    const media = window.matchMedia(mobileSidebar)
    function onResize(event) {
      setIsMobile(event.matches)
      if (!event.matches) setMobileOpen(false)
    }
    media.addEventListener('change', onResize)
    return () => media.removeEventListener('change', onResize)
  }, [])

  useEffect(() => {
    if (!drawerOpen) return undefined
    const opener = openMobileRef.current
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeMobileRef.current?.focus()
    return () => {
      document.body.style.overflow = previousOverflow
      if (opener?.isConnected) opener.focus({ preventScroll: true })
    }
  }, [drawerOpen])

  function handleDrawerKeyDown(event) {
    if (!drawerOpen) return
    if (event.key === 'Escape') {
      event.preventDefault()
      setMobileOpen(false)
    }
    if (event.key !== 'Tab') return
    const controls = sidebarRef.current.querySelectorAll('a[href], button:not(:disabled)')
    const first = controls[0]
    // Desktop collapse is hidden in the drawer.
    const last = sidebarRef.current.querySelector('.portal-logout')
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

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
      className={`portal-shell ${desktopCollapsed ? 'portal-shell--collapsed' : ''}`}
    >
      {drawerOpen && (
        <button
          type="button"
          className="portal-overlay"
          aria-hidden="true"
          tabIndex={-1}
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside
        id="student-navigation"
        ref={sidebarRef}
        className={`portal-sidebar ${drawerOpen ? 'portal-sidebar--open' : ''}`}
        role={drawerOpen ? 'dialog' : undefined}
        aria-modal={drawerOpen || undefined}
        inert={isMobile && !drawerOpen}
        aria-label="Student portal navigation"
        onKeyDown={handleDrawerKeyDown}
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
        <div className="portal-sidebar-navigation">
          <p className="portal-nav-label" id="workspace-navigation-label">Your workspace</p>
          <nav className="portal-nav" aria-labelledby={desktopCollapsed ? undefined : 'workspace-navigation-label'} aria-label={desktopCollapsed ? 'Your workspace' : undefined}>
          {navigation.map((item) =>
            item.available ? (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `portal-nav-item ${isActive ? 'is-active' : ''}`
                }
                onClick={() => setMobileOpen(false)}
                aria-label={item.label}
                title={desktopCollapsed ? item.label : undefined}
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
        </div>
        <div className="portal-sidebar-bottom">
          <InstallAppButton className="portal-nav-item" portal />
          <button
            type="button"
            className="portal-nav-item portal-logout"
            aria-label="Logout"
            onClick={handleLogout}
          >
            <LogOut aria-hidden="true" />
            <span>Logout</span>
          </button>
          <button
            type="button"
            className="portal-collapse-button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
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
      <div className="portal-main" inert={drawerOpen}>
        <header className="portal-topbar">
          <div className="portal-topbar-start">
            <button
              type="button"
              className="portal-icon-button portal-mobile-toggle"
              ref={openMobileRef}
              aria-label="Open navigation"
              aria-controls="student-navigation"
              aria-expanded={drawerOpen}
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
