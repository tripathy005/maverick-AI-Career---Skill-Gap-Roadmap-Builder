import { useEffect, useState } from 'react'
import {
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  FileText,
  UserRound,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth.js'
import { useProfileOptions, useStudentProfile } from '../hooks/useStudentProfile.js'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  AssessmentsTable,
  AssessmentChart,
  EmptyState,
  ErrorState,
  LearningResourceCard,
  LoadingSkeleton,
  PageHeader,
  ProgressBar,
  QuickActionCard,
  RoadmapTimeline,
  SectionCard,
  SkillGapList,
  StatCard,
  WeeklyAssessmentCard,
} from '../components/portal/DashboardComponents.jsx'
import { getPreviewState } from '../mocks/previewStates.js'

function DashboardContent({ state, data, studentName, goal }) {
  if (state === 'loading' || (state === 'existing' && !data))
    return <LoadingSkeleton />
  if (state === 'error')
    return <ErrorState onRetry={() => window.location.reload()} />
  if (state === 'new') return <SectionCard title="Your learning workspace">
    <p>{goal ? `Career goal: ${goal}` : `Welcome, ${studentName}.`}</p>
    <Link to="/profile" className="button button--secondary button--small">View My Profile</Link>
  </SectionCard>
  if (state === 'empty')
    return (
      <SectionCard title="Your learning workspace" eyebrow="Empty state">
        <EmptyState
          title="Your dashboard will grow with you"
          description="Career profile data is not available yet. Complete onboarding to start building your personalized learning experience."
          action={
            <a
              className="button button--primary button--small"
              href="/onboarding"
            >
              Complete Student Onboarding
            </a>
          }
        />
      </SectionCard>
    )

  const {
    demoStudent,
    demoStats,
    demoPerformance,
    demoSkillGaps,
    demoRoadmap,
    demoLearning,
    demoAssessments,
  } = data
  return (
    <>
      <PageHeader
        eyebrow="Development preview"
        title="Your career development dashboard"
        description={`Illustrative dashboard for the ${demoStudent.role} example role.`}
        action={
          <div className="header-actions">
            <Link
              className="button button--primary button--small"
              to="/learning"
            >
              Continue Learning
            </Link>
            <button
              type="button"
              className="button button--secondary button--small"
              disabled
            >
              Manage Career Goal
            </button>
          </div>
        }
      />
      <div className="demo-banner">
        <span>Development preview</span> This view uses fictional analytics for
        demonstration only. It is not the authenticated student&apos;s profile,
        assessment result or roadmap.
      </div>
      <section className="welcome-card">
        <div>
          <p className="eyebrow">Example target role</p>
          <h2>{demoStudent.role}</h2>
          <p>Illustrative progress toward a sample career goal.</p>
        </div>
        <div className="welcome-progress">
          <ProgressBar
            value={33}
            label="Illustrative roadmap progress"
            tone="orange"
          />
          <small>2 completed · 1 in progress across 8 example milestones</small>
        </div>
      </section>
      <section
        className="stats-grid"
        aria-label="Illustrative dashboard overview statistics"
      >
        {demoStats.map((stat) => (
          <StatCard key={stat.label} stat={stat} />
        ))}
      </section>
      <div className="dashboard-two-column">
        <SectionCard
          title="Assessment performance"
          eyebrow="Illustrative trend"
        >
          <AssessmentChart data={demoPerformance} />
        </SectionCard>
        <SectionCard
          title="Career readiness overview"
          eyebrow="Not an authoritative score"
        >
          <div className="readiness-score">
            <div>
              <strong>64%</strong>
              <span>illustrative only</span>
            </div>
            <ProgressBar value={64} label="" />
          </div>
          <ul className="readiness-list">
            <li>
              <span className="readiness-check">✓</span>
              <div>
                <strong>8 skills demonstrated</strong>
                <small>illustrative example of 15 target skills</small>
              </div>
            </li>
            <li>
              <span className="readiness-check readiness-check--orange">→</span>
              <div>
                <strong>7 skill gaps remaining</strong>
                <small>Illustrative next focus: REST APIs</small>
              </div>
            </li>
            <li>
              <span className="readiness-check">→</span>
              <div>
                <strong>Suggested next action</strong>
                <small>Continue the example React milestone</small>
              </div>
            </li>
          </ul>
          <Link to="/jobs" className="text-action">
            Explore Jobs <BriefcaseBusiness aria-hidden="true" />
          </Link>
        </SectionCard>
      </div>
      <SectionCard
        title="Skill gap analysis"
        eyebrow="Illustrative assessment comparison"
        action={
          <span className="card-note">
            Self-reported onboarding skills are not used as verified proficiency
          </span>
        }
      >
        <SkillGapList skills={demoSkillGaps} />
      </SectionCard>
      <SectionCard
        title="Personalized career roadmap"
        eyebrow="Illustrative learning path"
        action={<span className="card-note">8 example milestones</span>}
      >
        <RoadmapTimeline milestones={demoRoadmap} />
      </SectionCard>
      <div className="dashboard-two-column">
        <SectionCard
          title="Recommended learning"
          eyebrow="Illustrative recommendations"
          action={
            <Link className="text-action" to="/learning">
              Open Learning Hub <span aria-hidden="true">→</span>
            </Link>
          }
        >
          <div className="learning-grid">
            {demoLearning.map((resource) => (
              <LearningResourceCard key={resource.title} resource={resource} />
            ))}
          </div>
          <p className="section-footnote">
            These are sample records. External links will be enabled after
            learning resource integration.
          </p>
        </SectionCard>
        <WeeklyAssessmentCard />
      </div>
      <SectionCard
        title="Recent assessments & assignments"
        eyebrow="Illustrative activity"
      >
        <AssessmentsTable assessments={demoAssessments} />
      </SectionCard>
      <SectionCard title="Quick actions" eyebrow="Available destinations">
        <div className="quick-actions-grid">
          <QuickActionCard
            icon={BookOpen}
            title="Continue Learning"
            description="Resume a roadmap milestone."
            available
            to="/learning"
          />
          <QuickActionCard
            icon={BarChart3}
            title="Take Assessment"
            description="Check progress against a skill."
            available
            to="/assessments"
          />
          <QuickActionCard
            icon={BriefcaseBusiness}
            title="Explore Jobs"
            description="Discover aligned opportunities."
            available
            to="/jobs"
          />
          <QuickActionCard
            icon={FileText}
            title="Analyze Resume"
            description="Prepare for future applications."
            available
            to="/resume"
          />
          <QuickActionCard
            icon={UserRound}
            title="Update Profile"
            description="Keep career context current."
          />
        </div>
      </SectionCard>
    </>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const [params] = useSearchParams()
  const state = import.meta.env.DEV && params.has('state') ? getPreviewState() : 'new'
  const profile = useStudentProfile().data?.profile
  const options = useProfileOptions().data
  const goal = options?.career_domains.find(({ value }) => value === profile?.career_domain)
    ?.roles.find(({ value }) => value === profile?.target_job_role)?.label
  const [data, setData] = useState(null)

  useEffect(() => {
    if (!import.meta.env.DEV || state !== 'existing') return undefined
    let active = true
    const demoModulePath = '/src/mocks/' + 'dashboard.js'
    import(/* @vite-ignore */ demoModulePath)
      .then((module) => {
        if (active) setData(module)
      })
      .catch(() => {
        if (active) setData({ error: true })
      })
    return () => {
      active = false
    }
  }, [state])

  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  const contentState = data?.error ? 'error' : state
  return (
    <StudentLayout
      title="Dashboard"
      student={identity}
      pageState={contentState}
    >
      <DashboardContent
        state={contentState}
        data={data}
        goal={goal}
        studentName={identity.name}
      />
    </StudentLayout>
  )
}
