import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

const links = [
  { label: 'Home', href: '#home' },
  { label: 'Features', href: '#features' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'About', href: '#benefits' },
]

export default function Navbar() {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <nav className="site-nav" aria-label="Primary navigation">
      <div className="page-container flex h-20 items-center justify-between gap-6">
        <a
          className="brand-lockup"
          href="#home"
          onClick={() => setIsOpen(false)}
        >
          <img src={logo} alt="" className="brand-mark brand-mark--nav" />
          <span>{BRANDING.name}</span>
        </a>
        <button
          type="button"
          className="mobile-menu-button"
          aria-expanded={isOpen}
          aria-controls="primary-menu"
          aria-label={isOpen ? 'Close navigation menu' : 'Open navigation menu'}
          onClick={() => setIsOpen((open) => !open)}
        >
          {isOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
        </button>
        <div
          id="primary-menu"
          className={`nav-menu ${isOpen ? 'nav-menu--open' : ''}`}
        >
          <div className="nav-links">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setIsOpen(false)}
              >
                {link.label}
              </a>
            ))}
          </div>
          <div className="nav-actions">
            <a
              className="button button--secondary button--small"
              href="#auth-pending"
            >
              Login
            </a>
            <a
              className="button button--primary button--small"
              href="#auth-pending"
            >
              Get Started
            </a>
          </div>
        </div>
      </div>
    </nav>
  )
}
