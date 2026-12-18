/** Restaurant cover images are not built yet, so each restaurant gets a branded initial tile instead of a fake photo. */
export function RestaurantAvatar({ name, className = '' }: { name: string; className?: string }) {
  const initial = name.trim().charAt(0).toUpperCase() || '?'
  return (
    <div
      aria-hidden="true"
      className={`flex items-center justify-center bg-gradient-to-br from-primary to-primary-dark text-2xl font-extrabold text-white ${className}`}
    >
      {initial}
    </div>
  )
}
