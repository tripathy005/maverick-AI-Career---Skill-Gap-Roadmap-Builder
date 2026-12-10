import {
  ArrowRight,
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  GraduationCap,
  Lightbulb,
  PlayCircle,
  Sparkles,
  Target,
  TrendingUp,
} from 'lucide-react'
import FeatureCard from '../common/FeatureCard.jsx'
import SectionHeading from '../common/SectionHeading.jsx'
import { BRANDING } from '../../config/branding.js'

const features = [
  [
    'AI-powered skill-gap analysis',
    'See the skills between where you are today and the career you want.',
    Sparkles,
    'orange',
  ],
  [
    'Personalized career roadmaps',
    'Turn a career goal into a clear, achievable learning path.',
    Target,
    'blue',
  ],
  [
    'Learning recommendations',
    'Find relevant YouTube videos and courses for your next skill.',
    PlayCircle,
    'orange',
  ],
  [
    'Skill assessments and mock tests',
    'Practice with structured checks that help you build confidence.',
    ClipboardCheck,
    'blue',
  ],
  [
    'Jobs and internship recommendations',
    'Explore opportunity categories aligned with your growing skill set.',
    BriefcaseBusiness,
    'orange',
  ],
  [
    'AI-assisted resume analysis',
    'Get guidance on presenting your strengths for future applications.',
    FileSearch,
    'blue',
  ],
  [
    'Progress tracking',
    'Keep your learning momentum visible with simple progress insights.',
    TrendingUp,
    'orange',
  ],
]

const steps = [
  [
    '01',
    'Create an account',
    'Set up your personal learning space when authentication is available.',
  ],
  [
    '02',
    'Choose a career goal',
    'Tell us which direction you want to explore.',
  ],
  [
    '03',
    'Assess existing skills',
    'Reflect on your current strengths and experience.',
  ],
  [
    '04',
    'Receive your roadmap',
    'Get a structured view of the skills to develop next.',
  ],
  [
    '05',
    'Learn and improve',
    'Follow resources and practice at your own pace.',
  ],
  [
    '06',
    'Prepare for opportunities',
    'Build career readiness with visible, steady progress.',
  ],
]

export function HeroSection() {
  return (
    <section id="home" className="hero-section">
      <div className="page-container hero-grid">
        <div className="hero-copy">
          <p className="eyebrow">Career clarity, one skill at a time</p>
          <h1>
            Discover your potential. Build your skills. Shape your career.
          </h1>
          <p className="hero-description">
            Identify your skill gaps, follow personalized learning roadmaps and
            prepare for your dream job with {BRANDING.name}.
          </p>
          <div className="hero-actions">
            <a className="button button--primary" href="#auth-pending">
              Get Started <ArrowRight aria-hidden="true" />
            </a>
            <a className="button button--secondary" href="#features">
              Explore Features
            </a>
          </div>
          <p className="hero-note">
            <CheckCircle2 aria-hidden="true" /> Built for students, early-career
            developers and career changers.
          </p>
        </div>
        <DashboardIllustration />
      </div>
    </section>
  )
}

function DashboardIllustration() {
  return (
    <div
      className="dashboard-wrap"
      aria-label="Demonstration dashboard illustration"
      role="img"
    >
      <div className="dashboard-window">
        <div className="dashboard-topbar">
          <span />
          <span />
          <span />
          <b>My career roadmap</b>
        </div>
        <div className="dashboard-content">
          <div className="dashboard-welcome">
            <span className="mini-avatar">
              <GraduationCap aria-hidden="true" />
            </span>
            <div>
              <small>Demo dashboard</small>
              <strong>Your next step is clear.</strong>
            </div>
          </div>
          <div className="dashboard-stat-grid">
            <div>
              <small>Readiness</small>
              <strong>68%</strong>
              <div className="progress">
                <span style={{ width: '68%' }} />
              </div>
            </div>
            <div>
              <small>Skills in focus</small>
              <strong>04</strong>
              <span className="stat-label">This month</span>
            </div>
          </div>
          <div className="dashboard-roadmap">
            <div className="roadmap-heading">
              <span>Roadmap progress</span>
              <small>3 of 5 complete</small>
            </div>
            <div className="roadmap-line">
              <i className="is-done" />
              <i className="is-done" />
              <i className="is-current" />
              <i />
              <i />
            </div>
            <div className="roadmap-labels">
              <span>Foundations</span>
              <span>Portfolio</span>
              <span>Interview prep</span>
            </div>
          </div>
          <div className="dashboard-bottom">
            <div>
              <small>Recommended next</small>
              <strong>Build a React project</strong>
            </div>
            <span className="dashboard-arrow">
              <ArrowRight aria-hidden="true" />
            </span>
          </div>
        </div>
      </div>
      <span className="dashboard-badge dashboard-badge--top">
        <Sparkles aria-hidden="true" /> Personalized
      </span>
      <span className="dashboard-badge dashboard-badge--bottom">
        <TrendingUp aria-hidden="true" /> Growing steadily
      </span>
      <p className="illustration-caption">
        Illustrative data for demonstration only
      </p>
    </div>
  )
}

export function FeaturesSection() {
  return (
    <section id="features" className="section section--blue">
      <div className="page-container">
        <SectionHeading
          eyebrow="What you can do"
          title="A clearer path from ambition to action."
          description="Maverick Skills brings the building blocks of career development into one focused learning experience."
          centered
        />
        <div className="features-grid">
          {features.map(([title, description, icon, tone]) => (
            <FeatureCard
              key={title}
              title={title}
              description={description}
              icon={icon}
              tone={tone}
            />
          ))}
        </div>
      </div>
    </section>
  )
}

export function HowItWorksSection() {
  return (
    <section id="how-it-works" className="section">
      <div className="page-container">
        <SectionHeading
          eyebrow="How it works"
          title="Small steps. Meaningful progress."
          description="Your journey stays practical, personal and focused on the next useful action."
        />
        <div className="steps-grid">
          {steps.map(([number, title, description]) => (
            <article className="step-card" key={number}>
              <span className="step-number">{number}</span>
              <div>
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}

export function BenefitsSection() {
  return (
    <section id="benefits" className="section section--benefits">
      <div className="page-container benefits-grid">
        <div>
          <SectionHeading
            eyebrow="Why Maverick Skills"
            title="Make career growth feel manageable."
            description="The right direction can make learning feel less overwhelming. Use a focused plan to understand your gaps, choose useful resources and see how your effort adds up."
          />
          <ul className="benefit-list">
            <li>
              <span>
                <Lightbulb aria-hidden="true" />
              </span>
              <div>
                <strong>Know what to learn next</strong>
                <p>Turn uncertainty into a prioritized set of skills.</p>
              </div>
            </li>
            <li>
              <span>
                <BookOpen aria-hidden="true" />
              </span>
              <div>
                <strong>Learn with purpose</strong>
                <p>Connect learning resources to a career direction.</p>
              </div>
            </li>
            <li>
              <span>
                <BarChart3 aria-hidden="true" />
              </span>
              <div>
                <strong>See your development</strong>
                <p>Track progress and build confidence over time.</p>
              </div>
            </li>
          </ul>
        </div>
        <div className="benefit-panel">
          <Target aria-hidden="true" />
          <p>Career readiness is not one big leap.</p>
          <strong>It is a series of thoughtful next steps.</strong>
        </div>
      </div>
    </section>
  )
}

export function CTASection() {
  return (
    <section id="auth-pending" className="cta-section">
      <div className="page-container cta-inner">
        <div>
          <p className="eyebrow">Your next chapter starts here</p>
          <h2>Ready to shape your career with more clarity?</h2>
          <p>
            Account creation and login will be available when the authentication
            experience is finalized.
          </p>
        </div>
        <span className="button button--light" aria-disabled="true">
          Get Started <ArrowRight aria-hidden="true" />
        </span>
      </div>
    </section>
  )
}
