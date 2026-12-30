import { describe, expect, it } from 'vitest'
import {
  buildExpenseList,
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

  it('builds expense list grouping tickets and marking direct expenses', () => {
    const participants = [
      { id: 1, event_id: 1, name: 'Luis', color: '#3D6B8E', created_at: '' },
      { id: 2, event_id: 1, name: 'Clara', color: '#3B6E4C', created_at: '' },
    ]
    const list = buildExpenseList(
      [
        {
          id: 10,
          event_id: 1,
          title: 'Pan',
          category: 'Comida',
          quantity: '2',
          notes: '',
          assigned_to_id: null,
          purchased: true,
          paid_by_id: 1,
          amount_cents: 250,
          purchase_group_id: 'g1',
          purchase_group_label: 'Mercadona',
          created_at: '',
        },
        {
          id: 11,
          event_id: 1,
          title: 'Queso',
          category: 'Comida',
          quantity: '',
          notes: '',
          assigned_to_id: null,
          purchased: true,
          paid_by_id: 1,
          amount_cents: 505,
          purchase_group_id: 'g1',
          purchase_group_label: 'Mercadona',
          created_at: '',
        },
        {
          id: 12,
          event_id: 1,
          title: 'Gasolina',
          category: 'Varios',
          quantity: '',
          notes: '',
          assigned_to_id: null,
          purchased: true,
          paid_by_id: 2,
          amount_cents: 1500,
          created_at: '',
        },
        {
          id: 13,
          event_id: 1,
          title: 'Pendiente',
          category: 'Comida',
          quantity: '',
          notes: '',
          assigned_to_id: null,
          purchased: false,
          paid_by_id: null,
          amount_cents: 0,
          created_at: '',
        },
        {
          id: 14,
          event_id: 1,
          title: 'Tortilla casera',
          item_type: 'bring',
          category: 'Comida',
          quantity: '1',
          notes: '',
          assigned_to_id: 1,
          purchased: true,
          paid_by_id: 1,
          amount_cents: 1200,
          created_at: '',
        },
      ],
      participants,
    )
    expect(list).toHaveLength(2)
    expect(list[0]).toMatchObject({
      key: 'gid:g1',
      label: 'Mercadona',
      paid_by_id: 1,
      payer_name: 'Luis',
      payer_color: '#3D6B8E',
      amount_cents: 755,
      is_group: true,
      item_count: 2,
      is_direct: false,
      split_between_ids: null,
    })
    expect(list[0].items.map((i) => i.title)).toEqual(['Pan', 'Queso'])
    expect(list[1]).toMatchObject({
      key: 'item:12',
      label: 'Gasolina',
      paid_by_id: 2,
      payer_name: 'Clara',
      payer_color: '#3B6E4C',
      amount_cents: 1500,
      is_group: false,
      item_count: 1,
      is_direct: true,
      split_between_ids: null,
    })
    expect(list[1].items.map((i) => i.id)).toEqual([12])
  })
})
