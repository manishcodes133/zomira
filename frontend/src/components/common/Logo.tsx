import { Link } from 'react-router'

interface LogoProps {
  className?: string
}

/** ZOMIRA mark and wordmark. Links home. */
export function Logo({ className = '' }: LogoProps) {
  return (
    <Link
      to="/"
      aria-label="ZOMIRA home"
      className={`inline-flex items-center gap-2 rounded-lg focus-visible:outline-2 ${className}`}
    >
      <img src="/icons/zomira-mark.svg" alt="" width={32} height={32} className="size-8" />
      <span className="text-xl font-extrabold tracking-tight text-secondary">
        ZOMIRA<span className="text-primary">.</span>
      </span>
    </Link>
  )
}
