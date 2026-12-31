<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { ITEM_CATEGORIES, type EventDetail, type ItemType, type ListItem } from '../types'
import { centsToInputValue, formatCurrency, parseEuroToCents } from '../utils/format'
import ConfirmModal from './ConfirmModal.vue'

const props = defineProps<{
  event: EventDetail
  myParticipantId: number | null
}>()

const emit = defineEmits<{
  setMyParticipant: [participantId: number | null]
  addItem: [
    payload: {
      title: string
      item_type?: ItemType
      category: string
      quantity?: string
      assigned_to_id?: number | null
    },
  ]
  updateItem: [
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
  ]
  deleteItem: [itemId: number]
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
}>()

function getItemType(item: ListItem): ItemType {
  return item.item_type === 'bring' ? 'bring' : 'buy'
}

const showAddModal = ref(false)
const addTitleInput = ref<HTMLInputElement | null>(null)
const newItemType = ref<ItemType>('buy')
const newTitle = ref('')
const newQuantity = ref('')
const newAssignedId = ref<string>('')

function openAddModal() {
  // Preselect whichever list (Compra or A llevar) is currently active
  newItemType.value = listMode.value
  newTitle.value = ''
  newQuantity.value = ''
  newAssignedId.value = ''
  showAddModal.value = true
  nextTick(() => {
    addTitleInput.value?.focus()
  })
}

function closeAddModal() {
  showAddModal.value = false
}

const listMode = ref<ItemType>('buy')
const onlyMine = ref(false)

function setListMode(mode: ItemType) {
  listMode.value = mode
  selectedIds.value = []
}

function toggleOnlyMine() {
  onlyMine.value = !onlyMine.value
  selectedIds.value = []
}

// Single purchase / edit modal
const modalItem = ref<ListItem | null>(null)
const modalMode = ref<'purchase' | 'edit'>('purchase')
const formItemType = ref<ItemType>('buy')
const formTitle = ref('')
const formCategory = ref('Comida')
const formQuantity = ref('')
const formNotes = ref('')
const formAssignedId = ref('')
const formPaidById = ref('')
const formError = ref('')
const formAmount = ref('')
const formPurchased = ref(false)
const formSplitMode = ref<'all' | 'custom'>('all')
const formSplitIds = ref<number[]>([])

// Direct checkbox selection (2+ items -> collective ticket, Compra only)
const selectedIds = ref<number[]>([])
const showBulkModal = ref(false)
const bulkAmount = ref('')
const bulkPaidById = ref('')
const bulkError = ref('')
const bulkItemAmounts = ref<Record<number, string>>({})
const bulkItemSplitModes = ref<Record<number, 'all' | 'custom'>>({})
const bulkItemSplitIds = ref<Record<number, number[]>>({})
const bulkItemError = ref('')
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
    if (getItemType(item) === 'buy' && item.purchased && item.purchase_group_id) {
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

const buyItems = computed(() => props.event.items.filter((item) => getItemType(item) === 'buy'))
const bringItems = computed(() => props.event.items.filter((item) => getItemType(item) === 'bring'))
const activeModeItems = computed(() => (listMode.value === 'bring' ? bringItems.value : buyItems.value))

const mineCount = computed(() =>
  props.myParticipantId !== null
    ? activeModeItems.value.filter((item) => item.assigned_to_id === props.myParticipantId).length
    : 0,
)

const filteredItems = computed(() => {
  if (!onlyMine.value) return activeModeItems.value
  if (props.myParticipantId === null) return []
  return activeModeItems.value.filter((item) => item.assigned_to_id === props.myParticipantId)
})

const pendingItems = computed(() => filteredItems.value.filter((item) => !item.purchased))
const doneItems = computed(() => filteredItems.value.filter((item) => item.purchased))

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
}

function switchBulkSplitMode(mode: 'all' | 'custom') {
  bulkSplitMode.value = mode
}

function resolveSplitPayload(mode: 'all' | 'custom', ids: number[]): number[] | null {
  if (mode === 'all') return null
  if (ids.length === 0 || ids.length >= props.event.participants.length) return null
  return [...ids]
}

const hasSelection = computed(() => selectedIds.value.length > 0)

function isSelected(id: number): boolean {
  return selectedIds.value.includes(id)
}

function clearSelection() {
  selectedIds.value = []
}

function toggleSelectItem(id: number) {
  selectedIds.value = toggleId(selectedIds.value, id)
}

const bulkCustomTotalCents = computed(() =>
  selectedItems.value.reduce((sum, item) => sum + parseEuroToCents(bulkItemAmounts.value[item.id] ?? ''), 0),
)

const isBulkPartialSplit = computed(
  () =>
    bulkSplitMode.value === 'custom' &&
    bulkSplitIds.value.length > 0 &&
    bulkSplitIds.value.length < props.event.participants.length,
)

function switchBulkItemSplitMode(itemId: number, mode: 'all' | 'custom') {
  bulkItemSplitModes.value[itemId] = mode
  if (!bulkItemSplitIds.value[itemId]) {
    bulkItemSplitIds.value[itemId] = []
  }
  bulkItemError.value = ''
}

function toggleBulkItemSplitId(itemId: number, participantId: number) {
  const current = bulkItemSplitIds.value[itemId] ?? []
  bulkItemSplitIds.value[itemId] = toggleId(current, participantId)
  bulkItemError.value = ''
}

function openBulkModal() {
  if (selectedIds.value.length === 0) return
  if (selectedIds.value.length === 1) {
    const single = props.event.items.find((i) => i.id === selectedIds.value[0])
    if (single) {
      clearSelection()
      openModal(single, 'purchase')
    }
    return
  }
  const firstWithPayer = selectedItems.value.find((i) => i.paid_by_id)
  bulkPaidById.value = firstWithPayer?.paid_by_id ? String(firstWithPayer.paid_by_id) : ''
  bulkError.value = ''
  bulkItemError.value = ''
  bulkAmount.value = ''
  bulkLabel.value = ''

  const initialAmounts: Record<number, string> = {}
  const initialModes: Record<number, 'all' | 'custom'> = {}
  const initialIds: Record<number, number[]> = {}
  let hasAnyPartial = false

  for (const item of selectedItems.value) {
    initialAmounts[item.id] = centsToInputValue(item.amount_cents)
    const split = item.split_between_ids
    if (split && split.length > 0 && split.length < props.event.participants.length) {
      initialModes[item.id] = 'custom'
      initialIds[item.id] = [...split]
      hasAnyPartial = true
    } else {
      initialModes[item.id] = 'all'
      initialIds[item.id] = []
    }
  }
  bulkItemAmounts.value = initialAmounts
  bulkItemSplitModes.value = initialModes
  bulkItemSplitIds.value = initialIds
  bulkSplitMode.value = hasAnyPartial ? 'custom' : 'all'
  bulkSplitIds.value = []
  showBulkModal.value = true
}

function submitBulkPurchase() {
  if (selectedIds.value.length === 0) return
  if (!bulkPaidById.value) {
    bulkError.value = 'El pagador es obligatorio.'
    return
  }
  bulkError.value = ''

  if (bulkSplitMode.value === 'custom' && selectedItems.value.length > 1) {
    const perItem: Record<number, number> = {}
    const perItemSplits: Record<number, number[] | null> = {}
    let total = 0

    for (const item of selectedItems.value) {
      const cents = parseEuroToCents(bulkItemAmounts.value[item.id] ?? '')
      if (cents <= 0) {
        bulkItemError.value = `Introduce el precio de «${item.title}».`
        return
      }
      const mode = bulkItemSplitModes.value[item.id] ?? 'all'
      const ids = bulkItemSplitIds.value[item.id] ?? []
      if (mode === 'custom' && ids.length === 0) {
        bulkItemError.value = `Selecciona al menos un participante para «${item.title}».`
        return
      }
      perItem[item.id] = cents
      perItemSplits[item.id] = resolveSplitPayload(mode, ids)
      total += cents
    }

    bulkItemError.value = ''
    emit('bulkPurchase', {
      item_ids: [...selectedIds.value],
      paid_by_id: Number(bulkPaidById.value),
      amount_cents: total,
      group_label: bulkLabel.value.trim(),
      item_amounts_cents: perItem,
      item_split_between_ids: perItemSplits,
    })
  } else {
    emit('bulkPurchase', {
      item_ids: [...selectedIds.value],
      paid_by_id: Number(bulkPaidById.value),
      amount_cents: parseEuroToCents(bulkAmount.value),
      group_label: bulkLabel.value.trim(),
      split_between_ids: null,
    })
  }
  showBulkModal.value = false
  clearSelection()
}

const listSections = computed(() => {
  const sections: Array<{ key: 'pending' | 'done'; divider: string | null; items: ListItem[] }> = []
  if (pendingItems.value.length > 0) {
    sections.push({ key: 'pending', divider: null, items: pendingItems.value })
  }
  if (doneItems.value.length > 0) {
    const label = listMode.value === 'bring' ? 'Listos' : 'Comprados'
    sections.push({
      key: 'done',
      divider: `${label} · ${doneItems.value.length}`,
      items: doneItems.value,
    })
  }
  return sections
})

function handleQuickAdd() {
  const title = newTitle.value.trim()
  if (!title) return
  const targetType = newItemType.value
  emit('addItem', {
    title,
    item_type: targetType,
    category: 'Comida',
    quantity: newQuantity.value.trim(),
    assigned_to_id: newAssignedId.value ? Number(newAssignedId.value) : null,
  })
  listMode.value = targetType
  selectedIds.value = []
  newTitle.value = ''
  newQuantity.value = ''
  newAssignedId.value = ''
  showAddModal.value = false
}

function handleTogglePurchased(item: ListItem) {
  if (getItemType(item) === 'bring') {
    emit('updateItem', item.id, { purchased: !item.purchased })
    return
  }
  if (!item.purchased) {
    toggleSelectItem(item.id)
    return
  }
  if (!hasSelection.value) {
    emit('updateItem', item.id, { purchased: false })
  }
}

function handleRowClick(item: ListItem) {
  if (getItemType(item) === 'buy' && hasSelection.value) {
    if (!item.purchased) {
      toggleSelectItem(item.id)
    }
    return
  }
  openModal(item, 'edit')
}

function openModal(item: ListItem, mode: 'purchase' | 'edit') {
  modalItem.value = item
  modalMode.value = mode
  formItemType.value = mode === 'purchase' ? 'buy' : getItemType(item)
  formTitle.value = item.title
  formCategory.value = item.category
  formQuantity.value = item.quantity
  formNotes.value = item.notes
  formAssignedId.value = item.assigned_to_id ? String(item.assigned_to_id) : ''
  formPaidById.value = item.paid_by_id ? String(item.paid_by_id) : ''
  formError.value = ''
  formAmount.value = centsToInputValue(item.amount_cents)
  formPurchased.value = mode === 'purchase' ? true : item.purchased

  const existingSplit = item.split_between_ids
  if (existingSplit && existingSplit.length > 0 && existingSplit.length < props.event.participants.length) {
    formSplitMode.value = 'custom'
    formSplitIds.value = [...existingSplit]
  } else {
    formSplitMode.value = 'all'
    formSplitIds.value = []
  }
}

function closeModal() {
  modalItem.value = null
  formError.value = ''
}

function submitModal() {
  if (!modalItem.value) return
  if (modalMode.value === 'edit' && formItemType.value === 'bring') {
    formError.value = ''
    emit('updateItem', modalItem.value.id, {
      title: formTitle.value.trim() || modalItem.value.title,
      item_type: 'bring',
      quantity: formQuantity.value.trim(),
      notes: formNotes.value.trim(),
      assigned_to_id: formAssignedId.value ? Number(formAssignedId.value) : null,
      purchased: formPurchased.value,
    })
    closeModal()
    return
  }

  const isPurchased = modalMode.value === 'purchase' ? true : formPurchased.value
  if (isPurchased && !formPaidById.value) {
    formError.value = 'El pagador es obligatorio.'
    return
  }
  formError.value = ''
  emit('updateItem', modalItem.value.id, {
    title: formTitle.value.trim() || modalItem.value.title,
    item_type: 'buy',
    category: formCategory.value,
    quantity: formQuantity.value.trim(),
    notes: formNotes.value.trim(),
    assigned_to_id: formAssignedId.value ? Number(formAssignedId.value) : null,
    purchased: isPurchased,
    paid_by_id: formPaidById.value ? Number(formPaidById.value) : null,
    amount_cents: parseEuroToCents(formAmount.value),
    split_between_ids: resolveSplitPayload(formSplitMode.value, formSplitIds.value),
  })
  closeModal()
}

const pendingDeleteItem = ref<{ id: number; title: string } | null>(null)

function deleteFromModal() {
  if (!modalItem.value) return
  pendingDeleteItem.value = { id: modalItem.value.id, title: modalItem.value.title }
}

function confirmDeleteItem() {
  if (!pendingDeleteItem.value) return
  const id = pendingDeleteItem.value.id
  pendingDeleteItem.value = null
  closeModal()
  emit('deleteItem', id)
}
</script>

<template>
  <div class="list-tab-wrap" :class="{ 'has-bulk-bar': hasSelection }">
    <!-- List mode switcher (Compra | A llevar) + independent "Me toca a mí" filter -->
    <div class="list-tools">
      <div class="list-mode-switch" role="tablist" aria-label="Tipo de lista">
        <span
          class="list-mode-thumb"
          :style="{ transform: listMode === 'bring' ? 'translateX(100%)' : 'translateX(0%)' }"
          aria-hidden="true"
        />
        <button
          type="button"
          role="tab"
          :aria-selected="listMode === 'buy'"
          class="list-mode-btn"
          :class="{ active: listMode === 'buy' }"
          @click="setListMode('buy')"
        >
          Compra
          <span class="list-mode-count">{{ buyItems.length }}</span>
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="listMode === 'bring'"
          class="list-mode-btn"
          :class="{ active: listMode === 'bring' }"
          @click="setListMode('bring')"
        >
          A llevar
          <span class="list-mode-count">{{ bringItems.length }}</span>
        </button>
      </div>

      <button
        v-if="event.participants.length > 0"
        type="button"
        class="mine-toggle"
        :class="{ active: onlyMine }"
        :aria-pressed="onlyMine"
        @click="toggleOnlyMine"
      >
        <svg
          width="13"
          height="13"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.3"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
          <circle cx="12" cy="7" r="4" />
        </svg>
        <span>Me toca a mí</span>
        <span v-if="myParticipantId !== null" class="mine-toggle-count">({{ mineCount }})</span>
      </button>
    </div>

    <!-- Inline identity picker if user taps "Me toca a mí" before choosing who they are -->
    <div v-if="onlyMine && myParticipantId === null" class="card empty-state" style="padding: 24px 18px">
      <p style="margin-bottom: 12px">
        Elige quién eres para ver qué te toca {{ listMode === 'bring' ? 'llevar' : 'comprar' }}:
      </p>
      <div class="split-chips" style="justify-content: center">
        <button
          v-for="p in event.participants"
          :key="p.id"
          type="button"
          class="split-chip"
          @click="emit('setMyParticipant', p.id)"
        >
          {{ p.name }}
        </button>
      </div>
    </div>

    <!-- Empty state -->
    <div v-else-if="filteredItems.length === 0" class="card empty-state" style="padding: 32px 18px">
      <p>
        {{
          onlyMine
            ? listMode === 'bring'
              ? 'No tienes nada asignado para llevar todavía.'
              : 'No tienes ningún artículo asignado para comprar.'
            : listMode === 'bring'
              ? 'Aún no hay cosas para llevar de casa.'
              : 'No hay artículos en la lista de compra.'
        }}
      </p>
    </div>

    <!-- Items (pending first, checked moved to bottom) -->
    <div v-else class="item-list">
      <template v-for="section in listSections" :key="section.key">
        <div v-if="section.divider" class="done-divider">
          {{ section.divider }}
        </div>

        <div
          v-for="item in section.items"
          :key="item.id"
          class="card item-row"
          :class="{
            purchased: item.purchased,
            'selectable-row': getItemType(item) === 'bring' || !hasSelection || !item.purchased,
            'select-disabled': getItemType(item) === 'buy' && hasSelection && item.purchased,
            selected: getItemType(item) === 'buy' && !item.purchased && isSelected(item.id),
          }"
          @click="handleRowClick(item)"
        >
          <button
            type="button"
            class="check-btn"
            :class="{
              checked:
                getItemType(item) === 'bring'
                  ? item.purchased
                  : !item.purchased
                    ? isSelected(item.id)
                    : item.purchased,
              'select-check': getItemType(item) === 'buy' && !item.purchased && isSelected(item.id),
            }"
            :disabled="getItemType(item) === 'buy' && hasSelection && item.purchased"
            :aria-label="
              getItemType(item) === 'bring'
                ? item.purchased
                  ? `Marcar ${item.title} como pendiente`
                  : `Marcar ${item.title} como listo`
                : item.purchased
                  ? hasSelection
                    ? `${item.title} ya está comprado`
                    : `Marcar ${item.title} como pendiente`
                  : isSelected(item.id)
                    ? `Deseleccionar ${item.title}`
                    : `Seleccionar ${item.title}`
            "
            @click.stop="handleTogglePurchased(item)"
          >
            <svg
              v-if="
                getItemType(item) === 'bring'
                  ? item.purchased
                  : !item.purchased
                    ? isSelected(item.id)
                    : item.purchased
              "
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
              <template v-if="getItemType(item) === 'bring'">
                <span v-if="item.assigned_to_id && participantMap.get(item.assigned_to_id)">
                  Lleva {{ participantMap.get(item.assigned_to_id)?.name }}
                </span>
                <span v-else>Sin asignar</span>
              </template>
              <template v-else>
                <span v-if="item.purchased && item.paid_by_id && participantMap.get(item.paid_by_id)">
                  Pagó {{ participantMap.get(item.paid_by_id)?.name }}
                </span>
                <span v-else-if="item.assigned_to_id && participantMap.get(item.assigned_to_id)">
                  {{ participantMap.get(item.assigned_to_id)?.name }}
                </span>
              </template>
            </div>
            <div
              v-if="
                getItemType(item) === 'buy' &&
                (splitBadgeLabel(item) || (item.purchase_group_id && groupTotals.get(item.purchase_group_id)))
              "
              class="item-badges"
            >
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

          <template v-if="getItemType(item) === 'bring'">
            <span v-if="item.purchased" class="pill pill-positive">✓ Listo</span>
          </template>
          <template v-else>
            <span v-if="item.purchased" class="item-amount">
              {{ formatCurrency(item.amount_cents, event.currency) }}
            </span>
            <button
              v-else-if="!hasSelection"
              type="button"
              class="btn btn-secondary btn-sm"
              @click.stop="openModal(item, 'purchase')"
            >
              Comprar
            </button>
          </template>
        </div>
      </template>
    </div>

    <!-- Floating Add Button (only mounted inside Lista tab) -->
    <Teleport to="body">
      <Transition name="dock-pop" appear>
        <button
          v-if="!hasSelection && !showAddModal && !modalItem && !showBulkModal"
          type="button"
          class="btn btn-primary fab-add"
          aria-label="Añadir artículo"
          @click="openAddModal"
        >
          <svg
            width="17"
            height="17"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.6"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <line x1="12" y1="5" x2="12" y2="19" />
            <line x1="5" y1="12" x2="19" y2="12" />
          </svg>
          Añadir artículo
        </button>
      </Transition>
    </Teleport>

    <!-- Add New Item Modal (preselects active list: Compra or A llevar) -->
    <Teleport to="body">
      <div
        v-if="showAddModal"
        class="modal-backdrop"
        @click.self="closeAddModal"
        @touchmove.self.prevent
      >
        <form class="modal-panel" @submit.prevent="handleQuickAdd">
        <h3>Nuevo artículo</h3>

        <div class="field">
          <label>Lista</label>
          <div class="split-toggle">
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: newItemType === 'buy' }"
              @click="newItemType = 'buy'"
            >
              Compra
            </button>
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: newItemType === 'bring' }"
              @click="newItemType = 'bring'"
            >
              A llevar
            </button>
          </div>
        </div>

        <div class="field">
          <label for="item-title">Descripción</label>
          <input
            id="item-title"
            ref="addTitleInput"
            v-model="newTitle"
            class="input"
            type="text"
            :placeholder="
              newItemType === 'bring'
                ? 'Ej. Mantel, tortilla de patatas, sillas...'
                : 'Ej. Carbón, ensalada, bolsas de hielo...'
            "
            required
          />
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label for="item-qty">Cantidad</label>
            <input
              id="item-qty"
              v-model="newQuantity"
              class="input"
              type="text"
              :placeholder="newItemType === 'bring' ? 'Ej. 2 unidades' : 'Ej. 2 packs'"
            />
          </div>
          <div class="field">
            <label for="item-assigned">
              {{ newItemType === 'bring' ? 'Quién lo lleva' : 'Quién se encarga' }}
            </label>
            <select id="item-assigned" v-model="newAssignedId" class="select">
              <option value="">Sin asignar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
          </div>
        </div>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="closeAddModal">
            Cancelar
          </button>
          <button type="submit" class="btn btn-primary">Añadir</button>
        </div>
      </form>
      </div>
    </Teleport>

    <!-- Floating Action Bar (appears automatically when 1+ pending checkboxes are selected) -->
    <Transition name="dock-pop">
      <div v-if="hasSelection" class="bulk-bar" role="region" aria-label="Acciones de compra">
        <div class="bulk-bar-info">
          <strong>{{ selectedIds.length }}</strong>
          {{ selectedIds.length === 1 ? 'seleccionado' : 'seleccionados' }}
        </div>
        <div class="bulk-bar-actions">
          <button type="button" class="btn btn-ghost btn-sm" @click="clearSelection">
            Cancelar
          </button>
          <button
            type="button"
            class="btn btn-accent btn-sm"
            @click="openBulkModal"
          >
            {{ selectedIds.length === 1 ? 'Comprar' : 'Precio conjunto' }}
          </button>
        </div>
      </div>
    </Transition>

    <!-- Collective Purchase Modal -->
    <Teleport to="body">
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
          <div v-if="!isBulkPartialSplit && bulkSplitMode !== 'custom'" class="field">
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
          <div class="field" :style="bulkSplitMode === 'custom' ? 'grid-column: 1 / -1' : ''">
            <label for="bulk-paid-by">Pagado por *</label>
            <select
              id="bulk-paid-by"
              v-model="bulkPaidById"
              class="select"
              :class="{ 'select-error': bulkError }"
              @change="bulkError = ''"
            >
              <option value="">Sin asignar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
            <p v-if="bulkError" class="field-error" role="alert">{{ bulkError }}</p>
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
              @click="switchBulkSplitMode('all'); bulkItemError = ''"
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
        </div>

        <!-- Per-item price & participant selector when split is not the same for everyone -->
        <div v-if="bulkSplitMode === 'custom' && selectedItems.length > 1" class="field">
          <label>Precio y participantes por artículo *</label>
          <p class="per-item-note">
            Indica el precio y quién participa en cada artículo por separado.
          </p>
          <div class="per-item-list">
            <div v-for="item in selectedItems" :key="item.id" class="per-item-card">
              <div class="per-item-head">
                <span class="per-item-title">{{ item.title }}</span>
                <input
                  v-model="bulkItemAmounts[item.id]"
                  class="input per-item-input"
                  type="text"
                  inputmode="decimal"
                  placeholder="0,00 €"
                  @input="bulkItemError = ''"
                />
              </div>

              <div class="split-toggle split-toggle-sm">
                <button
                  type="button"
                  class="split-toggle-btn"
                  :class="{ active: (bulkItemSplitModes[item.id] ?? 'all') === 'all' }"
                  @click="switchBulkItemSplitMode(item.id, 'all')"
                >
                  Todos ({{ event.participants.length }})
                </button>
                <button
                  type="button"
                  class="split-toggle-btn"
                  :class="{ active: bulkItemSplitModes[item.id] === 'custom' }"
                  @click="switchBulkItemSplitMode(item.id, 'custom')"
                >
                  Solo algunos
                  <template v-if="bulkItemSplitModes[item.id] === 'custom' && (bulkItemSplitIds[item.id]?.length ?? 0) > 0">
                    ({{ bulkItemSplitIds[item.id]?.length }})
                  </template>
                </button>
              </div>

              <div v-if="bulkItemSplitModes[item.id] === 'custom'" class="split-chips">
                <button
                  v-for="p in event.participants"
                  :key="p.id"
                  type="button"
                  class="split-chip"
                  :class="{ active: (bulkItemSplitIds[item.id] ?? []).includes(p.id) }"
                  @click="toggleBulkItemSplitId(item.id, p.id)"
                >
                  {{ p.name }}
                </button>
              </div>
            </div>
          </div>
          <p v-if="bulkItemError" class="field-error" role="alert">{{ bulkItemError }}</p>
        </div>

        <div
          v-if="bulkSplitMode === 'custom' && bulkCustomTotalCents > 0"
          class="bulk-preview"
        >
          Total del ticket: <strong>{{ formatCurrency(bulkCustomTotalCents, event.currency) }}</strong><template v-if="bulkPayerName">
            · Pagó <strong>{{ bulkPayerName }}</strong></template>.
        </div>
        <div v-else-if="bulkSplitMode !== 'custom' && parseEuroToCents(bulkAmount) > 0" class="bulk-preview">
          {{ formatCurrency(parseEuroToCents(bulkAmount), event.currency) }} entre
          {{ selectedItems.length }} artículos
          ({{ formatCurrency(bulkPreviewPerItem, event.currency) }}/u)<template v-if="bulkPayerName">
            · Pagó <strong>{{ bulkPayerName }}</strong></template>.
        </div>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="showBulkModal = false">Cancelar</button>
          <button type="submit" class="btn btn-primary">
            Guardar
          </button>
        </div>
      </form>
    </div>
    </Teleport>

    <!-- Single Purchase / Edit Modal -->
    <Teleport to="body">
    <div v-if="modalItem" class="modal-backdrop" @click.self="closeModal" @touchmove.self.prevent>
      <form
        class="modal-panel"
        role="dialog"
        aria-modal="true"
        :aria-label="modalMode === 'purchase' ? 'Registrar compra' : 'Editar artículo'"
        @submit.prevent="submitModal"
      >
        <h3>{{ modalMode === 'purchase' ? 'Registrar compra' : 'Editar artículo' }}</h3>

        <div v-if="modalMode === 'edit'" class="field">
          <label>Lista</label>
          <div class="split-toggle">
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: formItemType === 'buy' }"
              @click="formItemType = 'buy'; formError = ''"
            >
              Compra
            </button>
            <button
              type="button"
              class="split-toggle-btn"
              :class="{ active: formItemType === 'bring' }"
              @click="formItemType = 'bring'; formError = ''"
            >
              A llevar
            </button>
          </div>
        </div>

        <div v-if="modalMode === 'edit'" class="field">
          <label for="edit-title">Artículo</label>
          <input id="edit-title" v-model="formTitle" class="input" type="text" required />
        </div>

        <template v-if="modalMode === 'purchase' || formItemType === 'buy'">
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
              <label for="edit-paid-by">
                Pagado por{{ modalMode === 'purchase' || formPurchased ? ' *' : '' }}
              </label>
              <select
                id="edit-paid-by"
                v-model="formPaidById"
                class="select"
                :class="{ 'select-error': formError }"
                @change="formError = ''"
              >
                <option value="">Sin asignar</option>
                <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                  {{ p.name }}
                </option>
              </select>
              <p v-if="formError" class="field-error" role="alert">{{ formError }}</p>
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
        </template>

        <div v-if="modalMode === 'edit' && formItemType === 'buy'" class="form-grid-2">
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

        <div v-if="modalMode === 'edit' && formItemType === 'bring'" class="form-grid-2">
          <div class="field">
            <label for="edit-qty-bring">Cantidad</label>
            <input id="edit-qty-bring" v-model="formQuantity" class="input" type="text" placeholder="Ej. 2 unidades" />
          </div>
          <div class="field">
            <label for="edit-assigned-bring">Quién lo lleva</label>
            <select id="edit-assigned-bring" v-model="formAssignedId" class="select">
              <option value="">Sin asignar</option>
              <option v-for="p in event.participants" :key="p.id" :value="String(p.id)">
                {{ p.name }}
              </option>
            </select>
          </div>
        </div>

        <div v-if="modalMode === 'edit' && formItemType === 'buy'" class="field">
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
          {{ formItemType === 'bring' ? 'Listo' : 'Comprado' }}
        </label>

        <div class="modal-actions modal-actions-spread">
          <button
            v-if="modalMode === 'edit'"
            type="button"
            class="btn btn-danger-ghost modal-delete-btn"
            @click="deleteFromModal"
          >
            Eliminar artículo
          </button>
          <div class="modal-actions-main">
            <button type="button" class="btn btn-secondary" @click="closeModal">Cancelar</button>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="
                (modalMode === 'purchase' || formItemType === 'buy') &&
                formSplitMode === 'custom' &&
                formSplitIds.length === 0
              "
            >
              Guardar
            </button>
          </div>
        </div>
      </form>
    </div>
    </Teleport>

    <ConfirmModal
      :open="pendingDeleteItem !== null"
      title="Eliminar artículo"
      :message="`¿Eliminar &quot;${pendingDeleteItem?.title ?? ''}&quot; de la lista?`"
      confirm-label="Eliminar"
      :danger="true"
      @cancel="pendingDeleteItem = null"
      @confirm="confirmDeleteItem"
    />
  </div>
</template>
