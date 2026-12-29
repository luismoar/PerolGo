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

const THUMB_SIZE = 38
const PADDING = 4

function spawnSparks() {
  if (typeof window === 'undefined') return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const track = trackRef.value
  if (!track) return
  const rect = track.getBoundingClientRect()
  const cx = rect.right - THUMB_SIZE / 2 - PADDING
  const cy = rect.top + rect.height / 2
  const colors = ['#00A859', '#FF4419', '#101114', '#19CF78']
  for (let i = 0; i < 12; i++) {
    const spark = document.createElement('div')
    spark.className = 'settle-spark'
    const angle = (Math.PI * 2 * i) / 12 + (Math.random() - 0.5) * 0.35
    const dist = 26 + Math.random() * 34
    spark.style.left = `${cx}px`
    spark.style.top = `${cy}px`
    spark.style.background = colors[i % colors.length]
    spark.style.setProperty('--dx', `${Math.cos(angle) * dist}px`)
    spark.style.setProperty('--dy', `${Math.sin(angle) * dist}px`)
    document.body.appendChild(spark)
    window.setTimeout(() => spark.remove(), 680)
  }
}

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

function triggerConfirm() {
  progress.value = 1
  confirmed.value = true
  spawnSparks()
  window.setTimeout(() => {
    emit('confirm')
  }, 220)
}

function finishDrag() {
  if (!dragging.value || confirmed.value) return
  dragging.value = false
  if (progress.value >= 0.76) {
    triggerConfirm()
  } else {
    progress.value = 0
  }
}

function onKeyActivate() {
  if (confirmed.value) return
  triggerConfirm()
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

const labelOpacity = computed(() => Math.max(0, 1 - progress.value * 1.75))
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
      <span class="slide-shimmer">
        {{ confirmed ? 'Saldado ✓' : `${props.label || 'Desliza para saldar'} ››` }}
      </span>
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
        width="17"
        height="17"
        viewBox="0 0 20 20"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M4.5 10.5L8.2 14.2L15.8 6.5"
          stroke="currentColor"
          stroke-width="2.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <svg
        v-else
        width="17"
        height="17"
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden="true"
      >
        <polyline
          points="9 18 15 12 9 6"
          stroke="currentColor"
          stroke-width="2.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </div>
  </div>
</template>
