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
}>()

const newTitle = ref('')
const newCategory = ref<string>('Comida')
const newQuantity = ref('')
const newAssignedId = ref<string>('')

const statusFilter = ref<'all' | 'pending' | 'purchased'>('all')
const search = ref('')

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

const participantMap = computed(() => {
  const map = new Map<number, { name: string; color: string }>()
  for (const p of props.event.participants) {
    map.set(p.id, { name: p.name, color: p.color })
  }
  return map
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
    return (
      item.title.toLowerCase().includes(query) ||
      item.category.toLowerCase().includes(query) ||
      assigned.toLowerCase().includes(query) ||
      payer.toLowerCase().includes(query)
    )
  })
})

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
  if (item.purchased) {
    emit('updateItem', item.id, { purchased: false })
  } else {
    openModal(item, 'purchase')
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
  <div>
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

    <!-- Filters -->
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
      <input
        v-model="search"
        class="input"
        type="search"
        placeholder="Buscar artículo o persona..."
        style="max-width: 240px"
      />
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
        :class="{ purchased: item.purchased }"
      >
        <button
          type="button"
          class="check-btn"
          :class="{ checked: item.purchased }"
          :title="item.purchased ? 'Marcar como pendiente' : 'Marcar como comprado'"
          :aria-label="item.purchased ? `Marcar ${item.title} como pendiente` : `Marcar ${item.title} como comprado`"
          @click="handleTogglePurchased(item)"
        >
          <svg v-if="item.purchased" width="14" height="14" viewBox="0 0 20 20" fill="none">
            <path d="M4 10.5L8 14.5L16 6" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>

        <div class="item-main">
          <div class="item-title-line">
            <span class="item-title">{{ item.title }}</span>
            <span class="pill">{{ item.category }}</span>
            <span v-if="item.quantity" class="pill pill-accent">{{ item.quantity }}</span>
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

        <div class="item-right" style="display: flex; align-items: center; gap: 10px">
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

    <!-- Purchase / Edit Modal -->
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
