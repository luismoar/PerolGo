<script setup lang="ts">
import { ref, watch } from 'vue'
import type { EventDetail } from '../types'
import { getInitials } from '../utils/format'
import { buildEventShareUrl } from '../utils/storage'

const props = defineProps<{
  event: EventDetail
}>()

const emit = defineEmits<{
  addParticipant: [name: string]
  removeParticipant: [participantId: number]
  updateEvent: [payload: { name: string; description: string }]
  deleteEvent: []
  copyText: [text: string, label: string]
}>()

const newName = ref('')
const eventName = ref(props.event.name)
const eventDescription = ref(props.event.description)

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

function copyShareLink() {
  emit('copyText', buildEventShareUrl(props.event.share_code), 'Enlace copiado')
}

function confirmDelete() {
  if (window.confirm(`¿Eliminar "${props.event.name}"?`)) {
    emit('deleteEvent')
  }
}

function confirmRemoveParticipant(participantId: number, name: string) {
  if (window.confirm(`¿Quitar a "${name}" del grupo? Se actualizarán sus asignaciones y el reparto.`)) {
    emit('removeParticipant', participantId)
  }
}
</script>

<template>
  <div class="group-stack">
    <!-- Share code + direct link -->
    <section class="card section-card">
      <h2 class="section-title" style="margin-bottom: 10px">Código del evento</h2>
      <div class="share-box">
        <button
          type="button"
          class="share-code-btn"
          title="Copiar código"
          @click="copyShareCode"
        >
          {{ event.share_code }}
        </button>
        <button type="button" class="btn btn-primary btn-sm" @click="copyShareLink">
          Compartir enlace
        </button>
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
            @click="confirmRemoveParticipant(p.id, p.name)"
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
          <button type="button" class="btn btn-danger-ghost btn-sm" @click="confirmDelete">
            Eliminar evento
          </button>
        </div>
      </form>
    </section>
  </div>
</template>
