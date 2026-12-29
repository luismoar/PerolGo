<script setup lang="ts">
import { computed, ref } from 'vue'
import { ITEM_CATEGORIES, type EventDetail, type ListItem } from '../types'
import { centsToInputValue, formatCurrency, getInitials, parseEuroToCents } from '../utils/format'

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
    },
  ]
  deleteItem: [itemId: number]
  bulkPurchase: [
    payload: {
      item_ids: number[]
      paid_by_id: number | null
      amount_cents: number
      group_label?: string
    },
  ]
}>()

const newTitle = ref('')
const newCategory = ref<string>('Comida')
const newQuantity = ref('')
const newAssignedId = ref<string>('')

const statusFilter = ref<'all' | 'pending' | 'purchased'>('all')
const search = ref('')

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

// Multi-select / collective purchase mode
const selectMode = ref(false)
const selectedIds = ref<number[]>([])
const showBulkModal = ref(false)
const bulkAmount = ref('')
const bulkPaidById = ref('')
const bulkLabel = ref('')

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
        label: item.purchase_group_label || 'Compra conjunta',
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

const filteredItems = computed(() => {
  const query = search.value.trim().toLowerCase()
  return props.event.items.filter((item) => {
    if (statusFilter.value === 'pending' && item.purchased) return false
    if (statusFilter.value === 'purchased' && !item.purchased) return false
    if (!query) return true
    const assigned = item.assigned_to_id ? participantMap.value.get(item.assigned_to_id)?.name ?? '' : ''
    const payer = item.paid_by_id ? participantMap.value.get(item.paid_by_id)?.name ?? '' : ''
    const groupLabel = item.purchase_group_label ?? ''
    return (
      item.title.toLowerCase().includes(query) ||
      item.category.toLowerCase().includes(query) ||
      assigned.toLowerCase().includes(query) ||
      payer.toLowerCase().includes(query) ||
      groupLabel.toLowerCase().includes(query)
    )
  })
})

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

function isSelected(id: number): boolean {
  return selectedIds.value.includes(id)
}

function toggleSelectMode() {
  selectMode.value = !selectMode.value
  selectedIds.value = []
}

function toggleSelectItem(id: number) {
  if (isSelected(id)) {
    selectedIds.value = selectedIds.value.filter((itemId) => itemId !== id)
  } else {
    selectedIds.value = [...selectedIds.value, id]
  }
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
  showBulkModal.value = true
}

function closeBulkModal() {
  showBulkModal.value = false
}

function submitBulkPurchase() {
  if (selectedIds.value.length === 0) return
  emit('bulkPurchase', {
    item_ids: [...selectedIds.value],
    paid_by_id: bulkPaidById.value ? Number(bulkPaidById.value) : null,
    amount_cents: parseEuroToCents(bulkAmount.value),
    group_label: bulkLabel.value.trim(),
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
    category: newCategory.value,
    quantity: newQuantity.value.trim(),
    assigned_to_id: newAssignedId.value ? Number(newAssignedId.value) : null,
  })
  newTitle.value = ''
  newQuantity.value = ''
  newAssignedId.value = ''
}

function handleTogglePurchased(item: ListItem) {
  if (selectMode.value) {
    toggleSelectItem(item.id)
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
    toggleSelectItem(item.id)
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
}

function closeModal() {
  modalItem.value = null
}

function submitModal() {
  if (!modalItem.value) return
  const payload = {
    title: formTitle.value.trim() || modalItem.value.title,
    category: formCategory.value,
    quantity: formQuantity.value.trim(),
    notes: formNotes.value.trim(),
    assigned_to_id: formAssignedId.value ? Number(formAssignedId.value) : null,
    purchased: modalMode.value === 'purchase' ? true : formPurchased.value,
    paid_by_id: formPaidById.value ? Number(formPaidById.value) : null,
    amount_cents: parseEuroToCents(formAmount.value),
  }
  emit('updateItem', modalItem.value.id, payload)
  closeModal()
}
</script>

<template>
  <div :class="{ 'has-bulk-bar': selectMode }">
    <!-- Quick Add -->
    <form class="card quick-add" @submit.prevent="handleQuickAdd">
      <div class="quick-add-grid">
        <div class="field quick-add-title">
          <label for="item-title">Añadir a la lista</label>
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
          <label for="item-category">Categoría</label>
          <select id="item-category" v-model="newCategory" class="select">
            <option v-for="cat in ITEM_CATEGORIES" :key="cat" :value="cat">{{ cat }}</option>
          </select>
        </div>
        <div class="field">
          <label for="item-qty">Cantidad</label>
          <input id="item-qty" v-model="newQuantity" class="input" type="text" placeholder="Ej. 2 packs" />
        </div>
        <div class="field">
          <label for="item-assigned">Se encarga</label>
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

    <!-- Filters & Multi-select toggle -->
    <div class="filter-bar">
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

      <div class="filter-controls">
        <input
          v-model="search"
          class="input filter-search"
          type="search"
          placeholder="Buscar artículo o persona..."
        />
        <button
          v-if="event.items.length > 0"
          type="button"
          class="btn btn-sm"
          :class="selectMode ? 'btn-accent' : 'btn-secondary'"
          @click="toggleSelectMode"
        >
          {{ selectMode ? 'Cancelar selección' : 'Seleccionar varios' }}
        </button>
      </div>
    </div>

    <div v-if="selectMode" class="select-hint">
      Marca todos los artículos de un mismo ticket (por ejemplo, todo lo de la <strong>carnicería</strong>) y pulsa <strong>Poner precio conjunto</strong>.
    </div>

    <!-- Items -->
    <div v-if="filteredItems.length === 0" class="card empty-state">
      <h3>No hay artículos aquí</h3>
      <p>Añade algo arriba o cambia el filtro para ver el resto de la lista.</p>
    </div>

    <div v-else class="item-list">
      <div
        v-for="item in filteredItems"
        :key="item.id"
        class="card item-row"
        :class="{
          purchased: item.purchased && !selectMode,
          'selectable-row': selectMode,
          selected: selectMode && isSelected(item.id),
        }"
        @click="handleRowClick(item)"
      >
        <button
          type="button"
          class="check-btn"
          :class="{
            checked: selectMode ? isSelected(item.id) : item.purchased,
            'select-check': selectMode,
          }"
          :title="
            selectMode
              ? 'Seleccionar para compra conjunta'
              : item.purchased
                ? 'Marcar como pendiente'
                : 'Marcar como comprado'
          "
          :aria-label="
            selectMode
              ? `Seleccionar ${item.title}`
              : item.purchased
                ? `Marcar ${item.title} como pendiente`
                : `Marcar ${item.title} como comprado`
          "
          @click.stop="handleTogglePurchased(item)"
        >
          <svg
            v-if="selectMode ? isSelected(item.id) : item.purchased"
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
          <div class="item-title-line">
            <span class="item-title">{{ item.title }}</span>
            <span class="pill">{{ item.category }}</span>
            <span v-if="item.quantity" class="pill pill-accent">{{ item.quantity }}</span>
            <span
              v-if="item.purchase_group_id && groupTotals.get(item.purchase_group_id)"
              class="pill pill-primary"
            >
              {{ groupTotals.get(item.purchase_group_id)?.label }} · ticket
              {{ formatCurrency(groupTotals.get(item.purchase_group_id)?.total ?? 0, event.currency) }}
            </span>
          </div>
          <div class="item-meta">
            <template v-if="item.purchased && item.paid_by_id && participantMap.get(item.paid_by_id)">
              <span style="display: inline-flex; align-items: center; gap: 6px">
                <span
                  class="avatar avatar-sm"
                  :style="{ background: participantMap.get(item.paid_by_id)?.color }"
                >
                  {{ getInitials(participantMap.get(item.paid_by_id)?.name ?? '') }}
                </span>
                Pagado por <strong>{{ participantMap.get(item.paid_by_id)?.name }}</strong>
              </span>
            </template>
            <template v-else-if="item.assigned_to_id && participantMap.get(item.assigned_to_id)">
              <span style="display: inline-flex; align-items: center; gap: 6px">
                <span
                  class="avatar avatar-sm"
                  :style="{ background: participantMap.get(item.assigned_to_id)?.color }"
                >
                  {{ getInitials(participantMap.get(item.assigned_to_id)?.name ?? '') }}
                </span>
                Encargado a <strong>{{ participantMap.get(item.assigned_to_id)?.name }}</strong>
              </span>
            </template>
            <template v-else>
              <span>Sin asignar</span>
            </template>
            <span v-if="item.notes" style="color: var(--text-soft)">· {{ item.notes }}</span>
          </div>
        </div>

        <div v-if="!selectMode" class="item-right" style="display: flex; align-items: center; gap: 10px">
          <span v-if="item.purchased" class="item-amount">
            {{ formatCurrency(item.amount_cents, event.currency) }}
          </span>
          <button
            v-else
            type="button"
            class="btn btn-secondary btn-sm"
            @click="openModal(item, 'purchase')"
          >
            Comprado
          </button>
          <div class="item-actions">
            <button
              type="button"
              class="btn btn-ghost btn-sm"
              title="Editar"
              :aria-label="`Editar ${item.title}`"
              @click="openModal(item, 'edit')"
            >
              Editar
            </button>
            <button
              type="button"
              class="btn btn-danger-ghost btn-sm"
              title="Eliminar"
              :aria-label="`Eliminar ${item.title}`"
              @click="emit('deleteItem', item.id)"
            >
              Borrar
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Floating Bulk Action Bar -->
    <div v-if="selectMode" class="bulk-bar" role="region" aria-label="Acciones de compra conjunta">
      <div class="bulk-bar-info">
        <strong>{{ selectedIds.length }}</strong>
        {{ selectedIds.length === 1 ? 'artículo seleccionado' : 'artículos seleccionados' }}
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
          {{
            selectedIds.length === 1
              ? 'Registrar compra'
              : 'Poner precio conjunto'
          }}
        </button>
      </div>
    </div>

    <!-- Collective Purchase Modal -->
    <div v-if="showBulkModal" class="modal-backdrop" @click.self="closeBulkModal">
      <form class="modal-panel" @submit.prevent="submitBulkPurchase">
        <div>
          <h3>Registrar compra conjunta</h3>
          <p style="margin: 4px 0 0; color: var(--text-muted); font-size: 0.9rem">
            Introduce el total del ticket para marcar los {{ selectedItems.length }} artículos a la vez.
          </p>
        </div>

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
            placeholder="Ej. Carnicería, Mercadona, Panadería..."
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

        <div v-if="parseEuroToCents(bulkAmount) > 0" class="bulk-preview">
          Se repartirán <strong>{{ formatCurrency(parseEuroToCents(bulkAmount), event.currency) }}</strong>
          entre {{ selectedItems.length }} artículos
          ({{ formatCurrency(bulkPreviewPerItem, event.currency) }}/u aprox.)<template v-if="bulkPayerName">
            a nombre de <strong>{{ bulkPayerName }}</strong></template>.
        </div>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="closeBulkModal">Cancelar</button>
          <button type="submit" class="btn btn-primary">Guardar compra conjunta</button>
        </div>
      </form>
    </div>

    <!-- Single Purchase / Edit Modal -->
    <div v-if="modalItem" class="modal-backdrop" @click.self="closeModal">
      <form class="modal-panel" @submit.prevent="submitModal">
        <div>
          <h3>{{ modalMode === 'purchase' ? 'Registrar compra' : 'Editar artículo' }}</h3>
          <p style="margin: 4px 0 0; color: var(--text-muted); font-size: 0.9rem">
            {{
              modalMode === 'purchase'
                ? 'Indica quién lo pagó y el importe real para cuadrar cuentas automáticamente.'
                : 'Actualiza los detalles, el responsable o el gasto registrado.'
            }}
          </p>
        </div>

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
          Marcar como comprado
        </label>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="closeModal">Cancelar</button>
          <button type="submit" class="btn btn-primary">
            {{ modalMode === 'purchase' ? 'Guardar compra' : 'Guardar cambios' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
