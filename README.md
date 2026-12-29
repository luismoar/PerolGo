# PerolGo

App web **mobile-first** (instalable como **PWA**) para organizar **listas compartidas de compras** entre amigos (picnics, barbacoas, escapadas, pisos compartidos) y **cuadrar cuentas automáticamente** con el **mínimo número posible de transferencias**.

**App en vivo:** https://perolgo.cloud.run

## Características principales

- **Listas compartidas:** añade artículos con descripción, cantidad y persona encargada, y edita cualquier detalle tocando el artículo.
- **Compra individual o conjunta (ticket compartido):** marca un artículo directamente con *Comprar*, o selecciona los checkboxes de varios artículos pendientes para introducir el **total del ticket** en un solo paso (p. ej. la cuenta de la carnicería).
- **Reparto por artículo (`Todos` / `Solo algunos`):** elige quién participa en cada gasto (p. ej. solo quienes beben cerveza). El motor calcula todo al céntimo para que la suma de balances netos sea siempre `0`.
- **Gasto directo desde Cuadre:** añade gastos rápidos sin pasar antes por la lista (hielo, aparcamiento, gasolina).
- **Cuadre y liquidación mínima:**
  - Cálculo exacto del menor número de transferencias.
  - Botón **Saldar** para registrar deudas pagadas e historial **Deudas saldadas** con opción **Deshacer**.
  - **Desglose por persona** desplegable en *Balance* para ver exactamente qué artículos componen la parte de cada uno.
- **Acceso privado por código:** cada navegador solo ve los eventos cuyo código ha introducido o creado (`localStorage`), sin registro ni contraseñas. Comparte enlaces directos (`https://perolgo.cloud.run/?code=CODIGO`) usando la **hoja nativa de compartir** del móvil (con fallback automático a portapapeles).
- **Actualización ligera:** botón manual de refresco y recarga automática al volver a la pestaña (`visibilitychange`).
- **Confirmaciones propias:** modales coherentes con el diseño de la app (*bottom sheet* en móvil) para quitar evento, eliminar evento, quitar participante, eliminar artículo y deshacer pago.
- **Instalable como PWA:** manifiesto, icono propio y service worker ligero para añadir PerolGo a la pantalla de inicio del móvil.

## Arquitectura

```text
PerolGo/
├── backend/
│   ├── app/
│   │   ├── main.py             # API REST FastAPI (SQLModel: SQLite / PostgreSQL)
│   │   ├── cloud_main.py       # Entrypoint Cloud Run (Firestore Enterprise REST v1)
│   │   ├── firestore_store.py  # Cliente Firestore sin dependencias C
│   │   ├── models.py           # Event, Participant, ListItem, SettlementPayment
│   │   ├── schemas.py          # Contratos Pydantic v2
│   │   ├── settlement.py       # Motor de cuadre en céntimos + optimización exacta
│   │   ├── seed.py             # Datos de ejemplo iniciales
│   │   └── database.py         # Configuración SQLAlchemy / SQLModel
│   ├── requirements.txt        # Dependencias locales y tests
│   ├── requirements-prod.txt   # Dependencias ligeras para Cloud Run
│   └── tests/                  # Suite pytest (11 tests)
├── frontend/
│   ├── public/                 # manifest.webmanifest, icon.svg, sw.js (PWA)
│   └── src/
│       ├── App.vue             # Navegación, localStorage, refresco y modales
│       ├── components/         # ListTab, SettlementTab, GroupTab, ConfirmModal
│       ├── utils/              # format.ts, storage.ts, share.ts (+ tests Vitest)
│       ├── api.ts              # Cliente REST tipado
│       └── style.css           # Sistema de diseño propio mobile-first
└── firestore.rules             # Reglas restrictivas (acceso solo vía backend IAM)
```

## Algoritmo de liquidación mínima

Todos los importes se gestionan en **céntimos enteros** para evitar errores de redondeo:

- **Reparto exacto por artículo:** si `amount_cents % k = r`, los primeros `r` participantes de ese gasto asumen 1 céntimo adicional. Cada gasto guarda también su desglose por persona.
- **Mínimo número de transferencias:**
  - Hasta **12 personas con saldo distinto de cero**, aplica **programación dinámica con máscaras de bits** (`exact`) para maximizar el número de subconjuntos disjuntos de suma cero (`m - s` transferencias exactas).
  - Para grupos mayores, aplica el algoritmo **greedy** emparejando al mayor deudor con el mayor acreedor.
- **Deudas saldadas:** los pagos registrados ajustan únicamente el saldo neto (`paid - share + sent - received`) sin alterar el gasto total ni las cuotas individuales.

## Cómo ejecutarlo en local

### 1. Backend (FastAPI + SQLite)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API en `http://127.0.0.1:8000` (Swagger en `/docs`).

### 2. Frontend (Vue 3 + Vite)

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`. Vite redirige automáticamente `/api` al backend local.

## Tests

```bash
# Backend (11 tests)
cd backend && pytest -v

# Frontend (7 tests + type check + build)
cd frontend && npm test && npm run build
```

## Endpoints principales

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/api/health` | Estado del servicio y motor de almacenamiento |
| `POST` | `/api/events/lookup` | Devuelve únicamente los eventos cuyos códigos se envían |
| `POST` | `/api/events` | Crea un evento con participantes iniciales |
| `GET` / `PATCH` / `DELETE` | `/api/events/{id}` | Detalle, edición y borrado de evento |
| `GET` | `/api/events/by-code/{code}` | Abre un evento por su código compartible |
| `POST` / `DELETE` | `/api/events/{id}/participants[/{pid}]` | Añadir o quitar participantes |
| `POST` / `PATCH` / `DELETE` | `/api/events/{id}/items[/{iid}]` | Alta, edición, reparto parcial y borrado de artículos |
| `POST` | `/api/events/{id}/items/bulk-purchase` | Compra conjunta (ticket compartido) |
| `GET` | `/api/events/{id}/settlement` | Total, transferencias mínimas, deudas saldadas y balance con desglose |
| `POST` / `DELETE` | `/api/events/{id}/settlement/payments[/{pid}]` | Saldar o deshacer un pago |
