import { CircleCheck, Clock3 } from 'lucide-react'

const completed = [
  'React.js configured',
  'JavaScript and JSX configured',
  'Vite configured',
  'Tailwind CSS configured',
  'Frontend dependencies installed',
  'Security documentation prepared',
]

export default function Home() {
  return (
    <main className="min-h-screen bg-emerald-50 px-5 py-12 text-slate-950 sm:py-20">
      <div className="mx-auto max-w-3xl">
        <header className="mb-8">
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            AI Career &amp; Skill Gap Roadmap Builder
          </h1>
          <p className="mt-4 text-lg text-slate-700">
            Your personalized path to becoming career-ready.
          </p>
        </header>

        <section
          aria-labelledby="setup-status"
          className="rounded-2xl border border-emerald-200 bg-white p-5 sm:p-8"
        >
          <h2 id="setup-status" className="mb-4 text-xl font-semibold">
            Development status
          </h2>
          <ul className="grid gap-3 sm:grid-cols-2">
            {completed.map((label) => (
              <li key={label} className="flex items-start gap-2 text-slate-700">
                <CircleCheck
                  aria-hidden="true"
                  className="mt-0.5 size-5 shrink-0 text-emerald-700"
                />
                {label}
              </li>
            ))}
            <li className="flex items-start gap-2 text-slate-700">
              <Clock3
                aria-hidden="true"
                className="mt-0.5 size-5 shrink-0 text-amber-700"
              />
              Backend development pending
            </li>
          </ul>
        </section>
      </div>
    </main>
  )
}
