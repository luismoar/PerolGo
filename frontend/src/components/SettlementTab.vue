<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EventDetail, SettlementPayment, SettlementResponse, TransferInstruction } from '../types'
import {
  buildExpenseList,
  buildShareSummary,
  formatCurrency,
  getInitials,
  groupBreakdownEntries,
  parseEuroToCents,
} from '../utils/format'
import ConfirmModal from './ConfirmModal.vue'

const props = defineProps<{
  event: EventDetail
  settlement: SettlementResponse | null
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
}>()

const expandedParticipantId = ref<number | null>(null)
const pendingUndoPayment = ref<SettlementPayment | null>(null)

function confirmUndoPayment() {
  if (!pendingUndoPayment.value) return
  const id = pendingUndoPayment.value.id
  pendingUndoPayment.value = null
  emit('undoPayment', id)
}

// Direct expense modal (without adding to shopping list first)
const showExpenseModal = ref(false)
const expTitle = ref('')
const expAmount = ref('')
const expPaidById = ref('')
const expError = ref('')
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

function shareSummary() {
  if (!props.settlement) return
  emit('shareText', {
    title: `Cuadre — ${props.event.name}`,
    text: buildShareSummary(props.event.name, props.settlement),
  })
}

function handleSettle(t: TransferInstruction) {
  emit('settle', {
    from_id: t.from_id,
    to_id: t.to_id,
    amount_cents: t.amount_cents,
  })
}

function openExpenseModal() {
  expTitle.value = ''
  expAmount.value = ''
  expPaidById.value = ''
  expError.value = ''
  expSplitMode.value = 'all'
  expSplitIds.value = []
  showExpenseModal.value = true
}

function toggleSplitParticipant(id: number) {
  expSplitIds.value = expSplitIds.value.includes(id)
    ? expSplitIds.value.filter((x) => x !== id)
    : [...expSplitIds.value, id]
}

function submitDirectExpense() {
  const title = expTitle.value.trim()
  const amount = parseEuroToCents(expAmount.value)
  if (!title || amount <= 0) return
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

  emit('addDirectExpense', {
    title,
    category: 'Varios',
    purchased: true,
    paid_by_id: Number(expPaidById.value),
    amount_cents: amount,
    split_between_ids: splitPayload,
  })
  showExpenseModal.value = false
}
</script>

<template>
  <div v-if="!settlement" class="card empty-state">
    <p>Calculando...</p>
  </div>

  <div v-else>
    <!-- Single clean Total card + quick direct expense button -->
    <div class="card kpi-card total-banner">
      <div>
        <div class="kpi-label" style="font-size: 0.78rem">Total gastado</div>
        <div class="kpi-value" style="color: var(--primary); margin-top: 2px">
          {{ formatCurrency(settlement.total_cents, settlement.currency) }}
        </div>
      </div>
      <button
        v-if="event.participants.length > 0"
        type="button"
        class="btn btn-primary btn-sm"
        @click="openExpenseModal"
      >
        + Gasto directo
      </button>
    </div>

    <div v-if="settlement.unassigned_expense_cents > 0" class="notice-box">
      Hay <strong>{{ formatCurrency(settlement.unassigned_expense_cents, settlement.currency) }}</strong> sin persona asignada en <strong>Lista</strong>.
    </div>

    <div v-if="settlement.participant_count === 0" class="card empty-state">
      <p>Añade participantes en <strong>Grupo</strong> para calcular el cuadre.</p>
    </div>

    <template v-else>
      <!-- Transfers with Saldar button -->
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

              <div v-else class="transfer-list">
                <div
                  v-for="(t, idx) in settlement.transfers"
                  :key="`${t.from_id}-${t.to_id}-${idx}`"
                  class="transfer-row"
                >
                  <div class="transfer-people">
                    <span>{{ t.from_name }}</span>
                    <span class="transfer-arrow" aria-hidden="true">→</span>
                    <span>{{ t.to_name }}</span>
                  </div>
                  <div class="transfer-right">
                    <div class="transfer-amount">
                      {{ formatCurrency(t.amount_cents, settlement.currency) }}
                    </div>
                    <button
                      type="button"
                      class="btn btn-primary btn-sm"
                      :aria-label="`Saldar ${t.from_name} a ${t.to_name}`"
                      @click="handleSettle(t)"
                    >
                      Saldar
                    </button>
                  </div>
                </div>
              </div>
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
              <div class="transfer-list">
                <div
                  v-for="p in settlement.payments"
                  :key="p.id"
                  class="transfer-row settled-row"
                >
                  <div class="transfer-people">
                    <span>{{ p.from_name }}</span>
                    <span class="transfer-arrow" aria-hidden="true">→</span>
                    <span>{{ p.to_name }}</span>
                    <span class="pill pill-positive">Pagado</span>
                  </div>
                  <div class="transfer-right">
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
              </div>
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
                <div v-for="exp in expenseList" :key="exp.key" class="expense-row">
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
                  <span class="expense-amount">
                    {{ formatCurrency(exp.amount_cents, settlement.currency) }}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </template>

    <!-- Direct Expense Modal -->
    <div v-if="showExpenseModal" class="modal-backdrop" @click.self="showExpenseModal = false">
      <form class="modal-panel" @submit.prevent="submitDirectExpense">
        <h3>Añadir gasto directo</h3>

        <div class="field">
          <label for="exp-title">Concepto</label>
          <input
            id="exp-title"
            v-model="expTitle"
            class="input"
            type="text"
            placeholder="Ej. Hielo, aparcamiento, gasolina..."
            required
          />
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label for="exp-amount">Importe (€)</label>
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
          <div class="field">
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
              @click="expSplitMode = 'all'"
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
          <div v-if="expSplitMode === 'custom'" class="split-chips">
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

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showExpenseModal = false">
            Cancelar
          </button>
          <button
            type="submit"
            class="btn btn-primary"
            :disabled="expSplitMode === 'custom' && expSplitIds.length === 0"
          >
            Guardar gasto
          </button>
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
  </div>
</template>
