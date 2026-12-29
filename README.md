# PerolGo

App web para organizar **listas compartidas de compras** entre amigos (picnics, barbacoas, escapadas, pisos compartidos) y **cuadrar cuentas automáticamente** con el **mínimo número posible de transferencias**.

**Demo en vivo:** https://perolgo.cloud.run

## Qué resuelve

Cuando un grupo organiza una comida o un viaje:
1. Cada persona añade lo que hace falta a una **lista compartida**, se asigna artículos y los marca como comprados indicando quién pagó y el importe real.
2. **PerolGo** calcula al céntimo cuánto corresponde a cada participante, el balance neto de cada uno y la lista exacta de transferencias mínimas para dejar todas las cuentas a cero.
3. Incluye un resumen listo para copiar y pegar en WhatsApp y un **código compartible** por evento.

Al arrancar por primera vez, la app carga un evento de ejemplo (*Picnic en el Parque*): 7 amigos, Juan ha pagado 100 € de carne y Pilar 50 € de refrescos.

## Arquitectura

Monorepo simple y mantenible:

```text
PerolGo/
├── backend/                  # FastAPI + SQLModel (SQLite en local, PostgreSQL en producción)
│   ├── app/
│   │   ├── main.py           # Rutas REST y CORS
│   │   ├── models.py         # Tablas Event, Participant, ListItem
│   │   ├── schemas.py        # Contratos Pydantic v2
│   │   ├── settlement.py     # Motor de cuadre en céntimos + optimización exacta
│   │   ├── seed.py           # Datos iniciales de ejemplo
│   │   └── database.py       # Motor SQLAlchemy / SQLModel
│   └── tests/                # Suite pytest (API + algoritmo de liquidación)
└── frontend/                 # Vue 3 + TypeScript + Vite + CSS nativo
    └── src/
        ├── App.vue           # Vista principal, eventos y navegación por pestañas
        ├── components/       # ListTab, SettlementTab, GroupTab
        ├── utils/format.ts   # Moneda en céntimos, iniciales y resumen compartible
        ├── api.ts            # Cliente REST tipado
        └── style.css         # Sistema de diseño propio responsive
```

## Algoritmo de liquidación mínima

Todos los importes se gestionan en **céntimos enteros** para evitar errores de punto flotante.

- **Reparto justo:** si `total % n = r`, los primeros `r` participantes asumen 1 céntimo adicional. Así, la suma de cuotas coincide siempre con el gasto total y la suma de balances netos es exactamente `0`.
- **Mínimo número de transferencias:**
  - Para grupos de hasta **12 personas con saldo distinto de cero**, usa **programación dinámica con máscaras de bits** (`exact`) para encontrar la partición máxima en subconjuntos disjuntos de suma cero. Como un subconjunto de tamaño `k` se liquida en `k - 1` transferencias, maximizar el número de subconjuntos garantiza matemáticamente el **mínimo absoluto** de movimientos.
  - Para grupos mayores, aplica el algoritmo **greedy** emparejando al mayor deudor con el mayor acreedor.

## Cómo ejecutarlo en local

### 1. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

La API queda disponible en `http://127.0.0.1:8000` (documentación interactiva en `/docs`).

Variables opcionales:
- `DATABASE_URL` (por defecto `sqlite:///./perolgo.db`, admite PostgreSQL).
- `CORS_ORIGINS` (por defecto `http://localhost:5173,http://127.0.0.1:5173`).
- `PEROLGO_SEED=0` para desactivar los datos de ejemplo iniciales.

### 2. Frontend (Vue 3 + Vite)

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`. En desarrollo, Vite redirige automáticamente `/api` al backend en `http://127.0.0.1:8000`.

## Tests

```bash
# Backend
cd backend && pytest -v

# Frontend
cd frontend && npm test && npm run build
```

## Endpoints principales

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/api/health` | Estado del servicio |
| `GET` / `POST` | `/api/events` | Listar y crear eventos |
| `GET` / `PATCH` / `DELETE` | `/api/events/{id}` | Detalle, edición y borrado de evento |
| `GET` | `/api/events/by-code/{code}` | Buscar evento por código compartible |
| `POST` / `DELETE` | `/api/events/{id}/participants[/{pid}]` | Gestionar participantes |
| `POST` / `PATCH` / `DELETE` | `/api/events/{id}/items[/{iid}]` | Gestionar ítems de la lista compartida |
| `GET` | `/api/events/{id}/settlement` | Balances por persona y transferencias mínimas |
