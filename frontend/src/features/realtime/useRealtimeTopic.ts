import { useEffect, useRef } from 'react'
import { realtime, type RealtimeEvent } from '@/services/realtimeClient'

/** Follows one topic while the component is mounted. `onEvent` receives that topic's events only. */
export function useRealtimeTopic(topic: string | undefined, onEvent?: (event: RealtimeEvent) => void): void {
  const handler = useRef(onEvent)
  useEffect(() => {
    handler.current = onEvent
  })

  useEffect(() => {
    if (!topic) return
    const release = realtime.subscribe(topic)
    const off = realtime.onEvent((event) => {
      if (event.topic === topic) handler.current?.(event)
    })
    return () => {
      off()
      release()
    }
  }, [topic])
}
