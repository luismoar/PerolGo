<script setup lang="ts">
const emit = defineEmits<{
  install: []
  dismiss: []
}>()
</script>

<template>
  <div
    class="install-banner stagger-in"
    role="button"
    tabindex="0"
    aria-label="Añadir PerolGo a la pantalla de inicio de tu teléfono"
    @click="emit('install')"
    @keydown.enter.prevent="emit('install')"
    @keydown.space.prevent="emit('install')"
  >
    <img src="/icon.svg" alt="" class="install-banner-icon" />
    <div class="install-banner-body">
      <strong>Añadir a pantalla de inicio</strong>
      <p>Pulsa aquí y añade la app a la pantalla de inicio de tu teléfono.</p>
    </div>
    <span class="install-banner-action" aria-hidden="true">Añadir</span>
    <button
      type="button"
      class="install-banner-close"
      title="Ocultar"
      aria-label="Ocultar aviso de instalación"
      @click.stop="emit('dismiss')"
    >
      ×
    </button>
  </div>
</template>
