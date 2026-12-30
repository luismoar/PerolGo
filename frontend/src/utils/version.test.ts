import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  canAutoReloadForBuild,
  checkForAppUpdate,
  consumeResumeState,
  resetVersionCheckThrottle,
  saveResumeState,
} from './version'

function createMemoryStorage(): Storage {
  const store = new Map<string, string>()
  return {
    get length() {
      return store.size
    },
    clear: () => store.clear(),
    getItem: (key: string) => store.get(key) ?? null,
    key: (index: number) => Array.from(store.keys())[index] ?? null,
    removeItem: (key: string) => {
      store.delete(key)
    },
    setItem: (key: string, value: string) => {
      store.set(key, value)
    },
  }
}

describe('version update utilities', () => {
  beforeEach(() => {
    resetVersionCheckThrottle()
  })

  it('detects when remote buildId differs and throttles repeated checks', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ buildId: 'build-v2' }),
    })

    const first = await checkForAppUpdate({
      now: 1000,
      throttleMs: 60_000,
      currentBuildId: 'build-v1',
      fetchFn: fetchMock as unknown as typeof fetch,
    })
    expect(first).toEqual({ hasUpdate: true, remoteBuildId: 'build-v2', throttled: false })
    expect(fetchMock).toHaveBeenCalledTimes(1)

    // Within throttle window -> skipped (0 network calls)
    const throttled = await checkForAppUpdate({
      now: 20_000,
      throttleMs: 60_000,
      currentBuildId: 'build-v1',
      fetchFn: fetchMock as unknown as typeof fetch,
    })
    expect(throttled).toEqual({ hasUpdate: false, remoteBuildId: null, throttled: true })
    expect(fetchMock).toHaveBeenCalledTimes(1)

    // Force bypasses throttle
    const forced = await checkForAppUpdate({
      force: true,
      now: 25_000,
      throttleMs: 60_000,
      currentBuildId: 'build-v2',
      fetchFn: fetchMock as unknown as typeof fetch,
    })
    expect(forced).toEqual({ hasUpdate: false, remoteBuildId: 'build-v2', throttled: false })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('fails silently on network errors', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new Error('offline'))
    const result = await checkForAppUpdate({
      now: 5000,
      currentBuildId: 'build-v1',
      fetchFn: fetchMock as unknown as typeof fetch,
    })
    expect(result).toEqual({ hasUpdate: false, remoteBuildId: null, throttled: false })
  })

  it('prevents infinite reload loops for the same remote buildId', () => {
    const session = createMemoryStorage()
    expect(canAutoReloadForBuild('build-v2', session)).toBe(true)
    session.setItem('perolgo_reloaded_to_build', 'build-v2')
    expect(canAutoReloadForBuild('build-v2', session)).toBe(false)
    expect(canAutoReloadForBuild('build-v3', session)).toBe(true)
  })

  it('saves and consumes active event resume state once', () => {
    const session = createMemoryStorage()
    saveResumeState({ shareCode: 'perol8', tab: 'list' }, session)
    expect(consumeResumeState(session)).toEqual({ shareCode: 'PEROL8', tab: 'list' })
    expect(consumeResumeState(session)).toBeNull()
  })
})
