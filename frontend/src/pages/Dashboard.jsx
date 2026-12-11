import {
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  FileText,
  Target,
  UserRound,
} from 'lucide-react'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import {
  AssessmentsTable,
  AssessmentChart,
  EmptyState,
  ErrorState,
  LearningResourceCard,
  LoadingSkeleton,
  NewStudentState,
  PageHeader,
  ProgressBar,
  QuickActionCard,
  RoadmapTimeline,
  SectionCard,
  SkillGapList,
  StatCard,
  WeeklyAssessmentCard,
} from '../components/portal/DashboardComponents.jsx'
import {
  demoAssessments,
  demoLearning,
  demoPerformance,
  demoRoadmap,
  demoSkillGaps,
  demoStats,
  demoStudent,
} from '../mocks/dashboard.js'
import { getPreviewState } from '../mocks/previewStates.js'

function DashboardContent({ state }) {
  if (state === 'loading') return <LoadingSkeleton />
  if (state === 'error')
    return <ErrorState onRetry={() => window.location.reload()} />
  if (state === 'new') return <NewStudentState />
  if (state === 'empty')
    return (
      <SectionCard title="Your learning workspace" eyebrow="Empty state">
        <EmptyState
          title="Your dashboard will grow with you"
          description="Complete your profile and choose a career goal to start building a personalized learning experience."
          action={
            <button
              type="button"
              className="button button--primary button--small"
              disabled
            >
              Complete Profile
            </button>
          }
        />
      </SectionCard>
    )

  return (
    <>
      <PageHeader
        eyebrow="Good morning, Aarav"
        title="Your career development dashboard"
        description="Here is a clear view of your progress toward becoming a Full Stack Developer."
        action={
          <div className="header-actions">
            <button
              type="button"
              className="button button--primary button--small"
              disabled
            >
              Continue Learning
            </button>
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
        <span>Demo data</span> All metrics and student information on this page
        are illustrative previews until backend services are connected.
      </div>
      <section className="welcome-card">
        <div>
          <p className="eyebrow">Current career goal</p>
          <h2>{demoStudent.role}</h2>
          <p>
            Keep building practical skills and take the next useful step in your
            roadmap.
          </p>
        </div>
        <div className="welcome-progress">
          <ProgressBar value={45} label="Roadmap progress" tone="orange" />
          <small>8 of 18 milestones in this illustrative roadmap</small>
        </div>
      </section>
      <section
        className="stats-grid"
        aria-label="Dashboard overview statistics"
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
          eyebrow="A directional summary"
        >
          <div className="readiness-score">
            <div>
              <strong>64%</strong>
              <span>illustrative readiness</span>
            </div>
            <ProgressBar value={64} label="" />
          </div>
          <ul className="readiness-list">
            <li>
              <span className="readiness-check">✓</span>
              <div>
                <strong>8 skills demonstrated</strong>
                <small>of 15 target skills</small>
              </div>
            </li>
            <li>
              <span className="readiness-check readiness-check--orange">→</span>
              <div>
                <strong>7 skill gaps remaining</strong>
                <small>Focus on REST APIs next</small>
              </div>
            </li>
            <li>
              <span className="readiness-check">→</span>
              <div>
                <strong>Suggested next action</strong>
                <small>Continue React Development</small>
              </div>
            </li>
          </ul>
          <button type="button" className="text-action" disabled>
            Explore Jobs <BriefcaseBusiness aria-hidden="true" />
          </button>
        </SectionCard>
      </div>
      <SectionCard
        title="Skill gap analysis"
        eyebrow="Against your target role"
        action={
          <span className="card-note">Current vs target proficiency</span>
        }
      >
        <SkillGapList skills={demoSkillGaps} />
      </SectionCard>
      <SectionCard
        title="Personalized career roadmap"
        eyebrow="Your learning path"
        action={<span className="card-note">8 milestones · illustrative</span>}
      >
        <RoadmapTimeline milestones={demoRoadmap} />
      </SectionCard>
      <div className="dashboard-two-column">
        <SectionCard
          title="Recommended learning"
          eyebrow="Based on your current focus"
        >
          <div className="learning-grid">
            {demoLearning.map((resource) => (
              <LearningResourceCard key={resource.title} resource={resource} />
            ))}
          </div>
          <p className="section-footnote">
            External links will be enabled after learning resource integration.
          </p>
        </SectionCard>
        <WeeklyAssessmentCard />
      </div>
      <SectionCard
        title="Recent assessments & assignments"
        eyebrow="Your activity"
      >
        <AssessmentsTable assessments={demoAssessments} />
      </SectionCard>
      <SectionCard title="Quick actions" eyebrow="Keep moving forward">
        <div className="quick-actions-grid">
          <QuickActionCard
            icon={BookOpen}
            title="Continue Learning"
            description="Resume your current roadmap milestone."
          />
          <QuickActionCard
            icon={BarChart3}
            title="Take Assessment"
            description="Check your progress against a skill."
          />
          <QuickActionCard
            icon={BriefcaseBusiness}
            title="Explore Jobs"
            description="Discover roles aligned with your goals."
          />
          <QuickActionCard
            icon={FileText}
            title="Analyze Resume"
            description="Get ready for future applications."
          />
          <QuickActionCard
            icon={UserRound}
            title="Update Profile"
            description="Keep your career context current."
          />
        </div>
      </SectionCard>
    </>
  )
}

export default function Dashboard() {
  const state = getPreviewState()
  return (
    <StudentLayout title="Dashboard" student={demoStudent} pageState={state}>
      <DashboardContent state={state} />
    </StudentLayout>
  )
}
