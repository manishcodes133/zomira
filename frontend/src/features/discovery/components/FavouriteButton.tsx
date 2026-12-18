import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { useCurrentUser } from '@/features/auth/useAuth'
import { useToggleFavourite } from '@/features/discovery/useDiscovery'
import { getErrorMessage } from '@/services/apiClient'

interface Props {
  restaurantId: string
  saved: boolean
}

/** Heart toggle. Visitors who tap it are sent to sign in and come back to this page. */
export function FavouriteButton({ restaurantId, saved }: Props) {
  const navigate = useNavigate()
  const location = useLocation()
  const { data: user } = useCurrentUser()
  const toggle = useToggleFavourite()
  const [error, setError] = useState<string | null>(null)

  const onClick = async () => {
    if (!user) {
      navigate('/login', { state: { from: location.pathname + location.search } })
      return
    }
    setError(null)
    try {
      await toggle.mutateAsync({ restaurantId, saved })
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }

  return (
    <div className="flex flex-col items-end">
      <button
        type="button"
        onClick={() => void onClick()}
        disabled={toggle.isPending}
        aria-pressed={saved}
        aria-label={saved ? 'Remove from favourites' : 'Save to favourites'}
        className="flex size-9 items-center justify-center rounded-full bg-surface/90 shadow ring-1 ring-secondary/10 hover:bg-background disabled:opacity-60"
      >
        <span aria-hidden="true" className={saved ? 'text-lg text-primary' : 'text-lg text-muted'}>
          {saved ? '♥' : '♡'}
        </span>
      </button>
      {error && (
        <span role="alert" className="mt-1 max-w-40 text-right text-xs text-error">
          {error}
        </span>
      )}
    </div>
  )
}
