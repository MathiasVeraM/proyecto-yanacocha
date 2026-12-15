<template>
  <div class="vista">
    <section class="tarjeta">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 20s-7-4.4-7-9.5A4 4 0 0 1 12 8a4 4 0 0 1 7 2.5C19 15.6 12 20 12 20Z" />
      </svg>
      <h2>Bienestar animal</h2>
      <p>Esta pantalla estará disponible próximamente.</p>
    </section>
  </div>
</template>

<style scoped>
.vista {
  padding: 16px;
}

.tarjeta {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 48px 24px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  text-align: center;
}

svg {
  width: 40px;
  height: 40px;
  fill: none;
  stroke: var(--color-primary);
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}

h2 {
  font-size: 18px;
}

p {
  color: var(--color-text-muted);
}
</style>
