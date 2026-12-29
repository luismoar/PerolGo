<script setup lang="ts">
import { computed, ref } from 'vue'
import { ITEM_CATEGORIES, type EventDetail, type ListItem } from '../types'
import { centsToInputValue, formatCurrency, parseEuroToCents } from '../utils/format'

const props = defineProps<{
  event: EventDetail
}>()

const emit = defineEmits<{
  addItem: [
    payload: {
      title: string
      category: string
      quantity?: string
      assigned_to_id?: number | null
    },
  ]
  updateItem: [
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
      split_between_ids?: number[] | null
    },
  ]
  deleteItem: [itemId: number]
  bulkPurchase: [
    payload: {
      item_ids: number[]
      paid_by_id: number | null
      amount_cents: number
      group_label?: string
      split_between_ids?: number[] | null
    },
  ]
}>()

const newTitle = ref('')
const newQuantity = ref('')
const newAssignedId = ref<string>('')

const statusFilter = ref<'all' | 'pending' | 'purchased'>('all')

// Single purchase / edit modal
const modalItem = ref<ListItem | null>(null)
const modalMode = ref<'purchase' | 'edit'>('purchase')
const formTitle = ref('')
const formCategory = ref('Comida')
const formQuantity = ref('')
const formNotes = ref('')
const formAssignedId = ref('')
const formPaidById = ref('')
const formAmount = ref('')
const formPurchased = ref(false)
const formSplitMode = ref<'all' | 'custom'>('all')
const formSplitIds = ref<number[]>([])

// Multi-select / collective purchase mode
const selectMode = ref(false)
const selectedIds = ref<number[]>([])
const showBulkModal = ref(false)
const bulkAmount = ref('')
const bulkPaidById = ref('')
const bulkLabel = ref('')
const bulkSplitMode = ref<'all' | 'custom'>('all')
const bulkSplitIds = ref<number[]>([])

const participantMap = computed(() => {
  const map = new Map<number, { name: string; color: string }>()
  for (const p of props.event.participants) {
    map.set(p.id, { name: p.name, color: p.color })
  }
  return map
})

const groupTotals = computed(() => {
  const totals = new Map<string, { total: number; count: number; label: string }>()
  for (const item of props.event.items) {
    if (item.purchased && item.purchase_group_id) {
      const existing = totals.get(item.purchase_group_id) ?? {
        total: 0,
        count: 0,
        label: item.purchase_group_label || 'Ticket',
      }
      existing.total += item.amount_cents
      existing.count += 1
      totals.set(item.purchase_group_id, existing)
    }
  }
  return totals
})

const pendingCount = computed(() => props.event.items.filter((i) => !i.purchased).length)
const purchasedCount = computed(() => props.event.items.filter((i) => i.purchased).length)

const filteredItems = computed(() =>
  props.event.items.filter((item) => {
    if (statusFilter.value === 'pending' && item.purchased) return false
    if (statusFilter.value === 'purchased' && !item.purchased) return false
    return true
  }),
)

const selectedItems = computed(() =>
  props.event.items.filter((item) => selectedIds.value.includes(item.id)),
)

const bulkPreviewPerItem = computed(() => {
  const count = selectedItems.value.length
  const total = parseEuroToCents(bulkAmount.value)
  if (count === 0 || total <= 0) return 0
  return Math.round(total / count)
})

const bulkPayerName = computed(() => {
  if (!bulkPaidById.value) return ''
  return participantMap.value.get(Number(bulkPaidById.value))?.name ?? ''
})

function splitBadgeLabel(item: ListItem): string | null {
  const ids = item.split_between_ids
  if (!ids || ids.length === 0) return null
  if (ids.length >= props.event.participants.length) return null
  if (ids.length <= 3) {
    const names = ids
      .map((id) => participantMap.value.get(id)?.name)
      .filter((n): n is string => Boolean(n))
    if (names.length > 0) return `Entre ${names.join(', ')}`
  }
  return `Entre ${ids.length}`
}

function toggleId(target: number[], id: number): number[] {
  return target.includes(id) ? target.filter((x) => x !== id) : [...target, id]
}

function switchFormSplitMode(mode: 'all' | 'custom') {
  formSplitMode.value = mode
  if (mode === 'custom' && formSplitIds.value.length === 0) {
    formSplitIds.value = props.event.participants.map((p) => p.id)
  }
}

function switchBulkSplitMode(mode: 'all' | 'custom') {
  bulkSplitMode.value = mode
  if (mode === 'custom' && bulkSplitIds.value.length === 0) {
    bulkSplitIds.value = props.event.participants.map((p) => p.id)
  }
}

function resolveSplitPayload(mode: 'all' | 'custom', ids: number[]): number[] | null {
  if (mode === 'all') return null
  if (ids.length === 0 || ids.length >= props.event.participants.length) return null
  return [...ids]
}

function isSelected(id: number): boolean {
  return selectedIds.value.includes(id)
}

function toggleSelectMode() {
  selectMode.value = !selectMode.value
  selectedIds.value = []
}

function toggleSelectItem(id: number) {
  selectedIds.value = toggleId(selectedIds.value, id)
}

function openBulkModal() {
  if (selectedIds.value.length === 0) return
  if (selectedIds.value.length === 1) {
    const single = props.event.items.find((i) => i.id === selectedIds.value[0])
    if (single) {
      selectMode.value = false
      selectedIds.value = []
      openModal(single, 'purchase')
    }
    return
  }
  const firstWithOwner = selectedItems.value.find((i) => i.paid_by_id || i.assigned_to_id)
  const defaultPayer =
    firstWithOwner?.paid_by_id ??
    firstWithOwner?.assigned_to_id ??
    props.event.participants[0]?.id ??
    null
  bulkPaidById.value = defaultPayer ? String(defaultPayer) : ''
  bulkAmount.value = ''
  bulkLabel.value = ''
  bulkSplitMode.value = 'all'
  bulkSplitIds.value = props.event.participants.map((p) => p.id)
  showBulkModal.value = true
}

function submitBulkPurchase() {
  if (selectedIds.value.length === 0) return
  emit('bulkPurchase', {
    item_ids: [...selectedIds.value],
    paid_by_id: bulkPaidById.value ? Number(bulkPaidById.value) : null,
    amount_cents: parseEuroToCents(bulkAmount.value),
    group_label: bulkLabel.value.trim(),
    split_between_ids: resolveSplitPayload(bulkSplitMode.value, bulkSplitIds.value),
  })
  showBulkModal.value = false
  selectMode.value = false
  selectedIds.value = []
}

function handleQuickAdd() {
  const title = newTitle.value.trim()
  if (!title) return
  emit('addItem', {
    title,
    category: 'Comida',
    quantity: newQuantity.value.trim(),
    assigned_to_id: newAssignedId.value ? Number(newAssignedId.value) : null,
  })
  newTitle.value = ''
  newQuantity.value = ''
  newAssignedId.value = ''
}

function handleTogglePurchased(item: ListItem) {
  if (selectMode.value) {
    if (!item.purchased) {
      toggleSelectItem(item.id)
    }
    return
  }
  if (item.purchased) {
    emit('updateItem', item.id, { purchased: false })
  } else {
    openModal(item, 'purchase')
  }
}

function handleRowClick(item: ListItem) {
  if (selectMode.value) {
    if (!item.purchased) {
      toggleSelectItem(item.id)
    }
  } else {
    openModal(item, 'edit')
  }
}

function openModal(item: ListItem, mode: 'purchase' | 'edit') {
  modalItem.value = item
  modalMode.value = mode
  formTitle.value = item.title
  formCategory.value = item.category
  formQuantity.value = item.quantity
  formNotes.value = item.notes
  formAssignedId.value = item.assigned_to_id ? String(item.assigned_to_id) : ''
  const defaultPayer = item.paid_by_id ?? item.assigned_to_id ?? props.event.participants[0]?.id ?? null
  formPaidById.value = defaultPayer ? String(defaultPayer) : ''
  formAmount.value = centsToInputValue(item.amount_cents)
  formPurchased.value = mode === 'purchase' ? true : item.purchased

  const existingSplit = item.split_between_ids
  if (existingSplit && existingSplit.length > 0 && existingSplit.length < props.event.participants.length) {
    formSplitMode.value = 'custom'
    formSplitIds.value = [...existingSplit]
  } else {
    formSplitMode.value = 'all'
    formSplitIds.value = props.event.participants.map((p) => p.id)
  }
}

function closeModal() {
  modalItem.value = null
}

function submitModal() {
  if (!modalItem.value) return
  emit('updateItem', modalItem.value.id, {
    title: formTitle.value.trim() || modalItem.value.title,
    category: formCategory.value,
    quantity: formQuantity.value.trim(),
    notes: formNotes.value.trim(),
    assigned_to_id: formAssignedId.value ? Number(formAssignedId.value) : null,
    purchased: modalMode.value === 'purchase' ? true : formPurchased.value,
    paid_by_id: formPaidById.value ? Number(formPaidById.value) : null,
    amount_cents: parseEuroToCents(formAmount.value),
    split_between_ids: resolveSplitPayload(formSplitMode.value, formSplitIds.value),
  })
  closeModal()
}

function deleteFromModal() {
  if (!modalItem.value) return
  const id = modalItem.value.id
  closeModal()
  emit('deleteItem', id)
}
</script>

<template>
  <div :class="{ 'has-bulk-bar': selectMode }">
    <!-- Add New Item Card -->
    <form class="card quick-add" @submit.prevent="handleQuickAdd">
      <div class="quick-add-grid">
        <div class="field quick-add-title">
          <label for="item-title">Descripción</label>
          <input
            id="item-title"
            v-model="newTitle"
            class="input"
            type="text"
            placeholder="Ej. Carbón, ensalada, bolsas de hielo..."
            required
          />
        </div>
        <div class="field">
          <label for="item-qty">Cantidad</label>
          <input
            id="item-qty"
            v-model="newQuantity"
            class="input"
            type="text"
            placeholder="Ej. 2 packs"
          />
        </div>
        <div class="field">
          <label for="item-assigned">Quién se encarga</label>
          <select id="item-assigned" v-model="newAssignedId" class="select">
            <option value="">Sin asignar</option>
            <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
              {{ p.name }}
            </option>
          </select>
        </div>
        <button type="submit" class="btn btn-primary quick-add-submit">Añadir</button>
      </div>
    </form>

    <!-- Compact Filters + Multi-select toggle -->
    <div class="list-tools">
      <div class="filter-pills">
        <button
          type="button"
          class="filter-pill"
          :class="{ active: statusFilter === 'all' }"
          @click="statusFilter = 'all'"
        >
          Todos ({{ event.items.length }})
        </button>
        <button
          type="button"
          class="filter-pill"
          :class="{ active: statusFilter === 'pending' }"
          @click="statusFilter = 'pending'"
        >
          Pendientes ({{ pendingCount }})
        </button>
        <button
          type="button"
          class="filter-pill"
          :class="{ active: statusFilter === 'purchased' }"
          @click="statusFilter = 'purchased'"
        >
          Comprados ({{ purchasedCount }})
        </button>
      </div>

      <button
        v-if="pendingCount > 0 || selectMode"
        type="button"
        class="btn btn-sm"
        :class="selectMode ? 'btn-accent' : 'btn-secondary'"
        :aria-pressed="selectMode"
        @click="toggleSelectMode"
      >
        Seleccionar varios
      </button>
    </div>

    <!-- Items -->
    <div v-if="filteredItems.length === 0" class="card empty-state" style="padding: 32px 18px">
      <p>No hay artículos aquí.</p>
    </div>

    <div v-else class="item-list">
      <div
        v-for="item in filteredItems"
        :key="item.id"
        class="card item-row"
        :class="{
          purchased: item.purchased,
          'selectable-row': !selectMode || !item.purchased,
          'select-disabled': selectMode && item.purchased,
          selected: selectMode && !item.purchased && isSelected(item.id),
        }"
        @click="handleRowClick(item)"
      >
        <button
          type="button"
          class="check-btn"
          :class="{
            checked: selectMode && !item.purchased ? isSelected(item.id) : item.purchased,
            'select-check': selectMode && !item.purchased,
          }"
          :disabled="selectMode && item.purchased"
          :aria-label="
            selectMode
              ? item.purchased
                ? `${item.title} ya está comprado`
                : `Seleccionar ${item.title}`
              : item.purchased
                ? `Marcar ${item.title} como pendiente`
                : `Marcar ${item.title} como comprado`
          "
          @click.stop="handleTogglePurchased(item)"
        >
          <svg
            v-if="selectMode && !item.purchased ? isSelected(item.id) : item.purchased"
            width="14"
            height="14"
            viewBox="0 0 20 20"
            fill="none"
          >
            <path
              d="M4 10.5L8 14.5L16 6"
              stroke="currentColor"
              stroke-width="2.6"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>

        <div class="item-main">
          <div class="item-title">{{ item.title }}</div>
          <div class="item-meta">
            <span v-if="item.quantity">{{ item.quantity }}</span>
            <span v-if="item.purchased && item.paid_by_id && participantMap.get(item.paid_by_id)">
              Pagó {{ participantMap.get(item.paid_by_id)?.name }}
            </span>
            <span v-else-if="item.assigned_to_id && participantMap.get(item.assigned_to_id)">
              {{ participantMap.get(item.assigned_to_id)?.name }}
            </span>
            <span v-if="splitBadgeLabel(item)" class="pill pill-accent">
              {{ splitBadgeLabel(item) }}
            </span>
            <span
              v-if="item.purchase_group_id && groupTotals.get(item.purchase_group_id)"
              class="pill pill-primary"
            >
              {{ groupTotals.get(item.purchase_group_id)?.label }} ·
              {{ formatCurrency(groupTotals.get(item.purchase_group_id)?.total ?? 0, event.currency) }}
            </span>
          </div>
        </div>

        <span v-if="item.purchased" class="item-amount">
          {{ formatCurrency(item.amount_cents, event.currency) }}
        </span>
        <button
          v-else-if="!selectMode"
          type="button"
          class="btn btn-secondary btn-sm"
          @click.stop="openModal(item, 'purchase')"
        >
          Comprar
        </button>
      </div>
    </div>

    <!-- Floating Bulk Action Bar -->
    <div v-if="selectMode" class="bulk-bar" role="region" aria-label="Compra conjunta">
      <div class="bulk-bar-info">
        <strong>{{ selectedIds.length }}</strong>
        {{ selectedIds.length === 1 ? 'seleccionado' : 'seleccionados' }}
      </div>
      <div class="bulk-bar-actions">
        <button type="button" class="btn btn-ghost btn-sm" @click="toggleSelectMode">
          Cancelar
        </button>
        <button
          type="button"
          class="btn btn-accent btn-sm"
          :disabled="selectedIds.length === 0"
          @click="openBulkModal"
        >
          {{ selectedIds.length === 1 ? 'Comprar' : 'Precio conjunto' }}
        </button>
      </div>
    </div>

    <!-- Collective Purchase Modal -->
    <div v-if="showBulkModal" class="modal-backdrop" @click.self="showBulkModal = false">
      <form class="modal-panel" @submit.prevent="submitBulkPurchase">
        <h3>Compra conjunta ({{ selectedItems.length }})</h3>

        <div class="chip-list" style="margin-top: 0">
          <span v-for="item in selectedItems" :key="item.id" class="chip">
            {{ item.title }}
          </span>
        </div>

        <div class="field">
          <label for="bulk-label">Tienda o concepto (opcional)</label>
          <input
            id="bulk-label"
            v-model="bulkLabel"
            class="input"
            type="text"
            placeholder="Ej. Carnicería"
          />
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label for="bulk-amount">Total del ticket (€)</label>
            <input
              id="bulk-amount"
              v-model="bulkAmount"
              class="input"
              type="text"
              inputmode="decimal"
              placeholder="Ej. 57,00"
              required
            />
          </div>
          <div class="field">
            <label for="bulk-paid-by">Pagado por</label>
            <select id="bulk-paid-by" v-model="bulkPaidById" class="select">
              <option value="">Sin indicar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
          </div>
        </div>

        <!-- Participant split selector -->
        <div v-if="event.participants.length > 0" class="field">
          <label>Quién participa en este gasto</label>
          <div class="split-toggle">
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: bulkSplitMode === 'all' }"
              @click="switchBulkSplitMode('all')"
            >
              Todos
            </button>
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: bulkSplitMode === 'custom' }"
              @click="switchBulkSplitMode('custom')"
            >
              Solo algunos
            </button>
          </div>
          <div v-if="bulkSplitMode === 'custom'" class="split-chips">
            <button
              v-for="p in event.participants"
              :key="p.id"
              type="button"
              class="split-chip"
              :class="{ active: bulkSplitIds.includes(p.id) }"
              @click="bulkSplitIds = toggleId(bulkSplitIds, p.id)"
            >
              {{ p.name }}
            </button>
          </div>
        </div>

        <div v-if="parseEuroToCents(bulkAmount) > 0" class="bulk-preview">
          {{ formatCurrency(parseEuroToCents(bulkAmount), event.currency) }} entre
          {{ selectedItems.length }} artículos
          ({{ formatCurrency(bulkPreviewPerItem, event.currency) }}/u)<template v-if="bulkPayerName">
            · Pagó <strong>{{ bulkPayerName }}</strong></template>.
        </div>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showBulkModal = false">Cancelar</button>
          <button
            type="submit"
            class="btn btn-primary"
            :disabled="bulkSplitMode === 'custom' && bulkSplitIds.length === 0"
          >
            Guardar
          </button>
        </div>
      </form>
    </div>

    <!-- Single Purchase / Edit Modal -->
    <div v-if="modalItem" class="modal-backdrop" @click.self="closeModal">
      <form class="modal-panel" @submit.prevent="submitModal">
        <h3>{{ modalMode === 'purchase' ? 'Registrar compra' : 'Editar artículo' }}</h3>

        <div v-if="modalMode === 'edit'" class="field">
          <label for="edit-title">Artículo</label>
          <input id="edit-title" v-model="formTitle" class="input" type="text" required />
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label for="edit-amount">Importe (€)</label>
            <input
              id="edit-amount"
              v-model="formAmount"
              class="input"
              type="text"
              inputmode="decimal"
              placeholder="Ej. 24,50"
            />
          </div>
          <div class="field">
            <label for="edit-paid-by">Pagado por</label>
            <select id="edit-paid-by" v-model="formPaidById" class="select">
              <option value="">Sin indicar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
          </div>
        </div>

        <!-- Participant split selector -->
        <div v-if="event.participants.length > 0" class="field">
          <label>Quién participa en este gasto</label>
          <div class="split-toggle">
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: formSplitMode === 'all' }"
              @click="switchFormSplitMode('all')"
            >
              Todos
            </button>
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: formSplitMode === 'custom' }"
              @click="switchFormSplitMode('custom')"
            >
              Solo algunos
            </button>
          </div>
          <div v-if="formSplitMode === 'custom'" class="split-chips">
            <button
              v-for="p in event.participants"
              :key="p.id"
              type="button"
              class="split-chip"
              :class="{ active: formSplitIds.includes(p.id) }"
              @click="formSplitIds = toggleId(formSplitIds, p.id)"
            >
              {{ p.name }}
            </button>
          </div>
        </div>

        <div v-if="modalMode === 'edit'" class="form-grid-2">
          <div class="field">
            <label for="edit-category">Categoría</label>
            <select id="edit-category" v-model="formCategory" class="select">
              <option v-for="cat in ITEM_CATEGORIES" :key="cat" :value="cat">{{ cat }}</option>
            </select>
          </div>
          <div class="field">
            <label for="edit-qty">Cantidad</label>
            <input id="edit-qty" v-model="formQuantity" class="input" type="text" placeholder="Ej. 2 kg" />
          </div>
        </div>

        <div v-if="modalMode === 'edit'" class="field">
          <label for="edit-assigned">Persona encargada</label>
          <select id="edit-assigned" v-model="formAssignedId" class="select">
            <option value="">Sin asignar</option>
            <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
              {{ p.name }}
            </option>
          </select>
        </div>

        <div v-if="modalMode === 'edit'" class="field">
          <label for="edit-notes">Notas</label>
          <input id="edit-notes" v-model="formNotes" class="input" type="text" placeholder="Opcional" />
        </div>

        <label
          v-if="modalMode === 'edit'"
          style="display: inline-flex; align-items: center; gap: 8px; font-weight: 600; font-size: 0.9rem; cursor: pointer"
        >
          <input v-model="formPurchased" type="checkbox" />
          Comprado
        </label>

        <div class="modal-actions modal-actions-spread">
          <button
            v-if="modalMode === 'edit'"
            type="button"
            class="btn btn-danger-ghost btn-sm"
            @click="deleteFromModal"
          >
            Eliminar
          </button>
          <div style="display: flex; gap: 8px; margin-left: auto">
            <button type="button" class="btn btn-secondary" @click="closeModal">Cancelar</button>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="formSplitMode === 'custom' && formSplitIds.length === 0"
            >
              Guardar
            </button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>
