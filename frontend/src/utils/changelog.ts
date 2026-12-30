export interface ReleaseHighlight {
  title: string
  description: string
}

export interface AppRelease {
  id: string
  title: string
  subtitle: string
  highlights: ReleaseHighlight[]
}

/**
 * Update `id` whenever you ship a user-facing feature worth highlighting.
 * Returning users will see the "Novedades" modal once per release ID
 * (stored purely in localStorage — 0 Firestore reads).
 * For silent bugfixes, keep `id` unchanged.
 */
export const LATEST_RELEASE: AppRelease = {
  id: '2026-12-compra-y-llevar',
  title: 'Novedades en PerolGo',
  subtitle: 'Ahora organizar lo que trae cada uno de casa es aún más fácil.',
  highlights: [
    {
      title: 'Dos listas: Compra y A llevar',
      description:
        'Separa lo que hay que comprar de lo que llevas de casa (mantel, tortilla casera, nevera…), sin afectar al cuadre de cuentas.',
    },
    {
      title: 'Filtro «Me toca a mí» en ambas listas',
      description:
        'Consulta al instante qué te toca comprar o llevar por separado, con contador propio.',
    },
    {
      title: 'Marcados al final automáticamente',
      description:
        'Lo que ya está comprado o listo baja al final de la lista para dejar siempre arriba lo pendiente.',
    },
  ],
}
