<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from './api'
import GroupTab from './components/GroupTab.vue'
import ListTab from './components/ListTab.vue'
import SettlementTab from './components/SettlementTab.vue'
import type { EventDetail, EventSummary, SettlementResponse } from './types'
import { formatCurrency } from './utils/format'
import {
  buildEventShareUrl,
  loadSavedCodes,
  removeSavedCode,
  saveCode,
} from './utils/storage'

const events = ref<EventSummary[]>([])
const activeEvent = ref<EventDetail | null>(null)
const settlement = ref<SettlementResponse | null>(null)
const activeTab = ref<'list' | 'settlement' | 'group'>('list')
const loading = ref(true)
const errorMessage = ref('')

// Create Event Modal
const showCreateModal = ref(false)
const createName = ref('')
const createDesc = ref('')
const createParticipantInput = ref('')
const createParticipants = ref<string[]>([])

// Join by Code
const showCodeModal = ref(false)
const codeInput = ref('')

// Toast
const toastMessage = ref('')
const toastIsError = ref(false)
let toastTimer: number | undefined

const pendingItemsCount = computed(() => {
  if (!activeEvent.value) return 0
  return activeEvent.value.items.filter((i) => !i.purchased).length
})

function notify(message: string, isError = false) {
  toastMessage.value = message
  toastIsError.value = isError
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => {
    toastMessage.value = ''
  }, 3000)
}

async function copyText(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text)
    notify(label)
  } catch {
    notify(`Copia manualmente: ${text}`)
  }
}

async function loadEvents() {
  loading.value = true
  errorMessage.value = ''
  try {
    const savedCodes = loadSavedCodes()
    if (savedCodes.length === 0) {
      events.value = []
      return
    }
    const found = await api.lookupEvents(savedCodes)
    events.value = found
  } catch (err) {
    errorMessage.value = err instanceof Error ? err.message : 'No se pudieron cargar tus eventos.'
  } finally {
    loading.value = false
  }
}

async function openEvent(eventId: number, tab: 'list' | 'settlement' | 'group' = 'list') {
  loading.value = true
  errorMessage.value = ''
  try {
    const [detail, settled] = await Promise.all([
      api.getEvent(eventId),
      api.getSettlement(eventId),
    ])
    saveCode(detail.share_code)
    activeEvent.value = detail
    settlement.value = settled
    activeTab.value = tab
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo abrir el evento.', true)
  } finally {
    loading.value = false
  }
}

async function refreshActiveEvent() {
  if (!activeEvent.value) return
  const id = activeEvent.value.id
  const [detail, settled] = await Promise.all([api.getEvent(id), api.getSettlement(id)])
  activeEvent.value = detail
  settlement.value = settled
}

async function goHome() {
  activeEvent.value = null
  settlement.value = null
  await loadEvents()
}

function forgetEvent(shareCode: string) {
  removeSavedCode(shareCode)
  events.value = events.value.filter((ev) => ev.share_code !== shareCode)
  notify('Evento quitado de tu lista')
}

function addDraftParticipant() {
  const raw = createParticipantInput.value.trim()
  if (!raw) return
  const parts = raw
    .split(',')
    .map((p) => p.trim())
    .filter(Boolean)
  for (const name of parts) {
    if (!createParticipants.value.some((p) => p.toLowerCase() === name.toLowerCase())) {
      createParticipants.value.push(name)
    }
  }
  createParticipantInput.value = ''
}

function removeDraftParticipant(name: string) {
  createParticipants.value = createParticipants.value.filter((p) => p !== name)
}

async function handleCreateEvent() {
  addDraftParticipant()
  const name = createName.value.trim()
  if (!name) return
  try {
    const created = await api.createEvent({
      name,
      description: createDesc.value.trim(),
      participants: createParticipants.value,
    })
    saveCode(created.share_code)
    showCreateModal.value = false
    createName.value = ''
    createDesc.value = ''
    createParticipants.value = []
    createParticipantInput.value = ''
    notify('Evento creado y guardado en tu navegador')
    await openEvent(created.id, 'list')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo crear el evento.', true)
  }
}

async function openByCode(rawCode: string, silentError = false): Promise<boolean> {
  const code = rawCode.trim().toUpperCase()
  if (!code) return false
  try {
    const detail = await api.getEventByCode(code)
    saveCode(detail.share_code)
    await openEvent(detail.id, 'list')
    return true
  } catch (err) {
    if (!silentError) {
      notify(err instanceof Error ? err.message : 'Código no encontrado.', true)
    }
    return false
  }
}

async function handleOpenByCode() {
  const opened = await openByCode(codeInput.value)
  if (opened) {
    showCodeModal.value = false
    codeInput.value = ''
  }
}

async function handleAddItem(payload: {
  title: string
  category: string
  quantity?: string
  assigned_to_id?: number | null
}) {
  if (!activeEvent.value) return
  try {
    await api.addItem(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify('Artículo añadido')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo añadir el artículo.', true)
  }
}

async function handleUpdateItem(
  itemId: number,
  payload: {
    title?: string
    category?: string
    quantity?: string
    notes?: string
    assigned_to_id?: number | null
    purchased?: boolean
    paid_by_id?: number | null
    amount_cents?: number
  },
) {
  if (!activeEvent.value) return
  try {
    await api.updateItem(activeEvent.value.id, itemId, payload)
    await refreshActiveEvent()
    notify('Lista actualizada')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo actualizar el artículo.', true)
  }
}

async function handleDeleteItem(itemId: number) {
  if (!activeEvent.value) return
  try {
    await api.deleteItem(activeEvent.value.id, itemId)
    await refreshActiveEvent()
    notify('Artículo eliminado')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo eliminar el artículo.', true)
  }
}

async function handleBulkPurchase(payload: {
  item_ids: number[]
  paid_by_id: number | null
  amount_cents: number
  group_label?: string
}) {
  if (!activeEvent.value) return
  try {
    await api.bulkPurchase(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify(`Compra conjunta guardada (${payload.item_ids.length} artículos)`)
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo registrar la compra conjunta.', true)
  }
}

async function handleAddParticipant(name: string) {
  if (!activeEvent.value) return
  try {
    await api.addParticipant(activeEvent.value.id, name)
    await refreshActiveEvent()
    notify(`${name} añadido al grupo`)
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo añadir el participante.', true)
  }
}

async function handleRemoveParticipant(participantId: number) {
  if (!activeEvent.value) return
  try {
    await api.removeParticipant(activeEvent.value.id, participantId)
    await refreshActiveEvent()
    notify('Participante eliminado')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo quitar el participante.', true)
  }
}

async function handleUpdateEvent(payload: { name: string; description: string }) {
  if (!activeEvent.value) return
  try {
    await api.updateEvent(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify('Cambios guardados')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo actualizar el evento.', true)
  }
}

async function handleDeleteEvent() {
  if (!activeEvent.value) return
  const code = activeEvent.value.share_code
  try {
    await api.deleteEvent(activeEvent.value.id)
    removeSavedCode(code)
    notify('Evento eliminado')
    await goHome()
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo eliminar el evento.', true)
  }
}

function progressPercent(ev: EventSummary): number {
  if (ev.item_count === 0) return 0
  return Math.round((ev.purchased_count / ev.item_count) * 100)
}

onMounted(async () => {
  const params = new URLSearchParams(window.location.search)
  const urlCode = params.get('code')
  if (urlCode) {
    const cleanUrl = `${window.location.pathname}${window.location.hash}`
    window.history.replaceState({}, '', cleanUrl)
    const opened = await openByCode(urlCode)
    if (opened) return
  }
  await loadEvents()
})
</script>

<template>
  <div class="app-shell">
    <!-- Topbar -->
    <header class="topbar">
      <div class="topbar-inner">
        <button type="button" class="brand" @click="goHome">
          <span class="brand-mark" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path
                d="M4 11h16M6 11v5a5 5 0 0 0 5 5h2a5 5 0 0 0 5-5v-5M9 7c0-1.5 1-2.5 1-3.5M14 7c0-1.5 1-2.5 1-3.5"
                stroke="currentColor"
                stroke-width="2.2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </span>
          <span>Perol<span class="brand-dot">Go</span></span>
        </button>

        <div class="topbar-actions">
          <button
            v-if="activeEvent"
            type="button"
            class="btn btn-ghost btn-sm topbar-back"
            @click="goHome"
          >
            ← Mis eventos
          </button>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            @click="showCodeModal = true"
          >
            <span class="hide-xs">Tengo código</span>
            <span class="show-xs">Código</span>
          </button>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            @click="showCreateModal = true"
          >
            <span class="hide-xs">+ Nuevo perol</span>
            <span class="show-xs">+ Nuevo</span>
          </button>
        </div>
      </div>
    </header>

    <main class="container">
      <!-- Error Banner -->
      <div v-if="errorMessage" class="notice-box" style="margin-bottom: 20px">
        {{ errorMessage }}
      </div>

      <!-- Home View -->
      <template v-if="!activeEvent">
        <section class="hero">
          <div>
            <h1 class="hero-title">Listas compartidas.<br />Cuentas claras.</h1>
            <p class="hero-subtitle">
              Organiza la compra entre amigos, marca lo que va comprando cada uno y deja que PerolGo calcule el mínimo número de pagos para cuadrar.
            </p>
          </div>
          <button type="button" class="btn btn-accent" @click="showCreateModal = true">
            Crear primer evento
          </button>
        </section>

        <div v-if="loading" class="card empty-state">
          <p>Cargando tus eventos...</p>
        </div>

        <div v-else-if="events.length === 0" class="card empty-state">
          <h3>Tus eventos aparecerán aquí</h3>
          <p style="margin-bottom: 18px">
            Solo ves los eventos cuyo código has introducido en este navegador. Crea un perol nuevo o abre uno con el código que te han pasado.
          </p>
          <div style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap">
            <button type="button" class="btn btn-primary" @click="showCreateModal = true">
              + Nuevo perol
            </button>
            <button type="button" class="btn btn-secondary" @click="showCodeModal = true">
              Tengo un código
            </button>
          </div>
        </div>

        <section v-else class="event-grid">
          <div
            v-for="ev in events"
            :key="ev.id"
            class="card event-card"
            role="button"
            tabindex="0"
            @click="openEvent(ev.id, 'list')"
            @keydown.enter="openEvent(ev.id, 'list')"
          >
            <div class="event-card-top">
              <div>
                <h2 class="event-card-title">{{ ev.name }}</h2>
                <p v-if="ev.description" class="event-card-desc">{{ ev.description }}</p>
              </div>
              <span class="event-card-total">{{ formatCurrency(ev.total_cents, ev.currency) }}</span>
            </div>

            <div>
              <div style="display: flex; justify-content: space-between; font-size: 0.78rem; color: var(--text-muted); margin-bottom: 6px">
                <span>Progreso de la compra</span>
                <span>{{ ev.purchased_count }} / {{ ev.item_count }}</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill" :style="{ width: `${progressPercent(ev)}%` }" />
              </div>
            </div>

            <div class="event-card-meta" style="justify-content: space-between">
              <div style="display: flex; gap: 8px; flex-wrap: wrap">
                <span class="pill pill-primary">{{ ev.participant_count }} personas</span>
                <span class="pill">Código {{ ev.share_code }}</span>
              </div>
              <button
                type="button"
                class="btn btn-ghost btn-sm"
                style="padding: 4px 8px; font-size: 0.78rem"
                :aria-label="`Quitar ${ev.name} de mi lista`"
                @click.stop="forgetEvent(ev.share_code)"
              >
                Quitar
              </button>
            </div>
          </div>
        </section>
      </template>

      <!-- Event Detail View -->
      <template v-else>
        <button
          type="button"
          class="btn btn-ghost btn-sm mobile-back-btn"
          @click="goHome"
        >
          ← Mis eventos
        </button>
        <div class="detail-header">
          <div>
            <div class="detail-title-row">
              <h1 class="detail-title">{{ activeEvent.name }}</h1>
              <span class="pill">{{ activeEvent.share_code }}</span>
            </div>
            <p v-if="activeEvent.description" class="detail-desc">{{ activeEvent.description }}</p>
          </div>
          <div class="detail-actions">
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              @click="copyText(buildEventShareUrl(activeEvent.share_code), 'Enlace copiado para compartir')"
            >
              Compartir enlace
            </button>
            <button
              v-if="activeTab !== 'settlement'"
              type="button"
              class="btn btn-accent btn-sm"
              @click="activeTab = 'settlement'"
            >
              Ver cuadre
            </button>
          </div>
        </div>

        <nav class="tabs" aria-label="Secciones del evento">
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'list' }"
            @click="activeTab = 'list'"
          >
            Lista
            <span class="tab-badge">{{ pendingItemsCount }}</span>
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'settlement' }"
            @click="activeTab = 'settlement'"
          >
            Cuadre
            <span v-if="settlement" class="tab-badge">{{ settlement.transfers.length }}</span>
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'group' }"
            @click="activeTab = 'group'"
          >
            Grupo
            <span class="tab-badge">{{ activeEvent.participants.length }}</span>
          </button>
        </nav>

        <ListTab
          v-if="activeTab === 'list'"
          :event="activeEvent"
          @add-item="handleAddItem"
          @update-item="handleUpdateItem"
          @delete-item="handleDeleteItem"
          @bulk-purchase="handleBulkPurchase"
        />
        <SettlementTab
          v-else-if="activeTab === 'settlement'"
          :event="activeEvent"
          :settlement="settlement"
          @copy-text="copyText"
        />
        <GroupTab
          v-else
          :event="activeEvent"
          @add-participant="handleAddParticipant"
          @remove-participant="handleRemoveParticipant"
          @update-event="handleUpdateEvent"
          @delete-event="handleDeleteEvent"
          @copy-text="copyText"
        />
      </template>
    </main>

    <!-- Create Event Modal -->
    <div v-if="showCreateModal" class="modal-backdrop" @click.self="showCreateModal = false">
      <form class="modal-panel" @submit.prevent="handleCreateEvent">
        <div>
          <h3>Crear nuevo perol</h3>
          <p style="margin: 4px 0 0; color: var(--text-muted); font-size: 0.9rem">
            Dale nombre al plan y añade a los amigos que participan.
          </p>
        </div>

        <div class="field">
          <label for="new-ev-name">Nombre del evento</label>
          <input
            id="new-ev-name"
            v-model="createName"
            class="input"
            type="text"
            placeholder="Ej. Barbacoa en la sierra"
            required
          />
        </div>

        <div class="field">
          <label for="new-ev-desc">Descripción (opcional)</label>
          <input
            id="new-ev-desc"
            v-model="createDesc"
            class="input"
            type="text"
            placeholder="Ej. Domingo a las 13:00"
          />
        </div>

        <div class="field">
          <label for="new-ev-part">Participantes (puedes separar por comas)</label>
          <div class="chip-input-row">
            <input
              id="new-ev-part"
              v-model="createParticipantInput"
              class="input"
              type="text"
              placeholder="Ej. Juan, Pilar, Marta"
              @keydown.enter.prevent="addDraftParticipant"
            />
            <button type="button" class="btn btn-secondary" @click="addDraftParticipant">
              Añadir
            </button>
          </div>
          <div v-if="createParticipants.length > 0" class="chip-list">
            <span v-for="name in createParticipants" :key="name" class="chip">
              {{ name }}
              <button type="button" aria-label="Quitar" @click="removeDraftParticipant(name)">×</button>
            </span>
          </div>
        </div>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showCreateModal = false">
            Cancelar
          </button>
          <button type="submit" class="btn btn-primary">Crear evento</button>
        </div>
      </form>
    </div>

    <!-- Open by Share Code Modal -->
    <div v-if="showCodeModal" class="modal-backdrop" @click.self="showCodeModal = false">
      <form class="modal-panel" @submit.prevent="handleOpenByCode">
        <div>
          <h3>Abrir con código</h3>
          <p style="margin: 4px 0 0; color: var(--text-muted); font-size: 0.9rem">
            Introduce el código que ha compartido alguien del grupo.
          </p>
        </div>
        <div class="field">
          <label for="share-code-input">Código del evento</label>
          <input
            id="share-code-input"
            v-model="codeInput"
            class="input"
            type="text"
            placeholder="Ej. A1B2C3D4"
            style="text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600"
            required
          />
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showCodeModal = false">
            Cancelar
          </button>
          <button type="submit" class="btn btn-primary">Abrir lista</button>
        </div>
      </form>
    </div>

    <!-- Toast -->
    <div v-if="toastMessage" class="toast" :class="{ error: toastIsError }" role="status">
      {{ toastMessage }}
    </div>
  </div>
</template>
