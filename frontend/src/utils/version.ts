const DEFAULT_THROTTLE_MS = 2 * 60 * 1000 // 2 minutes
const RELOAD_GUARD_KEY = 'perolgo_reloaded_to_build'
const RESUME_STATE_KEY = 'perolgo_resume_after_update'

export const CURRENT_BUILD_ID: string =
  typeof __APP_BUILD_ID__ === 'string' ? __APP_BUILD_ID__ : 'dev'

export interface ResumeState {
  shareCode: string
  tab: 'list' | 'settlement' | 'group'
}

export interface VersionCheckResult {
  hasUpdate: boolean
  remoteBuildId: string | null
  throttled: boolean
}

let lastCheckedAt = 0

export function resetVersionCheckThrottle(): void {
  lastCheckedAt = 0
}

/**
 * Checks static `/version.json` (0 Firestore reads) to detect if a newer
 * build has been deployed. Throttled by default to avoid redundant requests
 * when switching tabs rapidly.
 */
export async function checkForAppUpdate(options?: {
  force?: boolean
  now?: number
  throttleMs?: number
  currentBuildId?: string
  fetchFn?: typeof fetch
}): Promise<VersionCheckResult> {
  const now = options?.now ?? Date.now()
  const throttleMs = options?.throttleMs ?? DEFAULT_THROTTLE_MS
  const currentId = options?.currentBuildId ?? CURRENT_BUILD_ID
  const fetchFn = options?.fetchFn ?? (typeof fetch !== 'undefined' ? fetch : undefined)

  if (!options?.force && lastCheckedAt > 0 && now - lastCheckedAt < throttleMs) {
    return { hasUpdate: false, remoteBuildId: null, throttled: true }
  }
  if (!fetchFn) {
    return { hasUpdate: false, remoteBuildId: null, throttled: false }
  }

  lastCheckedAt = now
  try {
    const res = await fetchFn(`/version.json?t=${now}`, { cache: 'no-store' })
    if (!res.ok) {
      return { hasUpdate: false, remoteBuildId: null, throttled: false }
    }
    const data = (await res.json()) as { buildId?: unknown }
    const remoteId = typeof data?.buildId === 'string' ? data.buildId.trim() : ''
    if (!remoteId) {
      return { hasUpdate: false, remoteBuildId: null, throttled: false }
    }
    return {
      hasUpdate: remoteId !== currentId,
      remoteBuildId: remoteId,
      throttled: false,
    }
  } catch {
    return { hasUpdate: false, remoteBuildId: null, throttled: false }
  }
}

export function canAutoReloadForBuild(
  remoteBuildId: string,
  session: Storage | null = typeof window !== 'undefined' ? window.sessionStorage : null,
): boolean {
  if (!remoteBuildId || !session) return true
  try {
    return session.getItem(RELOAD_GUARD_KEY) !== remoteBuildId
  } catch {
    return true
  }
}

export function saveResumeState(
  state: ResumeState | null,
  session: Storage | null = typeof window !== 'undefined' ? window.sessionStorage : null,
): void {
  if (!session) return
  try {
    if (!state) {
      session.removeItem(RESUME_STATE_KEY)
    } else {
      session.setItem(RESUME_STATE_KEY, JSON.stringify(state))
    }
  } catch {
    // Ignore storage errors
  }
}

export function consumeResumeState(
  session: Storage | null = typeof window !== 'undefined' ? window.sessionStorage : null,
): ResumeState | null {
  if (!session) return null
  try {
    const raw = session.getItem(RESUME_STATE_KEY)
    session.removeItem(RESUME_STATE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<ResumeState>
    if (
      typeof parsed.shareCode === 'string' &&
      parsed.shareCode.trim() &&
      (parsed.tab === 'list' || parsed.tab === 'settlement' || parsed.tab === 'group')
    ) {
      return { shareCode: parsed.shareCode.trim().toUpperCase(), tab: parsed.tab }
    }
  } catch {
    // Ignore parse errors
  }
  return null
}

export function triggerAppReload(remoteBuildId: string | null, resumeState: ResumeState | null): void {
  if (typeof window === 'undefined') return
  try {
    if (remoteBuildId) {
      window.sessionStorage.setItem(RELOAD_GUARD_KEY, remoteBuildId)
    }
    saveResumeState(resumeState, window.sessionStorage)
  } catch {
    // Ignore sessionStorage errors
  }
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker
      .getRegistration()
      .then((reg) => reg?.update())
      .catch(() => {})
  }
  window.location.reload()
}
