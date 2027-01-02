<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from './api'
import ConfirmModal from './components/ConfirmModal.vue'
import GroupTab from './components/GroupTab.vue'
import InstallBanner from './components/InstallBanner.vue'
import InstallGuideModal from './components/InstallGuideModal.vue'
import ListTab from './components/ListTab.vue'
import OnboardingModal from './components/OnboardingModal.vue'
import PrivacyModal from './components/PrivacyModal.vue'
import SettlementTab from './components/SettlementTab.vue'
import WhatsNewModal from './components/WhatsNewModal.vue'
import type { EventDetail, EventSummary, ItemType, SettlementResponse } from './types'
import { LATEST_RELEASE } from './utils/changelog'
import { formatCurrency, getInitials } from './utils/format'
import { shareOrCopy } from './utils/share'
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
} from './utils/storage'
import {
  canAutoReloadForBuild,
  checkForAppUpdate,
  consumeResumeState,
  triggerAppReload,
} from './utils/version'

const events = ref<EventSummary[]>([])
const activeEvent = ref<EventDetail | null>(null)
const settlement = ref<SettlementResponse | null>(null)
const myParticipantId = ref<number | null>(null)
const activeTab = ref<'list' | 'settlement' | 'group'>('list')
const loading = ref(true)
const refreshing = ref(false)
const errorMessage = ref('')

// Create Event Modal
const showCreateModal = ref(false)
const createName = ref('')
const createDesc = ref('')
const createHoneypot = ref('')
const createParticipantInput = ref('')
const createParticipants = ref<string[]>([])

// Join by Code Modal
const showCodeModal = ref(false)
const codeInput = ref('')

// Remove event card confirmation
const pendingForget = ref<{ code: string; name: string } | null>(null)

// First-visit onboarding, What's New & PWA install prompt
const showOnboarding = ref(false)
const showWhatsNew = ref(false)
const showPrivacy = ref(false)
const showInstallGuide = ref(false)
const updateAvailable = ref(false)
const pendingBuildId = ref<string | null>(null)
type InstallPromptEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> }
const deferredInstallPrompt = ref<InstallPromptEvent | null>(null)

function detectStandalone(): boolean {
  if (typeof window === 'undefined') return false
  const nav = window.navigator as Navigator & { standalone?: boolean }
  return window.matchMedia?.('(display-mode: standalone)').matches || nav.standalone === true
}

const isStandalone = ref(detectStandalone())
const installBannerDismissed = ref(hasDismissedInstallBanner())
const showInstallBanner = computed(() => !isStandalone.value && !installBannerDismissed.value)

function closeOnboarding() {
  markOnboardingSeen()
  markReleaseSeen(LATEST_RELEASE.id)
  showOnboarding.value = false
}

function closeWhatsNew() {
  markReleaseSeen(LATEST_RELEASE.id)
  showWhatsNew.value = false
}

function openPrivacy() {
  showPrivacy.value = true
}

function closePrivacy() {
  showPrivacy.value = false
  if (
    typeof window !== 'undefined' &&
    (window.location.pathname === '/privacidad' || new URLSearchParams(window.location.search).get('privacy') === '1')
  ) {
    window.history.replaceState({}, '', '/')
  }
}

function hasAnyModalOpen(): boolean {
  if (
    showCreateModal.value ||
    showCodeModal.value ||
    pendingForget.value !== null ||
    showOnboarding.value ||
    showWhatsNew.value ||
    showPrivacy.value ||
    showInstallGuide.value
  ) {
    return true
  }
  return typeof document !== 'undefined' && document.querySelector('.modal-backdrop') !== null
}

function applyAppUpdate() {
  const resume = activeEvent.value
    ? { shareCode: activeEvent.value.share_code, tab: activeTab.value }
    : null
  triggerAppReload(pendingBuildId.value, resume)
}

async function maybeCheckForUpdate(force = false, allowAutoReload = false): Promise<boolean> {
  if (!import.meta.env.PROD) return false
  const result = await checkForAppUpdate({ force })
  if (!result.hasUpdate) return false

  pendingBuildId.value = result.remoteBuildId
  if (
    allowAutoReload &&
    !hasAnyModalOpen() &&
    result.remoteBuildId &&
    canAutoReloadForBuild(result.remoteBuildId)
  ) {
    applyAppUpdate()
    return true
  }

  updateAvailable.value = true
  return false
}

async function triggerInstall() {
  if (!deferredInstallPrompt.value) return
  await deferredInstallPrompt.value.prompt()
  const choice = await deferredInstallPrompt.value.userChoice
  if (choice.outcome === 'accepted') {
    isStandalone.value = true
  }
  deferredInstallPrompt.value = null
}

async function handleBannerInstall() {
  if (deferredInstallPrompt.value) {
    await triggerInstall()
    return
  }
  showInstallGuide.value = true
}

function handleDismissInstallBanner() {
  dismissInstallBanner()
  installBannerDismissed.value = true
}

function handleBeforeInstallPrompt(event: Event) {
  event.preventDefault()
  deferredInstallPrompt.value = event as InstallPromptEvent
}

function handleAppInstalled() {
  isStandalone.value = true
  deferredInstallPrompt.value = null
}

// Toast
const toastMessage = ref('')
const toastIsError = ref(false)
let toastTimer: number | undefined

const isEmptyHome = computed(() => !activeEvent.value && !loading.value && events.value.length === 0)
const hasDemoInList = computed(() =>
  events.value.some((ev) => ev.is_demo || ev.share_code === 'EJEMPLO'),
)

const activeTabIndex = computed(() => {
  if (activeTab.value === 'settlement') return 1
  if (activeTab.value === 'group') return 2
  return 0
})

const activeListItems = computed(() => activeEvent.value?.items ?? [])

const activePendingCount = computed(
  () => activeListItems.value.filter((item) => !item.purchased).length,
)

const activePurchasedCount = computed(
  () => activeListItems.value.filter((item) => item.purchased).length,
)

const activeProgressPercent = computed(() => {
  const total = activeListItems.value.length
  if (total === 0) return 0
  return Math.round((activePurchasedCount.value / total) * 100)
})

const activeTotalCents = computed(() => {
  if (settlement.value) return settlement.value.total_cents
  return (activeEvent.value?.items ?? []).reduce(
    (sum, item) => sum + (item.purchased && item.item_type !== 'bring' ? item.amount_cents : 0),
    0,
  )
})

const myParticipantInitials = computed(() => {
  if (!activeEvent.value || myParticipantId.value === null) return ''
  const found = activeEvent.value.participants.find((p) => p.id === myParticipantId.value)
  return found ? getInitials(found.name) : ''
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

async function handleShareEvent(payload: { name: string; url: string }) {
  const result = await shareOrCopy({
    title: `PerolGo — ${payload.name}`,
    text: `Únete a la lista de "${payload.name}" en PerolGo:`,
    url: payload.url,
  })
  if (result === 'copied') notify('Enlace copiado')
  else if (result === 'manual') notify(`Copia manualmente: ${payload.url}`)
}

async function handleShareText(payload: { title: string; text: string }) {
  const result = await shareOrCopy({
    title: payload.title,
    text: payload.text,
  })
  if (result === 'copied') notify('Resumen copiado')
  else if (result === 'manual') notify('No se pudo copiar automáticamente', true)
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
    events.value = await api.lookupEvents(savedCodes)
  } catch (err) {
    errorMessage.value = err instanceof Error ? err.message : 'No se pudieron cargar tus eventos.'
  } finally {
    loading.value = false
  }
}

function syncMyIdentity(detail: EventDetail) {
  const saved = getMyParticipantId(detail.share_code)
  if (saved !== null && detail.participants.some((p) => p.id === saved)) {
    myParticipantId.value = saved
  } else {
    myParticipantId.value = null
  }
}

function handleSetMyParticipant(participantId: number | null) {
  if (!activeEvent.value) return
  myParticipantId.value = participantId
  setMyParticipantId(activeEvent.value.share_code, participantId)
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
    syncMyIdentity(detail)
    activeTab.value = tab
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo abrir el evento.', true)
  } finally {
    loading.value = false
  }
}

async function openDemoEvent() {
  if (showOnboarding.value) {
    closeOnboarding()
  }
  await openEvent(0, 'list')
}

async function refreshActiveEvent(showFeedback = false) {
  if (!activeEvent.value || refreshing.value) return
  if (showFeedback) {
    const reloaded = await maybeCheckForUpdate(true, true)
    if (reloaded) return
  }
  refreshing.value = true
  try {
    const id = activeEvent.value.id
    const [detail, settled] = await Promise.all([api.getEvent(id), api.getSettlement(id)])
    activeEvent.value = detail
    settlement.value = settled
    syncMyIdentity(detail)
    if (showFeedback) notify('Datos actualizados')
  } catch (err) {
    if (showFeedback) {
      notify(err instanceof Error ? err.message : 'No se pudo actualizar.', true)
    }
  } finally {
    refreshing.value = false
  }
}

async function goHome() {
  activeEvent.value = null
  settlement.value = null
  myParticipantId.value = null
  await loadEvents()
}

function confirmForgetEvent() {
  if (!pendingForget.value) return
  const code = pendingForget.value.code
  pendingForget.value = null
  removeSavedCode(code)
  events.value = events.value.filter((ev) => ev.share_code !== code)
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
      website: createHoneypot.value,
    })
    saveCode(created.share_code)
    showCreateModal.value = false
    createName.value = ''
    createDesc.value = ''
    createHoneypot.value = ''
    createParticipants.value = []
    createParticipantInput.value = ''
    notify('Evento creado')
    await openEvent(created.id, 'list')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo crear el evento.', true)
  }
}

async function openByCode(
  rawCode: string,
  silentError = false,
  tab: 'list' | 'settlement' | 'group' = 'list',
): Promise<boolean> {
  const code = rawCode.trim().toUpperCase()
  if (!code) return false
  try {
    const detail = await api.getEventByCode(code)
    saveCode(detail.share_code)
    await openEvent(detail.id, tab)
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
  item_type?: ItemType
  category: string
  quantity?: string
  assigned_to_id?: number | null
}) {
  if (!activeEvent.value) return
  try {
    await api.addItem(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify(payload.item_type === 'bring' ? 'Añadido a A llevar' : 'Artículo añadido')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo añadir el artículo.', true)
  }
}

async function handleAddDirectExpense(payload: {
  title: string
  category: string
  purchased: boolean
  paid_by_id: number | null
  amount_cents: number
  split_between_ids?: number[] | null
}) {
  if (!activeEvent.value) return
  try {
    await api.addItem(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify('Gasto añadido')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo añadir el gasto.', true)
  }
}

async function handleUpdateItem(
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

async function handleDeleteItems(itemIds: number[]) {
  if (!activeEvent.value || itemIds.length === 0) return
  try {
    const eid = activeEvent.value.id
    await Promise.all(itemIds.map((id) => api.deleteItem(eid, id)))
    await refreshActiveEvent()
    notify(itemIds.length === 1 ? 'Gasto eliminado' : 'Ticket eliminado')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo eliminar el gasto.', true)
  }
}

async function handleBulkPurchase(payload: {
  item_ids: number[]
  paid_by_id: number | null
  amount_cents: number
  group_label?: string
  split_between_ids?: number[] | null
  item_amounts_cents?: Record<number, number> | null
  item_split_between_ids?: Record<number, number[] | null> | null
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
    notify(`${name} añadido`)
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo añadir el participante.', true)
  }
}

async function handleRemoveParticipant(participantId: number) {
  if (!activeEvent.value) return
  try {
    await api.removeParticipant(activeEvent.value.id, participantId)
    await refreshActiveEvent()
    notify('Participante quitado')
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

async function handleSettleTransfer(payload: {
  from_id: number
  to_id: number
  amount_cents: number
}) {
  if (!activeEvent.value) return
  try {
    await api.recordPayment(activeEvent.value.id, payload)
    await refreshActiveEvent()
    notify('Deuda saldada')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo registrar el pago.', true)
  }
}

async function handleUndoPayment(paymentId: number) {
  if (!activeEvent.value) return
  try {
    await api.undoPayment(activeEvent.value.id, paymentId)
    await refreshActiveEvent()
    notify('Pago deshecho')
  } catch (err) {
    notify(err instanceof Error ? err.message : 'No se pudo deshacer el pago.', true)
  }
}

function progressPercent(ev: EventSummary): number {
  if (ev.item_count === 0) return 0
  return Math.round((ev.purchased_count / ev.item_count) * 100)
}

function maybeShowWhatsNew() {
  if (hasSeenOnboarding() && !hasSeenRelease(LATEST_RELEASE.id)) {
    showWhatsNew.value = true
  }
}

async function handleVisibilityChange() {
  if (document.visibilityState !== 'visible') return
  const reloaded = await maybeCheckForUpdate(false, true)
  if (reloaded) return
  if (activeEvent.value) {
    refreshActiveEvent(false)
  } else {
    loadEvents()
  }
}

onMounted(async () => {
  document.addEventListener('visibilitychange', handleVisibilityChange)
  window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
  window.addEventListener('appinstalled', handleAppInstalled)

  const params = new URLSearchParams(window.location.search)
  const urlCode = params.get('code')
  if (urlCode) {
    const cleanUrl = `${window.location.pathname}${window.location.hash}`
    window.history.replaceState({}, '', cleanUrl)
    const opened = await openByCode(urlCode)
    if (opened) {
      maybeShowWhatsNew()
      return
    }
  }

  const resumed = consumeResumeState()
  if (resumed) {
    const opened = await openByCode(resumed.shareCode, true, resumed.tab)
    if (opened) {
      maybeShowWhatsNew()
      return
    }
  }

  await loadEvents()
  const isPrivacyUrl =
    window.location.pathname === '/privacidad' || params.get('privacy') === '1'
  if (isPrivacyUrl) {
    showPrivacy.value = true
    return
  }
  if (!hasSeenOnboarding()) {
    markReleaseSeen(LATEST_RELEASE.id)
    showOnboarding.value = true
  } else {
    maybeShowWhatsNew()
  }
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
  window.removeEventListener('appinstalled', handleAppInstalled)
})
</script>

<template>
  <div class="app-shell">
    <div class="ambient-bg" aria-hidden="true">
      <div class="ceramic-glow"></div>
    </div>

    <!-- Topbar -->
    <header class="topbar">
      <div class="topbar-inner">
        <button type="button" class="brand" @click="goHome">
          <img src="/icon.svg" alt="" class="brand-mark" />
          <span>Perol<span class="brand-dot">Go</span></span>
        </button>

        <div v-if="!isEmptyHome" class="topbar-actions">
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            @click="showCodeModal = true"
          >
            <span class="hide-xs">Entrar con código</span>
            <span class="show-xs">Código</span>
          </button>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            @click="showCreateModal = true"
          >
            <span class="hide-xs">+ Nuevo evento</span>
            <span class="show-xs">+ Nuevo</span>
          </button>
        </div>
      </div>
    </header>

    <main class="container">
      <div v-if="updateAvailable" class="update-banner" role="status">
        <span class="update-banner-text">
          <span class="event-live-dot" aria-hidden="true"></span>
          Nueva versión de PerolGo disponible
        </span>
        <button type="button" class="btn btn-primary btn-sm" @click="applyAppUpdate">
          Actualizar
        </button>
      </div>

      <div v-if="errorMessage" class="notice-box">
        {{ errorMessage }}
      </div>

      <Transition name="view-fade" mode="out-in">
        <!-- Home View -->
        <div v-if="!activeEvent" key="home">
          <div v-if="loading" class="card empty-state">
            <p>Cargando...</p>
          </div>

          <div v-else-if="events.length === 0" class="card empty-state">
            <span class="trust-pill">Gratis · Sin registro</span>
            <h2>Tus eventos aparecerán aquí</h2>
            <p>Crea un evento o introduce el código que te han pasado.</p>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary" @click="showCreateModal = true">
                + Nuevo evento
              </button>
              <button type="button" class="btn btn-secondary" @click="showCodeModal = true">
                Entrar con código
              </button>
            </div>
            <div class="empty-secondary-links">
              <button
                type="button"
                class="btn btn-ghost btn-sm"
                @click="openDemoEvent"
              >
                Ver perol de ejemplo
              </button>
              <button
                type="button"
                class="btn btn-ghost btn-sm"
                @click="showOnboarding = true"
              >
                Cómo funciona
              </button>
            </div>
          </div>

          <template v-else>
            <div class="page-head page-head-row stagger-in" style="--stagger-i: 0">
              <div>
                <span class="eyebrow">
                  PEROLGO · {{ events.length }} {{ events.length === 1 ? 'EVENTO ACTIVO' : 'EVENTOS ACTIVOS' }}
                </span>
                <h1>Tus eventos</h1>
              </div>
              <button
                v-if="!hasDemoInList"
                type="button"
                class="btn btn-ghost btn-sm"
                @click="openDemoEvent"
              >
                Ver ejemplo
              </button>
            </div>

            <div class="trust-banner-row stagger-in" style="--stagger-i: 0">
              <span class="trust-pill">Gratis · Sin registro</span>
            </div>

            <section class="event-grid">
              <div
                v-for="(ev, idx) in events"
                :key="ev.id"
                class="card event-card stagger-in"
                :class="{ featured: idx === 0 }"
                :style="{ '--stagger-i': idx + 1 }"
                role="button"
                tabindex="0"
                @click="openEvent(ev.id, 'list')"
                @keydown.enter="openEvent(ev.id, 'list')"
              >
                <div class="event-card-head-row">
                  <span class="event-code-tag">
                    <span v-if="idx === 0 && !ev.is_demo" class="event-live-dot" aria-hidden="true"></span>
                    {{ ev.is_demo ? 'EJEMPLO' : ev.share_code }}
                  </span>
                  <div class="event-card-actions">
                    <button
                      type="button"
                      class="btn btn-ghost btn-icon"
                      title="Compartir enlace"
                      :aria-label="`Compartir ${ev.name}`"
                      @click.stop="handleShareEvent({ name: ev.name, url: buildEventShareUrl(ev.share_code) })"
                    >
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="18" cy="5" r="3" />
                        <circle cx="6" cy="12" r="3" />
                        <circle cx="18" cy="19" r="3" />
                        <line x1="8.59" y1="13.51" x2="15.42" y2="17.49" />
                        <line x1="15.41" y1="6.51" x2="8.59" y2="10.49" />
                      </svg>
                    </button>
                    <button
                      type="button"
                      class="btn btn-ghost btn-icon"
                      title="Quitar de mi lista"
                      :aria-label="`Quitar ${ev.name} de mi lista`"
                      @click.stop="pendingForget = { code: ev.share_code, name: ev.name }"
                    >
                      ×
                    </button>
                  </div>
                </div>

                <div class="event-card-top">
                  <h2 class="event-card-title">{{ ev.name }}</h2>
                  <span class="event-card-sub">
                    {{ ev.participant_count }} {{ ev.participant_count === 1 ? 'persona' : 'personas' }} ·
                    {{ ev.purchased_count }}/{{ ev.item_count }} completados
                  </span>
                </div>

                <div class="progress-track">
                  <div
                    class="progress-fill"
                    :class="{ done: ev.item_count > 0 && ev.purchased_count === ev.item_count }"
                    :style="{ width: `${progressPercent(ev)}%` }"
                  />
                </div>

                <div class="event-card-meta">
                  <div>
                    <span class="event-amount-label">Total gastado</span>
                    <span class="event-card-total">{{ formatCurrency(ev.total_cents, ev.currency) }}</span>
                  </div>
                  <span
                    v-if="ev.item_count > 0 && ev.purchased_count === ev.item_count"
                    class="pill pill-positive"
                  >
                    ✓ Completa
                  </span>
                </div>
              </div>
            </section>
          </template>

          <InstallBanner
            v-if="!loading && showInstallBanner"
            :style="{ '--stagger-i': events.length + 1 }"
            @install="handleBannerInstall"
            @dismiss="handleDismissInstallBanner"
          />
        </div>

        <!-- Event Detail View -->
        <div v-else :key="`event-${activeEvent.id}`">
          <div class="detail-top-row">
            <button type="button" class="back-link" @click="goHome">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="15 18 9 12 15 6" />
              </svg>
              Eventos
            </button>

            <div class="detail-top-right">
              <label v-if="activeEvent.participants.length > 0" class="identity-pill">
                <span v-if="myParticipantInitials" class="identity-dot" aria-hidden="true">
                  {{ myParticipantInitials }}
                </span>
                <span class="identity-label">Soy</span>
                <select
                  class="identity-select"
                  :value="myParticipantId ? String(myParticipantId) : ''"
                  aria-label="¿Quién eres en este evento?"
                  @change="
                    handleSetMyParticipant(
                      ($event.target as HTMLSelectElement).value
                        ? Number(($event.target as HTMLSelectElement).value)
                        : null,
                    )
                  "
                >
                  <option value="">Elegir...</option>
                  <option v-for="p in activeEvent.participants" :key="p.id" :value="String(p.id)">
                    {{ p.name }}
                  </option>
                </select>
              </label>

              <button
                type="button"
                class="btn btn-ghost btn-icon refresh-btn"
                :class="{ spinning: refreshing }"
                title="Actualizar datos"
                aria-label="Actualizar datos"
                @click="refreshActiveEvent(true)"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M21 12a9 9 0 1 1-2.64-6.36L21 8" />
                  <polyline points="21 3 21 8 16 8" />
                </svg>
              </button>
            </div>
          </div>

          <!-- Obsidian Monolith Event Hero -->
          <section class="event-hero">
            <div class="event-hero-top">
              <div>
                <h1 class="detail-title">{{ activeEvent.name }}</h1>
                <p v-if="activeEvent.description" class="detail-desc">{{ activeEvent.description }}</p>
                <p v-else class="detail-desc">
                  {{ activeEvent.participants.length }}
                  {{ activeEvent.participants.length === 1 ? 'participante' : 'participantes' }}
                </p>
              </div>
              <span class="hero-code-chip">
                <span class="event-live-dot" aria-hidden="true"></span>
                {{ activeEvent.share_code }}
              </span>
            </div>

            <div class="event-hero-stats">
              <div>
                <div class="hero-stat-label">Gasto acumulado</div>
                <div class="hero-big-num">{{ formatCurrency(activeTotalCents, activeEvent.currency) }}</div>
              </div>
              <div class="hero-right-stat">
                <div class="hero-stat-label">Lista completada</div>
                <div class="hero-progress-num">
                  {{ activePurchasedCount }} / {{ activeListItems.length }}
                </div>
                <div class="progress-track">
                  <div
                    class="progress-fill"
                    :class="{ done: activeListItems.length > 0 && activePurchasedCount === activeListItems.length }"
                    :style="{ width: `${activeProgressPercent}%` }"
                  />
                </div>
              </div>
            </div>
          </section>

          <!-- Elastic Morphing Segmented Tabs -->
          <nav class="tabs" aria-label="Secciones del evento">
            <span
              class="tabs-thumb"
              :style="{ transform: `translateX(${activeTabIndex * 100}%)` }"
              aria-hidden="true"
            />
            <button
              type="button"
              class="tab-btn"
              :class="{ active: activeTab === 'list' }"
              @click="activeTab = 'list'"
            >
              Lista
              <span v-if="activePendingCount > 0" class="tab-badge">{{ activePendingCount }}</span>
            </button>
            <button
              type="button"
              class="tab-btn"
              :class="{ active: activeTab === 'settlement' }"
              @click="activeTab = 'settlement'"
            >
              Cuadre
              <span v-if="settlement && settlement.transfers.length > 0" class="tab-badge">
                {{ settlement.transfers.length }}
              </span>
            </button>
            <button
              type="button"
              class="tab-btn"
              :class="{ active: activeTab === 'group' }"
              @click="activeTab = 'group'"
            >
              Grupo
              <span v-if="activeEvent.participants.length > 0" class="tab-badge">
                {{ activeEvent.participants.length }}
              </span>
            </button>
          </nav>

          <Transition name="tab-fade" mode="out-in">
            <ListTab
              v-if="activeTab === 'list'"
              key="list"
              :event="activeEvent"
              :my-participant-id="myParticipantId"
              @set-my-participant="handleSetMyParticipant"
              @add-item="handleAddItem"
              @update-item="handleUpdateItem"
              @delete-item="handleDeleteItem"
              @bulk-purchase="handleBulkPurchase"
            />
            <SettlementTab
              v-else-if="activeTab === 'settlement'"
              key="settlement"
              :event="activeEvent"
              :settlement="settlement"
              :my-participant-id="myParticipantId"
              @share-text="handleShareText"
              @settle="handleSettleTransfer"
              @undo-payment="handleUndoPayment"
              @add-direct-expense="handleAddDirectExpense"
              @update-item="handleUpdateItem"
              @bulk-purchase="handleBulkPurchase"
              @delete-items="handleDeleteItems"
            />
            <GroupTab
              v-else
              key="group"
              :event="activeEvent"
              @add-participant="handleAddParticipant"
              @remove-participant="handleRemoveParticipant"
              @update-event="handleUpdateEvent"
              @delete-event="handleDeleteEvent"
              @copy-text="copyText"
              @share-event="handleShareEvent"
            />
          </Transition>
        </div>
      </Transition>
    </main>

    <footer class="app-footer">
      <span>PerolGo</span>
      <span aria-hidden="true">·</span>
      <span>Gratis y sin registro</span>
      <span aria-hidden="true">·</span>
      <button type="button" class="footer-link" @click="openPrivacy">
        Privacidad
      </button>
    </footer>

    <!-- Create Event Modal -->
    <div v-if="showCreateModal" class="modal-backdrop" @click.self="showCreateModal = false">
      <form class="modal-panel" @submit.prevent="handleCreateEvent">
        <h3>Nuevo evento</h3>

        <input
          v-model="createHoneypot"
          type="text"
          name="website"
          tabindex="-1"
          autocomplete="off"
          aria-hidden="true"
          style="position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; pointer-events: none"
        />

        <div class="field">
          <label for="new-ev-name">Nombre</label>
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
          <label for="new-ev-part">Participantes (separados por comas)</label>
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
        <h3>Entrar con código</h3>
        <div class="field">
          <label for="share-code-input">Código</label>
          <input
            id="share-code-input"
            v-model="codeInput"
            class="input"
            type="text"
            placeholder="Ej. ELPY3H"
            style="text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600"
            required
          />
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showCodeModal = false">
            Cancelar
          </button>
          <button type="submit" class="btn btn-primary">Entrar</button>
        </div>
      </form>
    </div>

    <!-- Remove Event Card Confirmation Modal -->
    <ConfirmModal
      :open="pendingForget !== null"
      title="Quitar de tu lista"
      :message="`¿Quitar &quot;${pendingForget?.name ?? ''}&quot; de tu lista? No se borra para el resto del grupo.`"
      confirm-label="Quitar"
      :danger="true"
      @cancel="pendingForget = null"
      @confirm="confirmForgetEvent"
    />

    <!-- First-visit Onboarding Modal -->
    <OnboardingModal
      :open="showOnboarding"
      :can-install-prompt="deferredInstallPrompt !== null"
      @close="closeOnboarding"
      @install="triggerInstall"
      @open-demo="openDemoEvent"
    />

    <!-- Returning-user What's New Modal (shown once per release ID via localStorage) -->
    <WhatsNewModal
      :open="showWhatsNew"
      :release="LATEST_RELEASE"
      @close="closeWhatsNew"
    />

    <!-- Privacy Policy Modal -->
    <PrivacyModal :open="showPrivacy" @close="closePrivacy" />

    <!-- Add to Home Screen Guide Modal (iOS / fallback browsers) -->
    <InstallGuideModal :open="showInstallGuide" @close="showInstallGuide = false" />

    <!-- Toast -->
    <div v-if="toastMessage" class="toast" :class="{ error: toastIsError }" role="status">
      {{ toastMessage }}
    </div>
  </div>
</template>
