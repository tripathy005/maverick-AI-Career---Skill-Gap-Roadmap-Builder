import { ArrowUpRight } from 'lucide-react'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'
import InstallAppButton from './InstallAppButton.jsx'

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="page-container footer-grid">
        <div>
          <a className="brand-lockup" href="#home">
            <img src={logo} alt="" className="brand-mark brand-mark--footer" />
            <span>{BRANDING.name}</span>
          </a>
          <p className="footer-slogan">{BRANDING.slogan}</p>
        </div>
        <div className="footer-links" aria-label="Footer navigation">
          <a href="#features">
            Features <ArrowUpRight aria-hidden="true" />
          </a>
          <a href="#how-it-works">
            How It Works <ArrowUpRight aria-hidden="true" />
          </a>
          <a href="/login">
            Login <ArrowUpRight aria-hidden="true" />
          </a>
          <InstallAppButton className="button button--secondary button--small" />
        </div>
      </div>
      <div className="page-container footer-bottom">
        <span>
          © {new Date().getFullYear()} {BRANDING.name}
        </span>
        <span>Built for students shaping what comes next.</span>
      </div>
    </footer>
  )
}
