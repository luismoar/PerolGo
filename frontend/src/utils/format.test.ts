import { describe, expect, it } from 'vitest'
import {
  buildShareSummary,
  centsToInputValue,
  formatCurrency,
  getInitials,
  groupBreakdownEntries,
  parseEuroToCents,
} from './format'

describe('format utilities', () => {
  it('parses Spanish comma and dot decimals to integer cents', () => {
    expect(parseEuroToCents('100')).toBe(10000)
    expect(parseEuroToCents('21,43')).toBe(2143)
    expect(parseEuroToCents('12.5')).toBe(1250)
    expect(parseEuroToCents('')).toBe(0)
    expect(parseEuroToCents('-5')).toBe(0)
  })

  it('converts cents back to editable Spanish input string', () => {
    expect(centsToInputValue(10000)).toBe('100,00')
    expect(centsToInputValue(0)).toBe('')
  })

  it('computes clean initials', () => {
    expect(getInitials('Juan')).toBe('JU')
    expect(getInitials('Juan Pérez')).toBe('JP')
    expect(getInitials('  ')).toBe('?')
  })

  it('formats currency with EUR symbol', () => {
    const formatted = formatCurrency(15000, 'EUR')
    expect(formatted).toContain('150,00')
    expect(formatted).toContain('€')
  })

  it('builds a WhatsApp-friendly settlement summary', () => {
    const text = buildShareSummary('Picnic en el Parque', {
      event_id: 1,
      currency: 'EUR',
      total_cents: 15000,
      participant_count: 7,
      average_share_cents: 2143,
      unassigned_expense_cents: 0,
      algorithm: 'exact',
      balances: [],
      transfers: [
        {
          from_id: 3,
          from_name: 'Marta',
          from_color: '#3D6B8E',
          to_id: 1,
          to_name: 'Juan',
          to_color: '#3B6E4C',
          amount_cents: 2143,
        },
      ],
    })
    expect(text).toContain('Picnic en el Parque')
    expect(text).toContain('Movimientos mínimos (1):')
    expect(text).toContain('Marta → Juan')
  })

  it('groups breakdown items sharing the same ticket title and sums cents', () => {
    const grouped = groupBreakdownEntries([
      { label: 'Barras de pan', amount_cents: 119, group_label: 'Mercadona' },
      { label: 'Patatas', amount_cents: 119, group_label: 'Mercadona' },
      { label: 'Brugal', amount_cents: 625, group_label: null },
      { label: 'Queso', amount_cents: 118, group_label: 'Mercadona' },
    ])
    expect(grouped).toEqual([
      { label: 'Mercadona', amount_cents: 356, is_group: true },
      { label: 'Brugal', amount_cents: 625, is_group: false },
    ])
  })
})
