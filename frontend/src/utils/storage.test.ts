import { describe, expect, it } from 'vitest'
import {
  buildEventShareUrl,
  dismissInstallBanner,
  getMyParticipantId,
  hasDismissedInstallBanner,
  hasSeenOnboarding,
  hasSeenRelease,
  loadSavedCodes,
  markOnboardingSeen,
  markReleaseSeen,
  removeSavedCode,
  saveCode,
  setMyParticipantId,
} from './storage'

function createMemoryStorage(): Storage {
  const data = new Map<string, string>()
  return {
    get length() {
      return data.size
    },
    clear: () => data.clear(),
    getItem: (key: string) => data.get(key) ?? null,
    key: (index: number) => Array.from(data.keys())[index] ?? null,
    removeItem: (key: string) => {
      data.delete(key)
    },
    setItem: (key: string, value: string) => {
      data.set(key, value)
    },
  }
}

describe('storage utilities', () => {
  it('saves, normalizes, deduplicates, and removes share codes', () => {
    const store = createMemoryStorage()
    expect(loadSavedCodes(store)).toEqual([])

    saveCode(' ab12cd ', store)
    saveCode('elpy3h', store)
    saveCode('AB12CD', store)
    expect(loadSavedCodes(store)).toEqual(['AB12CD', 'ELPY3H'])

    removeSavedCode('elpy3h', store)
    expect(loadSavedCodes(store)).toEqual(['AB12CD'])
  })

  it('builds a direct shareable link with ?code=', () => {
    expect(buildEventShareUrl('elpy3h', 'https://perolgo.cloud.run')).toBe(
      'https://perolgo.cloud.run/?code=ELPY3H',
    )
  })

  it('tracks whether onboarding has been seen', () => {
    const store = createMemoryStorage()
    expect(hasSeenOnboarding(store)).toBe(false)
    markOnboardingSeen(store)
    expect(hasSeenOnboarding(store)).toBe(true)
  })

  it('tracks last seen release id independently per release', () => {
    const store = createMemoryStorage()
    expect(hasSeenRelease('2026-12-compra-y-llevar', store)).toBe(false)
    markReleaseSeen('2026-12-compra-y-llevar', store)
    expect(hasSeenRelease('2026-12-compra-y-llevar', store)).toBe(true)
    expect(hasSeenRelease('2027-01-next', store)).toBe(false)
  })

  it('persists and clears user identity per event share code', () => {
    const store = createMemoryStorage()
    expect(getMyParticipantId('elpy3h', store)).toBeNull()

    setMyParticipantId(' elpy3h ', 4, store)
    expect(getMyParticipantId('ELPY3H', store)).toBe(4)
    expect(getMyParticipantId('OTHER', store)).toBeNull()

    setMyParticipantId('ELPY3H', null, store)
    expect(getMyParticipantId('ELPY3H', store)).toBeNull()
  })

  it('tracks whether the install banner has been dismissed', () => {
    const store = createMemoryStorage()
    expect(hasDismissedInstallBanner(store)).toBe(false)
    dismissInstallBanner(store)
    expect(hasDismissedInstallBanner(store)).toBe(true)
  })
})
