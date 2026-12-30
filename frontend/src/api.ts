import type {
  EventDetail,
  EventSummary,
  ItemType,
  ListItem,
  Participant,
  SettlementResponse,
} from './types'

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers ?? {}),
    },
  })

  if (!response.ok) {
    let message = `Error ${response.status}`
    try {
      const body = (await response.json()) as { detail?: string }
      if (body.detail) message = body.detail
    } catch {
      // Keep default message
    }
    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export const api = {
  lookupEvents(codes: string[]): Promise<EventSummary[]> {
    return request<EventSummary[]>('/api/events/lookup', {
      method: 'POST',
      body: JSON.stringify({ codes }),
    })
  },
  getEvent(eventId: number): Promise<EventDetail> {
    return request<EventDetail>(`/api/events/${eventId}`)
  },
  getDemoEvent(): Promise<EventDetail> {
    return request<EventDetail>('/api/events/demo')
  },
  getEventByCode(code: string): Promise<EventDetail> {
    return request<EventDetail>(`/api/events/by-code/${encodeURIComponent(code)}`)
  },
  createEvent(payload: {
    name: string
    description?: string
    participants: string[]
    website?: string
  }): Promise<EventDetail> {
    return request<EventDetail>('/api/events', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  updateEvent(
    eventId: number,
    payload: { name?: string; description?: string },
  ): Promise<EventDetail> {
    return request<EventDetail>(`/api/events/${eventId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },
  deleteEvent(eventId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}`, { method: 'DELETE' })
  },
  addParticipant(eventId: number, name: string): Promise<Participant> {
    return request<Participant>(`/api/events/${eventId}/participants`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    })
  },
  removeParticipant(eventId: number, participantId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/participants/${participantId}`, {
      method: 'DELETE',
    })
  },
  addItem(
    eventId: number,
    payload: {
      title: string
      item_type?: ItemType
      category: string
      quantity?: string
      notes?: string
      assigned_to_id?: number | null
      purchased?: boolean
      paid_by_id?: number | null
      amount_cents?: number
      split_between_ids?: number[] | null
    },
  ): Promise<ListItem> {
    return request<ListItem>(`/api/events/${eventId}/items`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  updateItem(
    eventId: number,
    itemId: number,
    payload: {
      title?: string
      item_type?: ItemType
      category?: string
      quantity?: string
      notes?: string
      assigned_to_id?: number | null
      purchased?: boolean
      paid_by_id?: number | null
      amount_cents?: number
      split_between_ids?: number[] | null
    },
  ): Promise<ListItem> {
    return request<ListItem>(`/api/events/${eventId}/items/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },
  deleteItem(eventId: number, itemId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/items/${itemId}`, {
      method: 'DELETE',
    })
  },
  bulkPurchase(
    eventId: number,
    payload: {
      item_ids: number[]
      paid_by_id: number | null
      amount_cents: number
      group_label?: string
      split_between_ids?: number[] | null
      item_amounts_cents?: Record<number, number> | null
      item_split_between_ids?: Record<number, number[] | null> | null
    },
  ): Promise<ListItem[]> {
    return request<ListItem[]>(`/api/events/${eventId}/items/bulk-purchase`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  getSettlement(eventId: number): Promise<SettlementResponse> {
    return request<SettlementResponse>(`/api/events/${eventId}/settlement`)
  },
  recordPayment(
    eventId: number,
    payload: { from_id: number; to_id: number; amount_cents: number },
  ): Promise<void> {
    return request<void>(`/api/events/${eventId}/settlement/payments`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  undoPayment(eventId: number, paymentId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/settlement/payments/${paymentId}`, {
      method: 'DELETE',
    })
  },
}
