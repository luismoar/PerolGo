<script setup lang="ts">
defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
}>()
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
    <div class="modal-panel privacy-panel" role="dialog" aria-modal="true" aria-label="Privacidad en PerolGo">
      <div class="privacy-head">
        <img src="/icon.svg" alt="" class="brand-mark" />
        <div>
          <h3>Privacidad en PerolGo</h3>
          <p class="privacy-sub">Gratis y sin registro. Aquí tienes todo claro.</p>
        </div>
      </div>

      <div class="privacy-sections">
        <section class="privacy-section">
          <h4>Qué guardamos</h4>
          <ul>
            <li>
              <strong>En tu navegador (<code>localStorage</code>):</strong> los códigos de los eventos que abres, tu selección de <em>«Soy…»</em> y si ya viste la bienvenida o las novedades.
            </li>
            <li>
              <strong>En la nube (Google Cloud Firestore):</strong> el nombre y descripción del evento, los nombres de los participantes, la lista de artículos, los precios y los pagos marcados como saldados.
            </li>
          </ul>
        </section>

        <section class="privacy-section">
          <h4>Qué NO guardamos</h4>
          <ul>
            <li>Sin cuentas, sin contraseñas, sin correo electrónico ni teléfono.</li>
            <li>Sin cookies de rastreo, sin publicidad y sin venta de datos a terceros.</li>
            <li>Sin datos bancarios ni pagos reales dentro de la app (solo anotáis quién pagó cada gasto).</li>
          </ul>
        </section>

        <section class="privacy-section">
          <h4>Control y contacto</h4>
          <p>
            Puedes quitar un evento de tu lista local en cualquier momento con el botón <strong>×</strong> o eliminarlo por completo desde la pestaña <strong>Grupo</strong>. El perol de ejemplo es de solo lectura y no almacena cambios.
          </p>
          <p class="privacy-contact">
            ¿Dudas o quieres pedir ayuda con tus datos? Escríbenos a
            <a href="mailto:info@perolgo.com">info@perolgo.com</a>.
          </p>
        </section>
      </div>

      <div class="privacy-actions">
        <button type="button" class="btn btn-primary" @click="emit('close')">
          Entendido
        </button>
      </div>
    </div>
  </div>
</template>
