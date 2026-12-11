import {
  Skeleton,
  SkeletonButton,
  SkeletonHeading,
  SkeletonText,
} from '../common/Skeleton.jsx'
import logo from '../../assets/logo.png'
import { BRANDING } from '../../config/branding.js'

export default function AuthSkeleton() {
  return (
    <main
      className="skeleton-screen skeleton-screen--auth"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="sr-only">Checking your session.</span>
      <section className="skeleton-auth-card" aria-hidden="true">
        <Skeleton className="skeleton-auth-logo" />
        <SkeletonHeading />
        <SkeletonText />
        <Skeleton className="skeleton-input" />
        <Skeleton className="skeleton-input" />
        <SkeletonButton />
        <SkeletonText className="skeleton-auth-support" />
      </section>
      <img
        className="skeleton-auth-brand-image"
        src={logo}
        alt={BRANDING.name}
      />
    </main>
  )
}
