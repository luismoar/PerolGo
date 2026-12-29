import type { SettlementResponse, ShareBreakdownItem } from '../types'

export function formatCurrency(cents: number, currency = 'EUR'): string {
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(cents / 100)
}

export function parseEuroToCents(raw: string): number {
  const normalized = raw.trim().replace(/\s+/g, '').replace(',', '.')
  if (!normalized) return 0
  const parsed = Number.parseFloat(normalized)
  if (!Number.isFinite(parsed) || parsed < 0) return 0
  return Math.round(parsed * 100)
}

export function centsToInputValue(cents: number): string {
  if (cents <= 0) return ''
  return (cents / 100).toFixed(2).replace('.', ',')
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return (parts[0][0] + parts[1][0]).toUpperCase()
}

export function buildShareSummary(eventName: string, settlement: SettlementResponse): string {
  const lines: string[] = [
    `🍲 ${eventName} — Cuadre de cuentas`,
    `Total gastado: ${formatCurrency(settlement.total_cents, settlement.currency)}`,
    `Por persona (${settlement.participant_count}): ${formatCurrency(settlement.average_share_cents, settlement.currency)}`,
    '',
  ]

  if (settlement.transfers.length === 0) {
    lines.push('✅ ¡Todo cuadrado! No hace falta ningún movimiento.')
  } else {
    lines.push(`Movimientos mínimos (${settlement.transfers.length}):`)
    for (const t of settlement.transfers) {
      lines.push(`• ${t.from_name} → ${t.to_name}: ${formatCurrency(t.amount_cents, settlement.currency)}`)
    }
  }

  return lines.join('\n')
}

export interface GroupedBreakdownEntry {
  label: string
  amount_cents: number
  is_group: boolean
}

/**
 * Collapses breakdown items that belong to the same ticket (group_label) into
 * a single entry showing the ticket title and the summed share in cents.
 */
export function groupBreakdownEntries(entries: ShareBreakdownItem[]): GroupedBreakdownEntry[] {
  const result: GroupedBreakdownEntry[] = []
  const groupIndex = new Map<string, number>()

  for (const entry of entries) {
    const groupLabel = entry.group_label?.trim()
    if (groupLabel) {
      const existingIdx = groupIndex.get(groupLabel)
      if (existingIdx !== undefined) {
        result[existingIdx].amount_cents += entry.amount_cents
      } else {
        groupIndex.set(groupLabel, result.length)
        result.push({
          label: groupLabel,
          amount_cents: entry.amount_cents,
          is_group: true,
        })
      }
    } else {
      result.push({
        label: entry.label,
        amount_cents: entry.amount_cents,
        is_group: false,
      })
    }
  }

  return result
}

