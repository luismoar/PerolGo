export interface Participant {
  id: number
  event_id: number
  name: string
  color: string
  created_at: string
}

export type ItemType = 'buy' | 'bring'

export interface ListItem {
  id: number
  event_id: number
  title: string
  item_type?: ItemType
  category: string
  quantity: string
  notes: string
  assigned_to_id: number | null
  purchased: boolean
  paid_by_id: number | null
  amount_cents: number
  purchase_group_id?: string | null
  purchase_group_label?: string | null
  split_between_ids?: number[] | null
  created_at: string
}

export interface EventSummary {
  id: number
  name: string
  description: string
  currency: string
  share_code: string
  is_demo?: boolean
  created_at: string
  participant_count: number
  item_count: number
  purchased_count: number
  total_cents: number
}

export interface EventDetail {
  id: number
  name: string
  description: string
  currency: string
  share_code: string
  is_demo?: boolean
  created_at: string
  participants: Participant[]
  items: ListItem[]
}

export interface ShareBreakdownItem {
  label: string
  amount_cents: number
  group_label?: string | null
}

export interface ParticipantBalance {
  participant_id: number
  name: string
  color: string
  paid_cents: number
  share_cents: number
  net_cents: number
  breakdown?: ShareBreakdownItem[]
}

export interface TransferInstruction {
  from_id: number
  from_name: string
  from_color: string
  to_id: number
  to_name: string
  to_color: string
  amount_cents: number
}

export interface SettlementPayment {
  id: number
  from_id: number
  from_name: string
  from_color: string
  to_id: number
  to_name: string
  to_color: string
  amount_cents: number
  created_at: string
}

export interface SettlementResponse {
  event_id: number
  currency: string
  total_cents: number
  participant_count: number
  average_share_cents: number
  unassigned_expense_cents: number
  algorithm: 'exact' | 'greedy'
  balances: ParticipantBalance[]
  transfers: TransferInstruction[]
  payments?: SettlementPayment[]
}

export const ITEM_CATEGORIES = ['Comida', 'Bebida', 'Menaje', 'Hielo', 'Varios'] as const
