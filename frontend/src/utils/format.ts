import type { ListItem, Participant, SettlementResponse, ShareBreakdownItem } from '../types'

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

export interface ExpenseListEntry {
  key: string
  label: string
  paid_by_id: number | null
  payer_name: string
  payer_color: string
  amount_cents: number
  is_group: boolean
  item_count: number
  is_direct: boolean
  split_between_ids: number[] | null
  items: ListItem[]
}

/**
 * Builds the chronological list of registered expenses: items bought together
 * in a ticket are collapsed under the ticket title (keeping their underlying
 * items for expand/edit/delete), while single and direct expenses appear
 * individually with who paid for them.
 */
export function buildExpenseList(
  items: ListItem[],
  participants: Participant[],
): ExpenseListEntry[] {
  const byId = new Map(participants.map((p) => [p.id, p]))
  const result: ExpenseListEntry[] = []
  const groupIndex = new Map<string, number>()

  for (const item of items) {
    if (!item.purchased || item.item_type === 'bring' || item.amount_cents <= 0) continue

    const payer = item.paid_by_id ? byId.get(item.paid_by_id) : undefined
    const payerName = payer?.name ?? 'Sin asignar'
    const payerColor = payer?.color ?? '#8a918a'

    const groupId = item.purchase_group_id?.trim()
    const groupLabel = item.purchase_group_label?.trim()
    const groupKey = groupId ? `gid:${groupId}` : groupLabel ? `lbl:${groupLabel}` : ''

    if (groupKey) {
      const existingIdx = groupIndex.get(groupKey)
      if (existingIdx !== undefined) {
        result[existingIdx].amount_cents += item.amount_cents
        result[existingIdx].item_count += 1
        result[existingIdx].items.push(item)
      } else {
        groupIndex.set(groupKey, result.length)
        result.push({
          key: groupKey,
          label: groupLabel || 'Ticket conjunto',
          paid_by_id: item.paid_by_id,
          payer_name: payerName,
          payer_color: payerColor,
          amount_cents: item.amount_cents,
          is_group: true,
          item_count: 1,
          is_direct: false,
          split_between_ids: item.split_between_ids ?? null,
          items: [item],
        })
      }
    } else {
      const isDirect =
        item.category === 'Varios' &&
        !item.assigned_to_id &&
        !item.quantity.trim() &&
        !item.notes.trim()
      result.push({
        key: `item:${item.id}`,
        label: item.title,
        paid_by_id: item.paid_by_id,
        payer_name: payerName,
        payer_color: payerColor,
        amount_cents: item.amount_cents,
        is_group: false,
        item_count: 1,
        is_direct: isDirect,
        split_between_ids: item.split_between_ids ?? null,
        items: [item],
      })
    }
  }

  return result
}


