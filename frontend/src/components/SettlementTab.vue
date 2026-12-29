<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EventDetail, SettlementPayment, SettlementResponse, TransferInstruction } from '../types'
import {
  buildExpenseList,
  buildShareSummary,
  centsToInputValue,
  formatCurrency,
  getInitials,
  groupBreakdownEntries,
  parseEuroToCents,
  type ExpenseListEntry,
} from '../utils/format'
import { buildWhatsAppUrl } from '../utils/share'
import { buildEventShareUrl } from '../utils/storage'
import ConfirmModal from './ConfirmModal.vue'
import SlideToSettle from './SlideToSettle.vue'

const props = defineProps<{
  event: EventDetail
  settlement: SettlementResponse | null
  myParticipantId: number | null
}>()

const emit = defineEmits<{
  shareText: [payload: { title: string; text: string }]
  settle: [payload: { from_id: number; to_id: number; amount_cents: number }]
  undoPayment: [paymentId: number]
  addDirectExpense: [
    payload: {
      title: string
      category: string
      purchased: boolean
      paid_by_id: number | null
      amount_cents: number
      split_between_ids?: number[] | null
    },
  ]
  updateItem: [
    itemId: number,
    payload: {
      title?: string
      paid_by_id?: number | null
      amount_cents?: number
      split_between_ids?: number[] | null
    },
  ]
  bulkPurchase: [
    payload: {
      item_ids: number[]
      paid_by_id: number | null
      amount_cents: number
      group_label?: string
      split_between_ids?: number[] | null
      item_amounts_cents?: Record<number, number> | null
      item_split_between_ids?: Record<number, number[] | null> | null
    },
  ]
  deleteItems: [itemIds: number[]]
}>()

const expandedParticipantId = ref<number | null>(null)
const expandedExpenseKey = ref<string | null>(null)
const pendingUndoPayment = ref<SettlementPayment | null>(null)
const pendingDeleteExpense = ref<ExpenseListEntry | null>(null)

function confirmUndoPayment() {
  if (!pendingUndoPayment.value) return
  const id = pendingUndoPayment.value.id
  pendingUndoPayment.value = null
  emit('undoPayment', id)
}

function confirmDeleteExpense() {
  if (!pendingDeleteExpense.value) return
  const ids = pendingDeleteExpense.value.items.map((i) => i.id)
  pendingDeleteExpense.value = null
  showExpenseModal.value = false
  editingExpense.value = null
  expandedExpenseKey.value = null
  emit('deleteItems', ids)
}

// Unified Direct Expense / Edit Expense & Ticket modal
const showExpenseModal = ref(false)
const editingExpense = ref<ExpenseListEntry | null>(null)
const expTitle = ref('')
const expAmount = ref('')
const expPaidById = ref('')
const expError = ref('')
const expItemAmounts = ref<Record<number, string>>({})
const expItemSplitModes = ref<Record<number, 'all' | 'custom'>>({})
const expItemSplitIds = ref<Record<number, number[]>>({})
const expItemError = ref('')
const expSplitMode = ref<'all' | 'custom'>('all')
const expSplitIds = ref<number[]>([])

const expenseList = computed(() =>
  buildExpenseList(props.event.items, props.event.participants),
)

const settledTotalCents = computed(() =>
  (props.settlement?.payments ?? []).reduce((sum, p) => sum + p.amount_cents, 0),
)

const expensesTotalCents = computed(() =>
  expenseList.value.reduce((sum, e) => sum + e.amount_cents, 0),
)

const myBalance = computed(() => {
  if (!props.myParticipantId || !props.settlement) return null
  return props.settlement.balances.find((b) => b.participant_id === props.myParticipantId) ?? null
})

const myPendingTransfers = computed(() => {
  if (!props.myParticipantId || !props.settlement) return []
  return props.settlement.transfers.filter(
    (t) => t.from_id === props.myParticipantId || t.to_id === props.myParticipantId,
  )
})

const openSections = ref({
  transfers: true,
  settled: false,
  balance: false,
  expenses: false,
})

function toggleSection(key: keyof typeof openSections.value) {
  openSections.value[key] = !openSections.value[key]
}

function toggleExpand(participantId: number) {
  expandedParticipantId.value = expandedParticipantId.value === participantId ? null : participantId
}

function toggleExpenseExpand(exp: ExpenseListEntry) {
  if (exp.is_group) {
    expandedExpenseKey.value = expandedExpenseKey.value === exp.key ? null : exp.key
  } else {
    openEditExpenseModal(exp)
  }
}

function shareSummary() {
  if (!props.settlement) return
  emit('shareText', {
    title: `Cuadre — ${props.event.name}`,
    text: buildShareSummary(props.event.name, props.settlement),
  })
}

function settledWhatsAppUrl(p: SettlementPayment): string {
  const url = buildEventShareUrl(props.event.share_code)
  const amount = formatCurrency(p.amount_cents, props.settlement?.currency ?? props.event.currency)
  return buildWhatsAppUrl(
    `✅ ${p.from_name} ya ha saldado ${amount} con ${p.to_name} en «${props.event.name}».\n${url}\nCódigo: ${props.event.share_code}`,
  )
}

function expenseWhatsAppUrl(exp: ExpenseListEntry): string {
  const url = buildEventShareUrl(props.event.share_code)
  const amount = formatCurrency(exp.amount_cents, props.settlement?.currency ?? props.event.currency)
  return buildWhatsAppUrl(
    `🧾 ${exp.payer_name} ha añadido «${exp.label}» (${amount}) en «${props.event.name}».\n${url}\nCódigo: ${props.event.share_code}`,
  )
}

function handleSettle(t: TransferInstruction) {
  emit('settle', {
    from_id: t.from_id,
    to_id: t.to_id,
    amount_cents: t.amount_cents,
  })
}

const expCustomTotalCents = computed(() => {
  if (!editingExpense.value?.is_group) return 0
  return editingExpense.value.items.reduce(
    (sum, it) => sum + parseEuroToCents(expItemAmounts.value[it.id] ?? ''),
    0,
  )
})

const isEditingPartialTicket = computed(
  () =>
    Boolean(editingExpense.value?.is_group) &&
    editingExpense.value!.items.length > 1 &&
    expSplitMode.value === 'custom',
)

function switchExpItemSplitMode(itemId: number, mode: 'all' | 'custom') {
  expItemSplitModes.value[itemId] = mode
  if (!expItemSplitIds.value[itemId]) {
    expItemSplitIds.value[itemId] = []
  }
  expItemError.value = ''
}

function toggleExpItemSplitId(itemId: number, participantId: number) {
  const current = expItemSplitIds.value[itemId] ?? []
  expItemSplitIds.value[itemId] = current.includes(participantId)
    ? current.filter((x) => x !== participantId)
    : [...current, participantId]
  expItemError.value = ''
}

function openExpenseModal() {
  editingExpense.value = null
  expTitle.value = ''
  expAmount.value = ''
  expPaidById.value = ''
  expError.value = ''
  expItemAmounts.value = {}
  expItemSplitModes.value = {}
  expItemSplitIds.value = {}
  expItemError.value = ''
  expSplitMode.value = 'all'
  expSplitIds.value = []
  showExpenseModal.value = true
}

function openEditExpenseModal(exp: ExpenseListEntry) {
  editingExpense.value = exp
  expTitle.value = exp.label
  expAmount.value = centsToInputValue(exp.amount_cents)
  expPaidById.value = exp.paid_by_id ? String(exp.paid_by_id) : ''
  expError.value = ''
  expItemError.value = ''

  const perItem: Record<number, string> = {}
  const perItemModes: Record<number, 'all' | 'custom'> = {}
  const perItemIds: Record<number, number[]> = {}
  let hasAnyPartial = false

  for (const it of exp.items) {
    perItem[it.id] = centsToInputValue(it.amount_cents)
    const split = it.split_between_ids
    if (split && split.length > 0 && split.length < props.event.participants.length) {
      perItemModes[it.id] = 'custom'
      perItemIds[it.id] = [...split]
      hasAnyPartial = true
    } else {
      perItemModes[it.id] = 'all'
      perItemIds[it.id] = []
    }
  }
  expItemAmounts.value = perItem
  expItemSplitModes.value = perItemModes
  expItemSplitIds.value = perItemIds

  if (exp.is_group) {
    expSplitMode.value = hasAnyPartial ? 'custom' : 'all'
    expSplitIds.value = []
  } else {
    const existingSplit = exp.split_between_ids
    if (existingSplit && existingSplit.length > 0 && existingSplit.length < props.event.participants.length) {
      expSplitMode.value = 'custom'
      expSplitIds.value = [...existingSplit]
    } else {
      expSplitMode.value = 'all'
      expSplitIds.value = []
    }
  }
  showExpenseModal.value = true
}

function toggleSplitParticipant(id: number) {
  expSplitIds.value = expSplitIds.value.includes(id)
    ? expSplitIds.value.filter((x) => x !== id)
    : [...expSplitIds.value, id]
}

function submitDirectExpense() {
  const title = expTitle.value.trim()
  if (!title) return
  if (!expPaidById.value) {
    expError.value = 'El pagador es obligatorio.'
    return
  }
  expError.value = ''
  const splitPayload =
    expSplitMode.value === 'custom' &&
    expSplitIds.value.length > 0 &&
    expSplitIds.value.length < props.event.participants.length
      ? [...expSplitIds.value]
      : null

  if (editingExpense.value) {
    if (editingExpense.value.is_group) {
      if (expSplitMode.value === 'custom' && editingExpense.value.items.length > 1) {
        const perItem: Record<number, number> = {}
        const perItemSplits: Record<number, number[] | null> = {}
        let total = 0
        for (const it of editingExpense.value.items) {
          const cents = parseEuroToCents(expItemAmounts.value[it.id] ?? '')
          if (cents <= 0) {
            expItemError.value = `Introduce el precio de «${it.title}».`
            return
          }
          const mode = expItemSplitModes.value[it.id] ?? 'all'
          const ids = expItemSplitIds.value[it.id] ?? []
          if (mode === 'custom' && ids.length === 0) {
            expItemError.value = `Selecciona al menos un participante para «${it.title}».`
            return
          }
          perItem[it.id] = cents
          perItemSplits[it.id] =
            mode === 'custom' && ids.length > 0 && ids.length < props.event.participants.length
              ? [...ids]
              : null
          total += cents
        }
        expItemError.value = ''
        emit('bulkPurchase', {
          item_ids: editingExpense.value.items.map((i) => i.id),
          paid_by_id: Number(expPaidById.value),
          amount_cents: total,
          group_label: title,
          item_amounts_cents: perItem,
          item_split_between_ids: perItemSplits,
        })
      } else {
        const amount = parseEuroToCents(expAmount.value)
        if (amount <= 0) return
        emit('bulkPurchase', {
          item_ids: editingExpense.value.items.map((i) => i.id),
          paid_by_id: Number(expPaidById.value),
          amount_cents: amount,
          group_label: title,
          split_between_ids: null,
        })
      }
    } else if (editingExpense.value.items[0]) {
      const amount = parseEuroToCents(expAmount.value)
      if (amount <= 0) return
      emit('updateItem', editingExpense.value.items[0].id, {
        title,
        paid_by_id: Number(expPaidById.value),
        amount_cents: amount,
        split_between_ids: splitPayload,
      })
    }
  } else {
    const amount = parseEuroToCents(expAmount.value)
    if (amount <= 0) return
    emit('addDirectExpense', {
      title,
      category: 'Varios',
      purchased: true,
      paid_by_id: Number(expPaidById.value),
      amount_cents: amount,
      split_between_ids: splitPayload,
    })
  }
  showExpenseModal.value = false
  editingExpense.value = null
}
</script>

<template>
  <div v-if="!settlement" class="card empty-state">
    <p>Calculando...</p>
  </div>

  <div v-else>
    <!-- Direct expense action strip (Total gastado lives in Event Hero above) -->
    <div v-if="event.participants.length > 0" class="card kpi-card total-banner">
      <div>
        <div class="kpi-label">Gastos fuera de lista</div>
        <div class="section-summary" style="margin-top: 2px">
          Añade un ticket o pago sin pasarlo por Lista
        </div>
      </div>
      <button
        type="button"
        class="btn btn-primary btn-sm"
        @click="openExpenseModal"
      >
        + Gasto directo
      </button>
    </div>

    <!-- Personal summary when user selected "Soy..." -->
    <div v-if="myBalance" class="card my-balance-banner">
      <div>
        <div class="my-balance-title">Tu resumen · {{ myBalance.name }}</div>
        <div v-if="myBalance.net_cents < 0" class="my-balance-msg negative">
          Debes {{ formatCurrency(Math.abs(myBalance.net_cents), settlement.currency) }}
        </div>
        <div v-else-if="myBalance.net_cents > 0" class="my-balance-msg positive">
          Te deben +{{ formatCurrency(myBalance.net_cents, settlement.currency) }}
        </div>
        <div v-else class="my-balance-msg">Estás cuadrado</div>
      </div>
      <div v-if="myPendingTransfers.length > 0" class="my-balance-transfers">
        <span
          v-for="(t, i) in myPendingTransfers"
          :key="i"
          class="my-transfer-chip"
          :class="{ owe: t.from_id === myParticipantId }"
        >
          <template v-if="t.from_id === myParticipantId">
            {{ t.to_name }}: {{ formatCurrency(t.amount_cents, settlement.currency) }}
          </template>
          <template v-else>
            {{ t.from_name }}: {{ formatCurrency(t.amount_cents, settlement.currency) }}
          </template>
        </span>
      </div>
    </div>

    <div v-if="settlement.unassigned_expense_cents > 0" class="notice-box">
      Hay <strong>{{ formatCurrency(settlement.unassigned_expense_cents, settlement.currency) }}</strong> sin persona asignada en <strong>Lista</strong>.
    </div>

    <div v-if="settlement.participant_count === 0" class="card empty-state">
      <p>Añade participantes en <strong>Grupo</strong> para calcular el cuadre.</p>
    </div>

    <template v-else>
      <!-- Transfers with Slide-to-Settle bar -->
      <section class="card section-card" style="margin-bottom: 14px">
        <button
          type="button"
          class="section-toggle-btn"
          :aria-expanded="openSections.transfers"
          @click="toggleSection('transfers')"
        >
          <div class="section-toggle-meta">
            <h2 class="section-title">Quién paga a quién</h2>
            <span class="section-summary">
              <template v-if="settlement.transfers.length === 0">Todo cuadrado</template>
              <template v-else>
                {{ settlement.transfers.length }}
                {{ settlement.transfers.length === 1 ? 'pago pendiente' : 'pagos pendientes' }}
              </template>
            </span>
          </div>
          <div class="section-toggle-right">
            <span
              v-if="settlement.transfers.length > 0"
              role="button"
              tabindex="0"
              class="btn btn-secondary btn-sm"
              @click.stop="shareSummary"
              @keydown.enter.stop.prevent="shareSummary"
            >
              Compartir
            </span>
            <span class="chevron" :class="{ open: openSections.transfers }" aria-hidden="true">▾</span>
          </div>
        </button>

        <div class="accordion-body" :class="{ open: openSections.transfers }">
          <div class="accordion-inner">
            <div class="section-content-pad">
              <div v-if="settlement.transfers.length === 0" class="empty-state" style="padding: 12px">
                <p>Todo cuadrado. No hay pagos pendientes.</p>
              </div>

              <TransitionGroup
                v-else
                name="transfer-list"
                tag="div"
                class="transfer-list"
              >
                <div
                  v-for="t in settlement.transfers"
                  :key="`${t.from_id}-${t.to_id}-${t.amount_cents}`"
                  class="transfer-card"
                >
                  <div class="transfer-card-top">
                    <div class="transfer-people">
                      <span>{{ t.from_name }}</span>
                      <span class="transfer-arrow" aria-hidden="true">→</span>
                      <span>{{ t.to_name }}</span>
                    </div>
                    <div class="transfer-amount">
                      {{ formatCurrency(t.amount_cents, settlement.currency) }}
                    </div>
                  </div>
                  <SlideToSettle
                    :action-label="`Desliza para saldar ${t.from_name} a ${t.to_name}`"
                    @confirm="handleSettle(t)"
                  />
                </div>
              </TransitionGroup>
            </div>
          </div>
        </div>
      </section>

      <!-- Settled Payments History (with Undo) -->
      <section
        v-if="settlement.payments && settlement.payments.length > 0"
        class="card section-card"
        style="margin-bottom: 14px"
      >
        <button
          type="button"
          class="section-toggle-btn"
          :aria-expanded="openSections.settled"
          @click="toggleSection('settled')"
        >
          <div class="section-toggle-meta">
            <h2 class="section-title">Deudas saldadas</h2>
            <span class="section-summary">
              {{ settlement.payments.length }}
              {{ settlement.payments.length === 1 ? 'pago' : 'pagos' }} ·
              {{ formatCurrency(settledTotalCents, settlement.currency) }}
            </span>
          </div>
          <span class="chevron" :class="{ open: openSections.settled }" aria-hidden="true">▾</span>
        </button>

        <div class="accordion-body" :class="{ open: openSections.settled }">
          <div class="accordion-inner">
            <div class="section-content-pad">
              <TransitionGroup name="settled-list" tag="div" class="transfer-list">
                <div
                  v-for="p in settlement.payments"
                  :key="p.id"
                  class="settled-card"
                >
                  <div class="settled-card-top">
                    <div class="transfer-people">
                      <span>{{ p.from_name }}</span>
                      <span class="transfer-arrow" aria-hidden="true">→</span>
                      <span>{{ p.to_name }}</span>
                      <span class="pill pill-positive">Pagado</span>
                    </div>
                    <a
                      :href="settledWhatsAppUrl(p)"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="btn-whatsapp-icon"
                      title="Avisar por WhatsApp"
                      :aria-label="`Avisar por WhatsApp del pago de ${p.from_name} a ${p.to_name}`"
                    >
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                      </svg>
                    </a>
                  </div>
                  <div class="settled-card-bottom">
                    <span class="transfer-amount" style="color: var(--text-muted)">
                      {{ formatCurrency(p.amount_cents, settlement.currency) }}
                    </span>
                    <button
                      type="button"
                      class="btn btn-ghost btn-sm"
                      @click="pendingUndoPayment = p"
                    >
                      Deshacer
                    </button>
                  </div>
                </div>
              </TransitionGroup>
            </div>
          </div>
        </div>
      </section>

      <!-- Expandable Balance Breakdown -->
      <section class="card section-card" style="margin-bottom: 14px">
        <button
          type="button"
          class="section-toggle-btn"
          :aria-expanded="openSections.balance"
          @click="toggleSection('balance')"
        >
          <div class="section-toggle-meta">
            <h2 class="section-title">Balance</h2>
            <span class="section-summary">
              {{ settlement.balances.length }}
              {{ settlement.balances.length === 1 ? 'persona' : 'personas' }} · Pulsa para ver el desglose
            </span>
          </div>
          <span class="chevron" :class="{ open: openSections.balance }" aria-hidden="true">▾</span>
        </button>

        <div class="accordion-body" :class="{ open: openSections.balance }">
          <div class="accordion-inner">
            <div class="section-content-pad">
              <div class="balance-list">
                <div
                  v-for="b in settlement.balances"
                  :key="b.participant_id"
                  class="balance-block"
                >
                  <button
                    type="button"
                    class="balance-row-btn"
                    :aria-expanded="expandedParticipantId === b.participant_id"
                    @click="toggleExpand(b.participant_id)"
                  >
                    <div class="balance-person">
                      <span class="avatar avatar-sm" :style="{ background: b.color }">
                        {{ getInitials(b.name) }}
                      </span>
                      <div style="display: flex; flex-direction: column; line-height: 1.25; text-align: left">
                        <span>{{ b.name }}</span>
                        <small style="color: var(--text-soft); font-weight: 400; font-size: 0.78rem">
                          pagó {{ formatCurrency(b.paid_cents, settlement.currency) }} · parte {{ formatCurrency(b.share_cents, settlement.currency) }}
                        </small>
                      </div>
                    </div>
                    <div style="display: inline-flex; align-items: center; gap: 6px">
                      <span
                        class="pill"
                        :class="b.net_cents > 0 ? 'pill-positive' : b.net_cents < 0 ? 'pill-negative' : ''"
                      >
                        {{ b.net_cents > 0 ? '+' : '' }}{{ formatCurrency(b.net_cents, settlement.currency) }}
                      </span>
                      <span class="chevron" :class="{ open: expandedParticipantId === b.participant_id }" aria-hidden="true">▾</span>
                    </div>
                  </button>

                  <div
                    class="accordion-body"
                    :class="{ open: expandedParticipantId === b.participant_id }"
                  >
                    <div class="accordion-inner">
                      <div class="breakdown-panel">
                        <p v-if="!b.breakdown || b.breakdown.length === 0" class="breakdown-empty">
                          No participa en ningún gasto todavía.
                        </p>
                        <ul v-else class="breakdown-list">
                          <li
                            v-for="(entry, idx) in groupBreakdownEntries(b.breakdown)"
                            :key="`${entry.label}-${idx}`"
                          >
                            <span>{{ entry.label }}</span>
                            <strong>{{ formatCurrency(entry.amount_cents, settlement.currency) }}</strong>
                          </li>
                        </ul>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- Registered Expenses (Tickets & Direct) -->
      <section v-if="expenseList.length > 0" class="card section-card">
        <button
          type="button"
          class="section-toggle-btn"
          :aria-expanded="openSections.expenses"
          @click="toggleSection('expenses')"
        >
          <div class="section-toggle-meta">
            <h2 class="section-title">Gastos</h2>
            <span class="section-summary">
              {{ expenseList.length }}
              {{ expenseList.length === 1 ? 'gasto' : 'gastos' }} ·
              {{ formatCurrency(expensesTotalCents, settlement.currency) }}
            </span>
          </div>
          <span class="chevron" :class="{ open: openSections.expenses }" aria-hidden="true">▾</span>
        </button>

        <div class="accordion-body" :class="{ open: openSections.expenses }">
          <div class="accordion-inner">
            <div class="section-content-pad">
              <div class="expense-list">
                <div v-for="exp in expenseList" :key="exp.key" class="expense-card">
                  <button
                    type="button"
                    class="expense-row-btn"
                    :aria-expanded="exp.is_group ? expandedExpenseKey === exp.key : undefined"
                    @click="toggleExpenseExpand(exp)"
                  >
                    <div class="expense-info">
                      <span class="avatar avatar-sm" :style="{ background: exp.payer_color }">
                        {{ getInitials(exp.payer_name) }}
                      </span>
                      <div class="expense-meta">
                        <span class="expense-title">{{ exp.label }}</span>
                        <span class="expense-sub">
                          Pagó {{ exp.payer_name }}
                          <template v-if="exp.is_group"> · Ticket ({{ exp.item_count }} art.)</template>
                          <template v-else-if="exp.is_direct"> · Directo</template>
                        </span>
                      </div>
                    </div>
                    <div class="section-toggle-right">
                      <span class="expense-amount">
                        {{ formatCurrency(exp.amount_cents, settlement.currency) }}
                      </span>
                      <a
                        :href="expenseWhatsAppUrl(exp)"
                        target="_blank"
                        rel="noopener noreferrer"
                        class="btn-whatsapp-icon"
                        title="Avisar por WhatsApp"
                        :aria-label="`Avisar por WhatsApp del gasto ${exp.label}`"
                        @click.stop
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                          <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                        </svg>
                      </a>
                      <span
                        v-if="exp.is_group"
                        class="chevron expense-arrow"
                        :class="{ open: expandedExpenseKey === exp.key }"
                        aria-hidden="true"
                      >
                        ▾
                      </span>
                      <span v-else class="expense-edit-hint expense-arrow" aria-hidden="true">›</span>
                    </div>
                  </button>

                  <div
                    v-if="exp.is_group"
                    class="accordion-body"
                    :class="{ open: expandedExpenseKey === exp.key }"
                  >
                    <div class="accordion-inner">
                      <div class="ticket-detail">
                        <ul class="breakdown-list">
                          <li v-for="it in exp.items" :key="it.id">
                            <span>{{ it.title }}</span>
                          </li>
                        </ul>
                        <div class="ticket-actions">
                          <button
                            type="button"
                            class="btn btn-secondary btn-sm"
                            @click="openEditExpenseModal(exp)"
                          >
                            Editar ticket
                          </button>
                          <button
                            type="button"
                            class="btn btn-danger-ghost btn-sm"
                            @click="pendingDeleteExpense = exp"
                          >
                            Eliminar
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </template>

    <!-- Unified Add / Edit Expense & Ticket Modal -->
    <div v-if="showExpenseModal" class="modal-backdrop" @click.self="showExpenseModal = false" @touchmove.self.prevent>
      <form
        class="modal-panel"
        role="dialog"
        aria-modal="true"
        :aria-label="editingExpense ? (editingExpense.is_group ? 'Editar ticket' : 'Editar gasto') : 'Añadir gasto directo'"
        @submit.prevent="submitDirectExpense"
      >
        <h3>
          {{
            editingExpense
              ? editingExpense.is_group
                ? 'Editar ticket'
                : 'Editar gasto'
              : 'Añadir gasto directo'
          }}
        </h3>

        <div class="field">
          <label for="exp-title">
            {{ editingExpense?.is_group ? 'Título del ticket' : 'Concepto' }}
          </label>
          <input
            id="exp-title"
            v-model="expTitle"
            class="input"
            type="text"
            :placeholder="editingExpense?.is_group ? 'Ej. Mercadona, carnicería...' : 'Ej. Hielo, aparcamiento, gasolina...'"
            required
          />
        </div>

        <div class="form-grid-2">
          <div v-if="!isEditingPartialTicket" class="field">
            <label for="exp-amount">
              {{ editingExpense?.is_group ? 'Total del ticket (€)' : 'Importe (€)' }}
            </label>
            <input
              id="exp-amount"
              v-model="expAmount"
              class="input"
              type="text"
              inputmode="decimal"
              placeholder="Ej. 12,50"
              required
            />
          </div>
          <div class="field" :style="isEditingPartialTicket ? 'grid-column: 1 / -1' : ''">
            <label for="exp-paid-by">Pagado por *</label>
            <select
              id="exp-paid-by"
              v-model="expPaidById"
              class="select"
              :class="{ 'select-error': expError }"
              @change="expError = ''"
            >
              <option value="">Sin asignar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
            <p v-if="expError" class="field-error" role="alert">{{ expError }}</p>
          </div>
        </div>

        <div class="field">
          <label>Quién participa en este gasto</label>
          <div class="split-toggle">
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: expSplitMode === 'all' }"
              @click="expSplitMode = 'all'; expItemError = ''"
            >
              Todos
            </button>
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: expSplitMode === 'custom' }"
              @click="expSplitMode = 'custom'"
            >
              Solo algunos
            </button>
          </div>
          <div v-if="expSplitMode === 'custom' && !isEditingPartialTicket" class="split-chips">
            <button
              v-for="p in event.participants"
              :key="p.id"
              type="button"
              class="split-chip"
              :class="{ active: expSplitIds.includes(p.id) }"
              @click="toggleSplitParticipant(p.id)"
            >
              {{ p.name }}
            </button>
          </div>
        </div>

        <!-- Per-item price & participant selector when editing a ticket split among only some participants -->
        <div v-if="isEditingPartialTicket && editingExpense" class="field">
          <label>Precio y participantes por artículo *</label>
          <p class="per-item-note">
            Indica el precio y quién participa en cada artículo por separado.
          </p>
          <div class="per-item-list">
            <div v-for="it in editingExpense.items" :key="it.id" class="per-item-card">
              <div class="per-item-head">
                <span class="per-item-title">{{ it.title }}</span>
                <input
                  v-model="expItemAmounts[it.id]"
                  class="input per-item-input"
                  type="text"
                  inputmode="decimal"
                  placeholder="0,00 €"
                  @input="expItemError = ''"
                />
              </div>

              <div class="split-toggle split-toggle-sm">
                <button
                  type="button"
                  class="split-toggle-btn"
                  :class="{ active: (expItemSplitModes[it.id] ?? 'all') === 'all' }"
                  @click="switchExpItemSplitMode(it.id, 'all')"
                >
                  Todos ({{ event.participants.length }})
                </button>
                <button
                  type="button"
                  class="split-toggle-btn"
                  :class="{ active: expItemSplitModes[it.id] === 'custom' }"
                  @click="switchExpItemSplitMode(it.id, 'custom')"
                >
                  Solo algunos
                  <template v-if="expItemSplitModes[it.id] === 'custom' && (expItemSplitIds[it.id]?.length ?? 0) > 0">
                    ({{ expItemSplitIds[it.id]?.length }})
                  </template>
                </button>
              </div>

              <div v-if="expItemSplitModes[it.id] === 'custom'" class="split-chips">
                <button
                  v-for="p in event.participants"
                  :key="p.id"
                  type="button"
                  class="split-chip"
                  :class="{ active: (expItemSplitIds[it.id] ?? []).includes(p.id) }"
                  @click="toggleExpItemSplitId(it.id, p.id)"
                >
                  {{ p.name }}
                </button>
              </div>
            </div>
          </div>
          <p v-if="expItemError" class="field-error" role="alert">{{ expItemError }}</p>
        </div>

        <div v-if="isEditingPartialTicket && expCustomTotalCents > 0" class="bulk-preview">
          Total del ticket: <strong>{{ formatCurrency(expCustomTotalCents, settlement.currency) }}</strong>.
        </div>

        <div class="modal-actions modal-actions-spread">
          <button
            v-if="editingExpense"
            type="button"
            class="btn btn-danger-ghost modal-delete-btn"
            @click="pendingDeleteExpense = editingExpense"
          >
            {{ editingExpense.is_group ? 'Eliminar ticket' : 'Eliminar gasto' }}
          </button>
          <div class="modal-actions-main">
            <button type="button" class="btn btn-secondary" @click="showExpenseModal = false">
              Cancelar
            </button>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!isEditingPartialTicket && expSplitMode === 'custom' && expSplitIds.length === 0"
            >
              {{ editingExpense ? 'Guardar cambios' : 'Guardar gasto' }}
            </button>
          </div>
        </div>
      </form>
    </div>

    <ConfirmModal
      :open="pendingUndoPayment !== null"
      title="Deshacer pago"
      :message="`¿Deshacer el pago de ${pendingUndoPayment?.from_name ?? ''} a ${pendingUndoPayment?.to_name ?? ''} (${formatCurrency(pendingUndoPayment?.amount_cents ?? 0, settlement.currency)})? Volverá a aparecer como deuda pendiente.`"
      confirm-label="Deshacer"
      :danger="true"
      @cancel="pendingUndoPayment = null"
      @confirm="confirmUndoPayment"
    />

    <ConfirmModal
      :open="pendingDeleteExpense !== null"
      :title="pendingDeleteExpense?.is_group ? 'Eliminar ticket' : 'Eliminar gasto'"
      :message="
        pendingDeleteExpense?.is_group
          ? `¿Eliminar el ticket «${pendingDeleteExpense.label}» y sus ${pendingDeleteExpense.item_count} artículos?`
          : `¿Eliminar «${pendingDeleteExpense?.label ?? ''}» (${formatCurrency(pendingDeleteExpense?.amount_cents ?? 0, settlement.currency)})?`
      "
      confirm-label="Eliminar"
      :danger="true"
      @cancel="pendingDeleteExpense = null"
      @confirm="confirmDeleteExpense"
    />
  </div>
</template>
