import type {
  EventDetail,
  EventSummary,
  ItemType,
  ListItem,
  Participant,
  SettlementResponse,
} from './types'

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''

// Maps eventId -> share_code so event-scoped endpoints send X-Event-Code automatically.
const eventShareCodes = new Map<number, string>()

function rememberEventCode(event: { id: number; share_code?: string | null }): void {
  if (event.share_code) {
    eventShareCodes.set(event.id, event.share_code.trim().toUpperCase())
  }
}

function eventCodeHeaders(eventId: number, explicitCode?: string): Record<string, string> {
  const code = (explicitCode ?? eventShareCodes.get(eventId) ?? '').trim().toUpperCase()
  return code ? { 'X-Event-Code': code } : {}
}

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
  async lookupEvents(codes: string[]): Promise<EventSummary[]> {
    const events = await request<EventSummary[]>('/api/events/lookup', {
      method: 'POST',
      body: JSON.stringify({ codes }),
    })
    events.forEach(rememberEventCode)
    return events
  },
  getEvent(eventId: number, shareCode?: string): Promise<EventDetail> {
    return request<EventDetail>(`/api/events/${eventId}`, {
      headers: eventCodeHeaders(eventId, shareCode),
    }).then((detail) => {
      rememberEventCode(detail)
      return detail
    })
  },
  async getDemoEvent(): Promise<EventDetail> {
    const detail = await request<EventDetail>('/api/events/demo')
    rememberEventCode(detail)
    return detail
  },
  async getEventByCode(code: string): Promise<EventDetail> {
    const detail = await request<EventDetail>(`/api/events/by-code/${encodeURIComponent(code)}`)
    rememberEventCode(detail)
    return detail
  },
  async createEvent(payload: {
    name: string
    description?: string
    participants: string[]
    website?: string
  }): Promise<EventDetail> {
    const detail = await request<EventDetail>('/api/events', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    rememberEventCode(detail)
    return detail
  },
  updateEvent(
    eventId: number,
    payload: { name?: string; description?: string },
  ): Promise<EventDetail> {
    return request<EventDetail>(`/api/events/${eventId}`, {
      method: 'PATCH',
      headers: eventCodeHeaders(eventId),
      body: JSON.stringify(payload),
    })
  },
  deleteEvent(eventId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}`, {
      method: 'DELETE',
      headers: eventCodeHeaders(eventId),
    }).then(() => {
      eventShareCodes.delete(eventId)
    })
  },
  addParticipant(eventId: number, name: string): Promise<Participant> {
    return request<Participant>(`/api/events/${eventId}/participants`, {
      method: 'POST',
      headers: eventCodeHeaders(eventId),
      body: JSON.stringify({ name }),
    })
  },
  removeParticipant(eventId: number, participantId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/participants/${participantId}`, {
      method: 'DELETE',
      headers: eventCodeHeaders(eventId),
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
      headers: eventCodeHeaders(eventId),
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
      headers: eventCodeHeaders(eventId),
      body: JSON.stringify(payload),
    })
  },
  deleteItem(eventId: number, itemId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/items/${itemId}`, {
      method: 'DELETE',
      headers: eventCodeHeaders(eventId),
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
      headers: eventCodeHeaders(eventId),
      body: JSON.stringify(payload),
    })
  },
  getSettlement(eventId: number, shareCode?: string): Promise<SettlementResponse> {
    return request<SettlementResponse>(`/api/events/${eventId}/settlement`, {
      headers: eventCodeHeaders(eventId, shareCode),
    })
  },
  recordPayment(
    eventId: number,
    payload: { from_id: number; to_id: number; amount_cents: number },
  ): Promise<void> {
    return request<void>(`/api/events/${eventId}/settlement/payments`, {
      method: 'POST',
      headers: eventCodeHeaders(eventId),
      body: JSON.stringify(payload),
    })
  },
  undoPayment(eventId: number, paymentId: number): Promise<void> {
    return request<void>(`/api/events/${eventId}/settlement/payments/${paymentId}`, {
      method: 'DELETE',
      headers: eventCodeHeaders(eventId),
    })
  },
}
