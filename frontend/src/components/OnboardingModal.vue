<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  open: boolean
  canInstallPrompt: boolean
}>()

const emit = defineEmits<{
  close: []
  install: []
}>()

const isStandalone = computed(() => {
  if (typeof window === 'undefined') return false
  const nav = window.navigator as Navigator & { standalone?: boolean }
  return window.matchMedia('(display-mode: standalone)').matches || nav.standalone === true
})

const isIos = computed(() => {
  if (typeof window === 'undefined') return false
  const ua = window.navigator.userAgent
  return /iPhone|iPad|iPod/i.test(ua)
})
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
    <div class="modal-panel onboarding-panel" role="dialog" aria-modal="true" aria-label="Primeros pasos en PerolGo">
      <div class="onboarding-head">
        <img src="/icon.svg" alt="" class="brand-mark" />
        <div>
          <h3>¡Bienvenido a PerolGo!</h3>
          <p class="onboarding-sub">Listas compartidas y cuentas claras. Sin registros.</p>
        </div>
      </div>

      <ol class="onboarding-steps">
        <li>
          <span class="onboarding-num">1</span>
          <div>
            <strong>Crea un evento o entra con código</strong>
            <p>Solo ves los eventos cuyo código guardas. Elige <em>Soy…</em> para ver tu resumen y filtrar lo tuyo.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num accent">2</span>
          <div>
            <strong>Anota la compra y los tickets</strong>
            <p>Marca varios artículos para un ticket conjunto y, si solo participan algunos, pon el precio y quién participa en cada uno.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num">3</span>
          <div>
            <strong>Cuadra, salda y avisa</strong>
            <p>Calculamos el mínimo número de pagos. Revisa el balance, pulsa <em>Saldar</em> y avisa por WhatsApp en un toque.</p>
          </div>
        </li>
      </ol>

      <div v-if="!isStandalone" class="pwa-tip">
        <div class="pwa-tip-text">
          <strong>Llévala como una app</strong>
          <p v-if="isIos">
            En Safari, pulsa <strong>Compartir</strong> (↑) y elige <strong>Añadir a pantalla de inicio</strong>.
          </p>
          <p v-else-if="canInstallPrompt">
            Añade PerolGo a tu pantalla de inicio para abrirla a pantalla completa.
          </p>
          <p v-else>
            Desde el menú de tu navegador, elige <strong>Añadir a pantalla de inicio</strong>.
          </p>
        </div>
        <button
          v-if="props.canInstallPrompt && !isIos"
          type="button"
          class="btn btn-secondary btn-sm"
          @click="emit('install')"
        >
          Instalar
        </button>
      </div>

      <div class="onboarding-actions">
        <button type="button" class="btn btn-primary" @click="emit('close')">
          Empezar
        </button>
        <a
          href="/perolgo-explicativo.mp4"
          target="_blank"
          rel="noopener"
          class="btn btn-ghost btn-sm onboarding-video-link"
        >
          Ver vídeo explicativo
        </a>
      </div>
    </div>
  </div>
</template>
