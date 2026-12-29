<script setup lang="ts">
import type { EventDetail, SettlementResponse } from '../types'
import { buildShareSummary, formatCurrency, getInitials } from '../utils/format'

const props = defineProps<{
  event: EventDetail
  settlement: SettlementResponse | null
}>()

const emit = defineEmits<{
  copyText: [text: string, label: string]
}>()

function copySummary() {
  if (!props.settlement) return
  const text = buildShareSummary(props.event.name, props.settlement)
  emit('copyText', text, 'Resumen copiado')
}
</script>

<template>
  <div v-if="!settlement" class="card empty-state">
    <p>Calculando...</p>
  </div>

  <div v-else>
    <!-- 3 crisp KPIs -->
    <div class="kpi-grid">
      <div class="card kpi-card">
        <div class="kpi-label">Total</div>
        <div class="kpi-value" style="color: var(--primary)">
          {{ formatCurrency(settlement.total_cents, settlement.currency) }}
        </div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Por persona</div>
        <div class="kpi-value">
          {{ formatCurrency(settlement.average_share_cents, settlement.currency) }}
        </div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Pagos</div>
        <div class="kpi-value" style="color: var(--accent)">
          {{ settlement.transfers.length }}
        </div>
      </div>
    </div>

    <div v-if="settlement.unassigned_expense_cents > 0" class="notice-box">
      Hay <strong>{{ formatCurrency(settlement.unassigned_expense_cents, settlement.currency) }}</strong> sin persona asignada en <strong>Lista</strong>.
    </div>

    <div v-if="settlement.participant_count === 0" class="card empty-state">
      <p>Añade participantes en <strong>Grupo</strong> para calcular el cuadre.</p>
    </div>

    <template v-else>
      <!-- Transfers first -->
      <section class="card section-card" style="margin-bottom: 14px">
        <div class="section-header">
          <h2 class="section-title">Quién paga a quién</h2>
          <button
            v-if="settlement.transfers.length > 0"
            type="button"
            class="btn btn-secondary btn-sm"
            @click="copySummary"
          >
            Copiar
          </button>
        </div>

        <div v-if="settlement.transfers.length === 0" class="empty-state" style="padding: 20px 12px">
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
            <div class="transfer-amount">
              {{ formatCurrency(t.amount_cents, settlement.currency) }}
            </div>
          </div>
        </div>
      </section>

      <!-- Compact balances -->
      <section class="card section-card">
        <div class="section-header">
          <h2 class="section-title">Balance</h2>
        </div>

        <div class="balance-list">
          <div v-for="b in settlement.balances" :key="b.participant_id" class="balance-row-compact">
            <div class="balance-person">
              <span class="avatar avatar-sm" :style="{ background: b.color }">
                {{ getInitials(b.name) }}
              </span>
              <div style="display: flex; flex-direction: column; line-height: 1.25">
                <span>{{ b.name }}</span>
                <small style="color: var(--text-soft); font-weight: 400; font-size: 0.78rem">
                  pagó {{ formatCurrency(b.paid_cents, settlement.currency) }} · parte {{ formatCurrency(b.share_cents, settlement.currency) }}
                </small>
              </div>
            </div>
            <span
              class="pill"
              :class="b.net_cents > 0 ? 'pill-positive' : b.net_cents < 0 ? 'pill-negative' : ''"
            >
              {{ b.net_cents > 0 ? '+' : '' }}{{ formatCurrency(b.net_cents, settlement.currency) }}
            </span>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>
