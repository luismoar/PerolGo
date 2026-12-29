<script setup lang="ts">
import { ref, watch } from 'vue'
import type { EventDetail } from '../types'
import { getInitials } from '../utils/format'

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
  emit('copyText', props.event.share_code, 'Código copiado al portapapeles')
}

function copyShareLink() {
  const url = `${window.location.origin}/?code=${encodeURIComponent(props.event.share_code)}`
  emit('copyText', url, 'Enlace directo copiado para WhatsApp')
}

function confirmDelete() {
  if (window.confirm(`¿Eliminar "${props.event.name}" junto con su lista y sus gastos?`)) {
    emit('deleteEvent')
  }
}
</script>

<template>
  <div class="group-grid">
    <!-- Participants -->
    <section class="card section-card">
      <h2 class="section-title">Participantes ({{ event.participants.length }})</h2>
      <p style="margin: 4px 0 14px; font-size: 0.86rem; color: var(--text-muted)">
        El reparto se calcula a partes iguales entre todas las personas del grupo.
      </p>

      <form class="chip-input-row" @submit.prevent="handleAddParticipant">
        <input
          v-model="newName"
          class="input"
          type="text"
          placeholder="Nombre de la persona..."
          required
        />
        <button type="submit" class="btn btn-primary">Añadir</button>
      </form>

      <div v-if="event.participants.length === 0" class="empty-state" style="padding: 24px 12px">
        <p>Todavía no hay participantes.</p>
      </div>

      <div v-else class="participant-list">
        <div v-for="p in event.participants" :key="p.id" class="participant-row">
          <div style="display: flex; align-items: center; gap: 10px; font-weight: 600">
            <span class="avatar" :style="{ background: p.color }">{{ getInitials(p.name) }}</span>
            <span>{{ p.name }}</span>
          </div>
          <button
            type="button"
            class="btn btn-danger-ghost btn-sm"
            :aria-label="`Quitar a ${p.name}`"
            @click="emit('removeParticipant', p.id)"
          >
            Quitar
          </button>
        </div>
      </div>
    </section>

    <!-- Settings & Share -->
    <div style="display: flex; flex-direction: column; gap: 18px">
      <section class="card section-card">
        <h2 class="section-title">Compartir evento</h2>
        <p style="margin: 4px 0 0; font-size: 0.86rem; color: var(--text-muted)">
          Solo las personas con este código o enlace pueden ver y editar la lista.
        </p>
        <div class="share-box">
          <span class="share-code">{{ event.share_code }}</span>
          <div style="display: flex; gap: 6px; flex-wrap: wrap">
            <button type="button" class="btn btn-secondary btn-sm" @click="copyShareCode">
              Copiar código
            </button>
            <button type="button" class="btn btn-primary btn-sm" @click="copyShareLink">
              Copiar enlace
            </button>
          </div>
        </div>
      </section>

      <section class="card section-card">
        <h2 class="section-title" style="margin-bottom: 12px">Ajustes del evento</h2>
        <form style="display: flex; flex-direction: column; gap: 12px" @submit.prevent="handleSaveEvent">
          <div class="field">
            <label for="ev-name">Nombre</label>
            <input id="ev-name" v-model="eventName" class="input" type="text" required />
          </div>
          <div class="field">
            <label for="ev-desc">Descripción</label>
            <textarea id="ev-desc" v-model="eventDescription" class="textarea" rows="2" />
          </div>
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap">
            <button type="submit" class="btn btn-primary btn-sm">Guardar cambios</button>
            <button type="button" class="btn btn-danger-ghost btn-sm" @click="confirmDelete">
              Eliminar evento
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>
