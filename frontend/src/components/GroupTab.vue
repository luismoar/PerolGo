<script setup lang="ts">
import { ref, watch } from 'vue'
import type { EventDetail } from '../types'
import { getInitials } from '../utils/format'
import { buildEventShareUrl } from '../utils/storage'
import ConfirmModal from './ConfirmModal.vue'

const props = defineProps<{
  event: EventDetail
}>()

const emit = defineEmits<{
  addParticipant: [name: string]
  removeParticipant: [participantId: number]
  updateEvent: [payload: { name: string; description: string }]
  deleteEvent: []
  copyText: [text: string, label: string]
  shareEvent: [payload: { name: string; url: string }]
}>()

const newName = ref('')
const eventName = ref(props.event.name)
const eventDescription = ref(props.event.description)

const pendingRemove = ref<{ id: number; name: string } | null>(null)
const showDeleteConfirm = ref(false)

watch(
  () => props.event,
  (ev) => {
    eventName.value = ev.name
    eventDescription.value = ev.description
  },
)

function handleAddParticipant() {
  const cleaned = newName.value.trim()
  if (!cleaned) return
  emit('addParticipant', cleaned)
  newName.value = ''
}

function handleSaveEvent() {
  const cleaned = eventName.value.trim()
  if (!cleaned) return
  emit('updateEvent', {
    name: cleaned,
    description: eventDescription.value.trim(),
  })
}

function copyShareCode() {
  emit('copyText', props.event.share_code, 'Código copiado')
}

function shareInvite() {
  emit('shareEvent', {
    name: props.event.name,
    url: buildEventShareUrl(props.event.share_code),
  })
}

function confirmRemove() {
  if (!pendingRemove.value) return
  const id = pendingRemove.value.id
  pendingRemove.value = null
  emit('removeParticipant', id)
}

function confirmDeleteEvent() {
  showDeleteConfirm.value = false
  emit('deleteEvent')
}
</script>

<template>
  <div class="group-stack">
    <!-- Share code + native share link (Obsidian Monolith) -->
    <section class="invite-monolith">
      <span class="eyebrow">Código del evento</span>
      <div class="share-box">
        <button
          type="button"
          class="share-code-btn"
          title="Copiar código"
          @click="copyShareCode"
        >
          {{ event.share_code }}
        </button>
        <div class="share-actions-row">
          <button type="button" class="btn btn-primary btn-sm" @click="copyShareCode">
            Copiar código
          </button>
          <button type="button" class="btn btn-monolith-soft btn-sm" @click="shareInvite">
            Compartir enlace
          </button>
        </div>
      </div>
    </section>

    <!-- Participants -->
    <section class="card section-card">
      <h2 class="section-title" style="margin-bottom: 12px">
        Participantes ({{ event.participants.length }})
      </h2>

      <form class="chip-input-row" @submit.prevent="handleAddParticipant">
        <input
          v-model="newName"
          class="input"
          type="text"
          placeholder="Añadir persona..."
          required
        />
        <button type="submit" class="btn btn-primary btn-sm">Añadir</button>
      </form>

      <div v-if="event.participants.length === 0" class="empty-state" style="padding: 18px 8px">
        <p>Todavía no hay participantes.</p>
      </div>

      <div v-else class="participant-list">
        <div v-for="p in event.participants" :key="p.id" class="balance-row-compact">
          <div class="balance-person">
            <span class="avatar avatar-sm" :style="{ background: p.color }">
              {{ getInitials(p.name) }}
            </span>
            <span>{{ p.name }}</span>
          </div>
          <button
            type="button"
            class="btn btn-danger-ghost btn-sm"
            :aria-label="`Quitar a ${p.name}`"
            @click="pendingRemove = { id: p.id, name: p.name }"
          >
            Quitar
          </button>
        </div>
      </div>
    </section>

    <!-- Settings -->
    <section class="card section-card">
      <h2 class="section-title" style="margin-bottom: 12px">Evento</h2>
      <form style="display: flex; flex-direction: column; gap: 10px" @submit.prevent="handleSaveEvent">
        <input v-model="eventName" class="input" type="text" placeholder="Nombre del evento" required />
        <input v-model="eventDescription" class="input" type="text" placeholder="Descripción (opcional)" />
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 10px">
          <button type="submit" class="btn btn-primary btn-sm">Guardar</button>
          <button type="button" class="btn btn-danger-ghost btn-sm" @click="showDeleteConfirm = true">
            Eliminar evento
          </button>
        </div>
      </form>
    </section>

    <ConfirmModal
      :open="pendingRemove !== null"
      title="Quitar participante"
      :message="`¿Quitar a &quot;${pendingRemove?.name ?? ''}&quot; del grupo? Se actualizarán sus asignaciones y el reparto.`"
      confirm-label="Quitar"
      :danger="true"
      @cancel="pendingRemove = null"
      @confirm="confirmRemove"
    />

    <ConfirmModal
      :open="showDeleteConfirm"
      title="Eliminar evento"
      :message="`¿Eliminar &quot;${event.name}&quot; junto con su lista y sus gastos para todo el grupo?`"
      confirm-label="Eliminar"
      :danger="true"
      @cancel="showDeleteConfirm = false"
      @confirm="confirmDeleteEvent"
    />
  </div>
</template>
