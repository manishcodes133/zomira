/** Reads a non-HttpOnly cookie. Only used for the CSRF token; session cookies are HttpOnly and unreadable. */
export function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const match = document.cookie.split('; ').find((entry) => entry.startsWith(prefix))
  return match ? decodeURIComponent(match.slice(prefix.length)) : null
}
