import { env } from '@/config/env'

/** One message from the server. `topic` is set when the event belongs to a subscription. */
export interface RealtimeEvent {
  type: string
  topic: string | null
  data: Record<string, unknown>
  at: string | null
}

type Handler = (event: RealtimeEvent) => void

const RECONNECT_MIN_MS = 1_000
const RECONNECT_MAX_MS = 30_000

/** The socket URL, derived from the API base so it works behind the dev proxy and in production. */
export function socketUrl(): string {
  const base = new URL(env.apiBaseUrl, window.location.href)
  base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${base.origin}${base.pathname.replace(/\/$/, '')}/ws`
}

/**
 * One WebSocket per signed-in browser tab. It reconnects with backoff and re-subscribes to every topic still in use.
 * Topics are reference-counted, so two components following the same order share one server subscription.
 * Nothing here is authoritative: components refetch from the API when an event arrives.
 */
class RealtimeClient {
  private socket: WebSocket | null = null
  private stopped = true
  private retryMs = RECONNECT_MIN_MS
  private retryTimer: ReturnType<typeof setTimeout> | undefined
  private readonly topics = new Map<string, number>()
  private readonly handlers = new Set<Handler>()

  connect(): void {
    if (!this.stopped) return
    this.stopped = false
    this.open()
  }

  disconnect(): void {
    this.stopped = true
    clearTimeout(this.retryTimer)
    const socket = this.socket
    this.socket = null
    socket?.close(1000, 'signed out')
  }

  onEvent(handler: Handler): () => void {
    this.handlers.add(handler)
    return () => this.handlers.delete(handler)
  }

  /** Follows a topic such as `order:<id>`. The returned function stops following it. */
  subscribe(topic: string): () => void {
    const count = this.topics.get(topic) ?? 0
    this.topics.set(topic, count + 1)
    if (count === 0) this.send({ action: 'subscribe', topic })
    return () => {
      const remaining = (this.topics.get(topic) ?? 1) - 1
      if (remaining > 0) {
        this.topics.set(topic, remaining)
        return
      }
      this.topics.delete(topic)
      this.send({ action: 'unsubscribe', topic })
    }
  }

  private open(): void {
    const socket = new WebSocket(socketUrl())
    this.socket = socket
    socket.onopen = () => {
      this.retryMs = RECONNECT_MIN_MS
      for (const topic of this.topics.keys()) this.send({ action: 'subscribe', topic })
    }
    socket.onmessage = (message: MessageEvent<string>) => {
      let event: RealtimeEvent
      try {
        event = JSON.parse(message.data) as RealtimeEvent
      } catch {
        return
      }
      for (const handler of this.handlers) handler(event)
    }
    socket.onclose = () => {
      if (this.socket === socket) this.socket = null
      if (this.stopped) return
      this.retryTimer = setTimeout(() => this.open(), this.retryMs)
      this.retryMs = Math.min(this.retryMs * 2, RECONNECT_MAX_MS)
    }
  }

  private send(payload: Record<string, unknown>): void {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(payload))
  }
}

export const realtime = new RealtimeClient()
