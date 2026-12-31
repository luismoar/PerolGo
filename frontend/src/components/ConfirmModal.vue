<script setup lang="ts">
defineProps<{
  open: boolean
  title: string
  message: string
  confirmLabel?: string
  danger?: boolean
}>()

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-backdrop" @click.self="emit('cancel')">
      <div class="modal-panel" role="alertdialog" aria-modal="true" :aria-label="title">
        <div>
          <h3>{{ title }}</h3>
          <p style="margin: 6px 0 0; color: var(--text-muted); font-size: 0.92rem">
            {{ message }}
          </p>
        </div>
        <div class="confirm-actions">
          <button type="button" class="btn btn-secondary" @click="emit('cancel')">
            Cancelar
          </button>
          <button
            type="button"
            class="btn"
            :class="danger ? 'btn-danger-solid' : 'btn-primary'"
            @click="emit('confirm')"
          >
            {{ confirmLabel ?? 'Confirmar' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
