export async function shareOrCopy(options: {
  title: string
  text: string
  url?: string
}): Promise<'shared' | 'copied' | 'cancelled' | 'manual'> {
  if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
    try {
      await navigator.share({
        title: options.title,
        text: options.text,
        ...(options.url ? { url: options.url } : {}),
      })
      return 'shared'
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return 'cancelled'
      }
      // Fall back to clipboard on any other share failure
    }
  }

  const fallbackText = options.url ?? options.text
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(fallbackText)
      return 'copied'
    } catch {
      return 'manual'
    }
  }
  return 'manual'
}

export function buildWhatsAppUrl(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`
}
