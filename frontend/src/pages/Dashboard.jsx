import {
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  FileText,
  UserRound,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth.js'
import {
  useCreateRoadmap,
  useCurrentRoadmap,
  useSkillGap,
} from '../hooks/useRoadmap.js'
import { useProfileOptions, useStudentProfile } from '../hooks/useStudentProfile.js'
import StudentLayout from '../components/portal/StudentLayout.jsx'
import DashboardSkeleton, {
  DashboardActivitySkeleton,
  DashboardChartSkeleton,
  DashboardReadinessSkeleton,
  DashboardSkillsSkeleton,
  DashboardStatSkeleton,
} from '../components/loading/DashboardSkeleton.jsx'
import {
  AssessmentChart,
  AssessmentsTable,
  CreateRoadmapState,
  EmptyState,
  ErrorState,
  PageHeader,
  PlaceholderCard,
  ProgressBar,
  QuickActionCard,
  RoadmapTimeline,
  SectionCard,
  SkillGapList,
  StatCard,
} from '../components/portal/DashboardComponents.jsx'
import { useAssessmentOverview } from '../hooks/useAssessments.js'
import {
  completedAssessments,
  formatPercent,
  roadmapSummary,
  skillSummary,
  toChartPoints,
  toMilestones,
  toRecentRows,
  toSkillRows,
} from '../utils/roadmapView.js'

const NOT_CONNECTED = 'Available soon'

function createErrorMessage(error) {
  if (!error) return ''
  if (error.status === 429 && error.retryAfter) {
    return `Too many attempts. Please try again in ${error.retryAfter} seconds.`
  }
  if (error.code === 'ECONNABORTED') {
    return 'Creating your roadmap took too long. Please try again in a minute.'
  }
  return error.message || 'We could not create your roadmap. Please try again.'
}

function SkillGapSection({ skillGap }) {
  let content
  if (skillGap.isPending) {
    content = <DashboardSkillsSkeleton />
  } else if (skillGap.isError) {
    content = (
      <ErrorState
        message="Your skill gaps could not be loaded right now."
        onRetry={() => skillGap.refetch()}
      />
    )
  } else if (!skillGap.data?.skills?.length) {
    content = (
      <EmptyState
        title="No roadmap skills yet"
        description="Skills appear here once your roadmap lists them."
      />
    )
  } else {
    content = <SkillGapList skills={toSkillRows(skillGap.data.skills)} />
  }
  return (
    <SectionCard
      title="Skill gap analysis"
      eyebrow="Assessment-based proficiency"
      action={
        <span className="card-note">
          Self-reported onboarding skills are not used as verified proficiency
        </span>
      }
    >
      {content}
    </SectionCard>
  )
}

function AssessmentPerformance({ assessments }) {
  const points = toChartPoints(assessments.data?.history)
  return (
    <SectionCard title="Assessment performance" eyebrow="Score trend">
      {assessments.isPending ? (
        <DashboardChartSkeleton />
      ) : points.length ? (
        <AssessmentChart
          data={points}
          max={10}
          description="Your assessment scores out of 10"
          caption="Each point is one completed assessment: correct answers out of 10, oldest to newest (last 10 tests)."
        />
      ) : (
        <EmptyState
          title="No scores yet"
          description="Complete your first assessment to see your score trend."
          action={
            <Link className="button button--primary button--small" to="/assessments">
              Take Assessment
            </Link>
          }
        />
      )}
    </SectionCard>
  )
}

function CareerReadiness({ assessments, skills, summary }) {
  const growth = Number(assessments.data?.career_growth_score ?? 0)
  const gaps = Math.max(skills.total - skills.onTarget, 0)
  return (
    <SectionCard title="Career readiness overview" eyebrow="Career growth score">
      <div className="readiness-score">
        <div>
          <strong>{formatPercent(growth)}</strong>
          <span>out of 100</span>
        </div>
        <ProgressBar value={Math.min(growth, 100)} label="" ariaLabel="Career growth score" />
      </div>
      <ul className="readiness-list">
        <li>
          <span className="readiness-check">✓</span>
          <div>
            <strong>{skills.onTarget} skills on target</strong>
            <small>of {skills.total} roadmap skills</small>
          </div>
        </li>
        <li>
          <span className="readiness-check readiness-check--orange">→</span>
          <div>
            <strong>{gaps} skill gaps remaining</strong>
            <small>{skills.total - skills.assessed} not assessed yet</small>
          </div>
        </li>
        <li>
          <span className="readiness-check">→</span>
          <div>
            <strong>Suggested next action</strong>
            <small>
              {summary.activeTitle
                ? `Take an assessment for ${summary.activeTitle}`
                : 'Review your completed roadmap'}
            </small>
          </div>
        </li>
      </ul>
      <Link to="/jobs" className="text-action">
        Explore Jobs <BriefcaseBusiness aria-hidden="true" />
      </Link>
    </SectionCard>
  )
}

function RoadmapDashboard({ roadmap, skillGap, assessments }) {
  const summary = roadmapSummary(roadmap)
  const skills = skillSummary(skillGap.data?.skills)
  const role = roadmap.target_role_label || 'your target role'
  const latest = completedAssessments(assessments.data?.history)[0]
  const recent = toRecentRows(assessments.data?.history)
  const stats = [
    {
      label: 'Latest assessment',
      pending: assessments.isPending,
      value: latest ? `${formatPercent(latest.score_percentage)}%` : '—',
      detail: latest
        ? `Level ${latest.difficulty_level} · ${latest.checkpoint?.title || 'assessment'}`
        : 'No completed assessment yet',
      icon: 'assessment',
      tone: 'blue',
    },
    {
      label: 'Roadmap progress',
      value: `${formatPercent(summary.overall)}%`,
      detail: `${summary.completed} complete · ${summary.inProgress} in progress`,
      icon: 'roadmap',
      tone: 'orange',
    },
    {
      label: 'Skills demonstrated',
      pending: skillGap.isPending,
      value: skillGap.data ? `${skills.onTarget} / ${skills.total}` : '—',
      detail: skillGap.data
        ? `${skills.assessed} of ${skills.total} assessed`
        : 'Loading skills',
      icon: 'skills',
      tone: 'blue',
    },
    {
      label: 'Learning resources completed',
      value: '—',
      detail: NOT_CONNECTED,
      icon: 'courses',
      tone: 'orange',
    },
  ]

  return (
    <>
      <PageHeader
        eyebrow="Your career path"
        title="Your career development dashboard"
        description={`Track your progress toward the ${role} role.`}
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
      <section className="welcome-card">
        <div>
          <p className="eyebrow">Target role</p>
          <h2>{role}</h2>
          <p>
            {roadmap.status === 'completed'
              ? 'You have completed every checkpoint in this roadmap.'
              : summary.activeTitle
                ? `Current checkpoint: ${summary.activeTitle}.`
                : 'Your personalized progress toward this career goal.'}
          </p>
        </div>
        <div className="welcome-progress">
          <ProgressBar
            value={Number(formatPercent(summary.overall))}
            label="Roadmap progress"
            tone="orange"
          />
          <small>
            {summary.completed} completed · {summary.inProgress} in progress
            across {summary.total} milestones
          </small>
        </div>
      </section>
      <section className="stats-grid" aria-label="Dashboard overview statistics">
        {stats.map((stat) => (
          stat.pending
            ? <DashboardStatSkeleton key={stat.label} />
            : <StatCard key={stat.label} stat={stat} />
        ))}
      </section>
      <div className="dashboard-two-column">
        <AssessmentPerformance assessments={assessments} />
        {assessments.isPending || skillGap.isPending ? (
          <SectionCard title="Career readiness overview" eyebrow="Career growth score">
            <DashboardReadinessSkeleton />
          </SectionCard>
        ) : (
          <CareerReadiness assessments={assessments} skills={skills} summary={summary} />
        )}
      </div>
      <SkillGapSection skillGap={skillGap} />
      <SectionCard
        title="Personalized career roadmap"
        eyebrow="Your learning path"
        action={<span className="card-note">{summary.total} milestones</span>}
      >
        <RoadmapTimeline milestones={toMilestones(roadmap)} />
      </SectionCard>
      <div className="dashboard-two-column">
        <PlaceholderCard
          title="Recommended learning"
          eyebrow="Recommendations"
          description="Learning recommendations for your current checkpoint will appear here."
        />
        <PlaceholderCard
          title="Weekly reassessment"
          eyebrow="Keep your momentum"
          description="Your reassessment schedule will appear here."
        />
      </div>
      <SectionCard title="Recent assessments & assignments" eyebrow="Activity">
        {assessments.isPending ? (
          <DashboardActivitySkeleton />
        ) : recent.length ? (
          <AssessmentsTable assessments={recent} />
        ) : (
          <EmptyState
            title="No assessments yet"
            description="Your assessments will appear here after you take one."
          />
        )}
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

// Career goal label from the onboarding profile and options (both cached by ProtectedRoute).
function useCareerGoal(profile) {
  const options = useProfileOptions(Boolean(profile)).data
  return options?.career_domains
    .find(({ value }) => value === profile?.career_domain)
    ?.roles.find(({ value }) => value === profile?.target_job_role)?.label
}

function LearningWorkspace({ goal, studentName }) {
  return (
    <SectionCard title="Your learning workspace">
      <p>{goal ? `Career goal: ${goal}` : `Welcome, ${studentName}.`}</p>
      <Link to="/profile" className="button button--secondary button--small">
        View My Profile
      </Link>
    </SectionCard>
  )
}

function DashboardContent({ userId, studentName }) {
  const profileQuery = useStudentProfile()
  const goal = useCareerGoal(profileQuery.data?.profile)
  const onboarded = profileQuery.data?.completed === true
  const roadmap = useCurrentRoadmap(userId, { enabled: onboarded })
  const skillGap = useSkillGap(userId, { enabled: Boolean(roadmap.data) })
  const assessments = useAssessmentOverview(userId)
  const create = useCreateRoadmap(userId)

  if (profileQuery.isPending) return <DashboardSkeleton />
  if (profileQuery.isError) {
    return <ErrorState onRetry={() => profileQuery.refetch()} />
  }
  // ProtectedRoute normally redirects incomplete onboarding; this is a safe fallback.
  if (!onboarded) return <LearningWorkspace goal={goal} studentName={studentName} />
  if (roadmap.isPending) return <DashboardSkeleton />
  if (roadmap.isError) return <ErrorState onRetry={() => roadmap.refetch()} />
  if (!roadmap.data) {
    return (
      <CreateRoadmapState
        studentName={studentName}
        goal={goal}
        pending={create.isPending}
        error={createErrorMessage(create.error)}
        onCreate={() => create.mutate()}
      />
    )
  }
  return (
    <RoadmapDashboard
      roadmap={roadmap.data}
      skillGap={skillGap}
      assessments={assessments}
    />
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const identity = {
    name: user?.full_name || 'Student',
    initials: (user?.full_name || 'Student')
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase(),
  }
  return (
    <StudentLayout title="Dashboard" student={identity}>
      <DashboardContent userId={user?.id} studentName={identity.name} />
    </StudentLayout>
  )
}
