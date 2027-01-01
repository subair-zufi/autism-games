// The public/ directories whose contents the service worker serves cache-first,
// so a clip or picture seen once loads instantly the next time.
const MEDIA_DIRS = ['/videos/', '/emotions/', '/groups/', '/praise/']

/**
 * Cache Storage bucket for that media. The name predates the removal of the
 * offline mode; it is kept so a headset that already holds the library goes on
 * using it instead of downloading ~270MB a second time.
 */
export const MEDIA_CACHE = 'offline-media-v1'

export function isMediaPath(pathname: string): boolean {
  return MEDIA_DIRS.some((dir) => pathname.includes(dir))
}
