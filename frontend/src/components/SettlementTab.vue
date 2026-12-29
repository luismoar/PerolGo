<script setup lang="ts">
import { computed } from 'vue'
import type { EventDetail, SettlementResponse } from '../types'
import { buildShareSummary, formatCurrency, getInitials } from '../utils/format'

const props = defineProps<{
  event: EventDetail
  settlement: SettlementResponse | null
}>()

const emit = defineEmits<{
  copyText: [text: string, label: string]
}>()

const maxAbsNet = computed(() => {
  if (!props.settlement || props.settlement.balances.length === 0) return 1
  return Math.max(1, ...props.settlement.balances.map((b) => Math.abs(b.net_cents)))
})

function copySummary() {
  if (!props.settlement) return
  const text = buildShareSummary(props.event.name, props.settlement)
  emit('copyText', text, 'Resumen copiado para compartir')
}
</script>

<template>
  <div v-if="!settlement" class="card empty-state">
    <p>Calculando cuadre...</p>
  </div>

  <div v-else>
    <!-- KPIs -->
    <div class="kpi-grid">
      <div class="card kpi-card">
        <div class="kpi-label">Total gastado</div>
        <div class="kpi-value" style="color: var(--primary)">
          {{ formatCurrency(settlement.total_cents, settlement.currency) }}
        </div>
        <div class="kpi-sub">En artículos comprados</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Por persona</div>
        <div class="kpi-value">
          {{ formatCurrency(settlement.average_share_cents, settlement.currency) }}
        </div>
        <div class="kpi-sub">Entre {{ settlement.participant_count }} participantes</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Movimientos mínimos</div>
        <div class="kpi-value" style="color: var(--accent)">
          {{ settlement.transfers.length }}
        </div>
        <div class="kpi-sub">
          Optimización {{ settlement.algorithm === 'exact' ? 'exacta' : 'greedy' }}
        </div>
      </div>
    </div>

    <div v-if="settlement.unassigned_expense_cents > 0" class="notice-box">
      Hay <strong>{{ formatCurrency(settlement.unassigned_expense_cents, settlement.currency) }}</strong> en artículos comprados sin persona que los haya pagado. Edítalos en la pestaña <strong>Lista</strong> para incluirlos en el cuadre.
    </div>

    <div v-if="settlement.participant_count === 0" class="card empty-state">
      <h3>Añade participantes primero</h3>
      <p>Ve a la pestaña <strong>Grupo</strong> para indicar quién participa en el reparto.</p>
    </div>

    <div v-else class="settlement-grid">
      <!-- Transfers -->
      <section class="card section-card">
        <div class="section-header">
          <div>
            <h2 class="section-title">Quién paga a quién</h2>
            <p style="margin: 2px 0 0; font-size: 0.84rem; color: var(--text-muted)">
              Menor número posible de transferencias.
            </p>
          </div>
          <button
            v-if="settlement.transfers.length > 0"
            type="button"
            class="btn btn-secondary btn-sm"
            @click="copySummary"
          >
            Copiar resumen
          </button>
        </div>

        <div v-if="settlement.transfers.length === 0" class="empty-state" style="padding: 28px 16px">
          <h3>¡Todo cuadrado!</h3>
          <p>No hace falta realizar ningún pago por ahora.</p>
        </div>

        <div v-else class="transfer-list">
          <div
            v-for="(t, idx) in settlement.transfers"
            :key="`${t.from_id}-${t.to_id}-${idx}`"
            class="transfer-row"
          >
            <div class="transfer-people">
              <span class="avatar avatar-sm" :style="{ background: t.from_color }">
                {{ getInitials(t.from_name) }}
              </span>
              <span>{{ t.from_name }}</span>
              <span class="transfer-arrow" aria-hidden="true">→</span>
              <span class="avatar avatar-sm" :style="{ background: t.to_color }">
                {{ getInitials(t.to_name) }}
              </span>
              <span>{{ t.to_name }}</span>
            </div>
            <div class="transfer-amount">
              {{ formatCurrency(t.amount_cents, settlement.currency) }}
            </div>
          </div>
        </div>
      </section>

      <!-- Balances -->
      <section class="card section-card">
        <div class="section-header">
          <div>
            <h2 class="section-title">Balance por persona</h2>
            <p style="margin: 2px 0 0; font-size: 0.84rem; color: var(--text-muted)">
              Verde: le deben dinero · Terracota: debe dinero
            </p>
          </div>
          <span class="pill pill-primary">Cuadre exacto</span>
        </div>

        <div class="balance-list">
          <div v-for="b in settlement.balances" :key="b.participant_id" class="balance-row">
            <div class="balance-top">
              <div class="balance-person">
                <span class="avatar" :style="{ background: b.color }">
                  {{ getInitials(b.name) }}
                </span>
                <span>{{ b.name }}</span>
              </div>
              <span
                class="pill"
                :class="b.net_cents > 0 ? 'pill-positive' : b.net_cents < 0 ? 'pill-negative' : ''"
              >
                {{ b.net_cents > 0 ? '+' : '' }}{{ formatCurrency(b.net_cents, settlement.currency) }}
              </span>
            </div>
            <div class="balance-details">
              <span>Pagado: {{ formatCurrency(b.paid_cents, settlement.currency) }}</span>
              <span>Parte: {{ formatCurrency(b.share_cents, settlement.currency) }}</span>
            </div>
            <div class="balance-bar-track">
              <div
                class="balance-bar-fill"
                :style="{
                  width: `${Math.max(4, Math.round((Math.abs(b.net_cents) / maxAbsNet) * 100))}%`,
                  background: b.net_cents > 0 ? 'var(--positive)' : b.net_cents < 0 ? 'var(--accent)' : 'var(--border-strong)',
                }"
              />
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
