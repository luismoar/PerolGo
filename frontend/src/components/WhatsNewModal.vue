<script setup lang="ts">
import type { AppRelease } from '../utils/changelog'

defineProps<{
  open: boolean
  release: AppRelease
}>()

const emit = defineEmits<{
  close: []
}>()
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')" @touchmove.self.prevent>
    <div
      class="modal-panel onboarding-panel"
      role="dialog"
      aria-modal="true"
      :aria-label="release.title"
    >
      <div class="onboarding-head">
        <img src="/icon.svg" alt="" class="brand-mark" />
        <div>
          <span class="eyebrow" style="margin-bottom: 2px">NUEVA VERSIÓN</span>
          <h3>{{ release.title }}</h3>
          <p class="onboarding-sub">{{ release.subtitle }}</p>
        </div>
      </div>

      <ol class="onboarding-steps">
        <li v-for="(item, idx) in release.highlights" :key="item.title">
          <span class="onboarding-num" :class="{ accent: idx === 0 }">
            {{ idx + 1 }}
          </span>
          <div>
            <strong>{{ item.title }}</strong>
            <p>{{ item.description }}</p>
          </div>
        </li>
      </ol>

      <div class="onboarding-actions">
        <button type="button" class="btn btn-primary" @click="emit('close')">
          ¡Entendido!
        </button>
      </div>
    </div>
  </div>
</template>
