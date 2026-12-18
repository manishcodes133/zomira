import { useSystemStatus } from '@/features/home/useSystemStatus'
import { getErrorMessage } from '@/services/apiClient'

/** Phase 01 landing page. Shows live backend and database status; the real homepage arrives in Phase 05. */
export default function HomePage() {
  const { data, isPending, isError, error, refetch, isFetching } = useSystemStatus()

  return (
    <section className="mx-auto flex max-w-3xl flex-col gap-8 px-4 py-16 sm:px-6">
      <div className="flex flex-col gap-3">
        <p className="text-sm font-semibold uppercase tracking-widest text-primary-dark">Phase 01 · Foundation</p>
        <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
          Cravings deserve <span className="text-primary">better.</span>
        </h1>
        <p className="text-lg text-muted">
          The ZOMIRA platform foundation is running. Restaurants, ordering and delivery arrive in later phases.
        </p>
      </div>

      <div className="rounded-card border border-secondary/10 bg-surface p-6 shadow-sm">
        <h2 className="text-lg font-bold">System status</h2>

        {isPending && (
          <div className="mt-4 space-y-3" aria-busy="true" aria-label="Checking system status">
            <div className="h-4 w-1/2 animate-pulse rounded bg-secondary/10" />
            <div className="h-4 w-1/3 animate-pulse rounded bg-secondary/10" />
          </div>
        )}

        {isError && (
          <div className="mt-4 flex flex-col gap-3">
            <p role="alert" className="text-error">
              {getErrorMessage(error)}
            </p>
            <button
              type="button"
              onClick={() => void refetch()}
              disabled={isFetching}
              className="w-fit rounded-lg border border-secondary/20 px-4 py-2 text-sm font-semibold hover:bg-background disabled:opacity-60"
            >
              Try again
            </button>
          </div>
        )}

        {data && (
          <ul className="mt-4 space-y-2 text-sm">
            <StatusRow label="API" ok={true} />
            <StatusRow label="Database" ok={data.checks.database === 'ok'} />
            {data.status === 'degraded' && (
              <li role="status" className="text-warning">
                Some services are degraded. Functionality may be limited.
              </li>
            )}
          </ul>
        )}
      </div>
    </section>
  )
}

function StatusRow({ label, ok }: { label: string; ok: boolean }) {
  return (
    <li className="flex items-center justify-between">
      <span className="text-secondary">{label}</span>
      <span className={ok ? 'font-semibold text-success' : 'font-semibold text-error'}>
        {ok ? 'Operational' : 'Unavailable'}
      </span>
    </li>
  )
}
