const STORAGE_KEY = 'perolgo_saved_codes'

function getStorage(): Storage | null {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      return window.localStorage
    }
  } catch {
    // Ignore storage access errors (private mode, sandboxed iframes)
  }
  return null
}

export function normalizeCode(code: string): string {
  return code.trim().toUpperCase()
}

export function loadSavedCodes(storage: Storage | null = getStorage()): string[] {
  if (!storage) return []
  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    const seen = new Set<string>()
    const result: string[] = []
    for (const entry of parsed) {
      if (typeof entry !== 'string') continue
      const normalized = normalizeCode(entry)
      if (normalized && !seen.has(normalized)) {
        seen.add(normalized)
        result.push(normalized)
      }
    }
    return result
  } catch {
    return []
  }
}

export function saveCode(code: string, storage: Storage | null = getStorage()): string[] {
  const normalized = normalizeCode(code)
  const current = loadSavedCodes(storage)
  if (!normalized) return current
  const next = [normalized, ...current.filter((c) => c !== normalized)]
  try {
    storage?.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore quota/security errors
  }
  return next
}

export function removeSavedCode(code: string, storage: Storage | null = getStorage()): string[] {
  const normalized = normalizeCode(code)
  const next = loadSavedCodes(storage).filter((c) => c !== normalized)
  try {
    storage?.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore quota/security errors
  }
  return next
}

export function buildEventShareUrl(shareCode: string, origin?: string): string {
  const base =
    origin ?? (typeof window !== 'undefined' ? window.location.origin : 'https://perolgo.cloud.run')
  const normalized = normalizeCode(shareCode)
  return `${base}/?code=${encodeURIComponent(normalized)}`
}

const ONBOARDING_KEY = 'perolgo_onboarding_seen'

export function hasSeenOnboarding(storage: Storage | null = getStorage()): boolean {
  if (!storage) return true
  try {
    return storage.getItem(ONBOARDING_KEY) === '1'
  } catch {
    return true
  }
}

export function markOnboardingSeen(storage: Storage | null = getStorage()): void {
  try {
    storage?.setItem(ONBOARDING_KEY, '1')
  } catch {
    // Ignore quota/security errors
  }
}
