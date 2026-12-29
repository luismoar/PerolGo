<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  label?: string
  actionLabel: string
}>()

const emit = defineEmits<{
  confirm: []
}>()

const trackRef = ref<HTMLElement | null>(null)
const dragging = ref(false)
const confirmed = ref(false)
const progress = ref(0) // 0..1

let startX = 0
let maxTravel = 1

const THUMB_SIZE = 36
const PADDING = 4

function onPointerDown(e: PointerEvent) {
  if (confirmed.value) return
  const track = trackRef.value
  if (!track) return

  maxTravel = Math.max(1, track.clientWidth - THUMB_SIZE - PADDING * 2)
  startX = e.clientX - progress.value * maxTravel
  dragging.value = true
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}

function onPointerMove(e: PointerEvent) {
  if (!dragging.value || confirmed.value) return
  const delta = e.clientX - startX
  progress.value = Math.max(0, Math.min(1, delta / maxTravel))
}

function finishDrag() {
  if (!dragging.value || confirmed.value) return
  dragging.value = false
  if (progress.value >= 0.78) {
    progress.value = 1
    confirmed.value = true
    window.setTimeout(() => {
      emit('confirm')
    }, 180)
  } else {
    progress.value = 0
  }
}

function onKeyActivate() {
  if (confirmed.value) return
  progress.value = 1
  confirmed.value = true
  window.setTimeout(() => {
    emit('confirm')
  }, 180)
}

const thumbStyle = computed(() => {
  const trackWidth = trackRef.value?.clientWidth ?? 240
  const travel = Math.max(0, trackWidth - THUMB_SIZE - PADDING * 2)
  return {
    transform: `translateX(${(progress.value * travel).toFixed(1)}px)`,
  }
})

const fillStyle = computed(() => {
  const trackWidth = trackRef.value?.clientWidth ?? 240
  const travel = Math.max(0, trackWidth - THUMB_SIZE - PADDING * 2)
  const width = THUMB_SIZE + PADDING * 2 + progress.value * travel
  return {
    width: `${width.toFixed(1)}px`,
  }
})

const labelOpacity = computed(() => Math.max(0, 1 - progress.value * 1.8))
</script>

<template>
  <div
    ref="trackRef"
    class="slide-track"
    :class="{ dragging, confirmed }"
    role="button"
    tabindex="0"
    :aria-label="props.actionLabel"
    @keydown.enter.prevent="onKeyActivate"
    @keydown.space.prevent="onKeyActivate"
  >
    <div class="slide-fill" :style="fillStyle" aria-hidden="true" />
    <span class="slide-label" :style="{ opacity: labelOpacity }">
      {{ confirmed ? 'Saldado' : props.label || 'Desliza para saldar' }}
    </span>
    <div
      class="slide-thumb"
      :style="thumbStyle"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="finishDrag"
      @pointercancel="finishDrag"
    >
      <svg
        v-if="confirmed"
        width="16"
        height="16"
        viewBox="0 0 20 20"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M4.5 10.5L8.2 14.2L15.8 6.5"
          stroke="currentColor"
          stroke-width="2.5"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <svg
        v-else
        width="16"
        height="16"
        viewBox="0 0 20 20"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M4.5 10H15.5M15.5 10L11 5.5M15.5 10L11 14.5"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </div>
  </div>
</template>
