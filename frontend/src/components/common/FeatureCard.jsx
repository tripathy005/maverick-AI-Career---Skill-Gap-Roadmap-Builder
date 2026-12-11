export default function FeatureCard({
  icon: Icon,
  title,
  description,
  tone = 'blue',
}) {
  return (
    <article className="feature-card">
      <div className={`feature-icon feature-icon--${tone}`}>
        <Icon aria-hidden="true" />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
    </article>
  )
}
