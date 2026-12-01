# LuzVE — decisiones y arquitectura (v0.3, 30-nov-2026)

## Backend creado (30-nov-2026)
| dato | valor |
|---|---|
| Org | `emba luzve` (plan Free) |
| Proyecto | `luzve` · ref `toqqldybphdpuynicrjr` |
| URL | `https://toqqldybphdpuynicrjr.supabase.co` |
| Región | East US (North Virginia) · us-east-1 · compute Nano |
| Key en la app | publishable `sb_publishable_…` (pública, va embebida en el HTML) |
| Key que NUNCA va al cliente | secret `sb_secret_…` (Settings → API Keys) |
| Contraseña Postgres | en `~/luzve/.db-password.txt` (no commitear) |

El proyecto ya viene configurado dentro de la app (`const DEF` en `web/app.html`), así que abre conectada sin tocar Ajustes.

## Verificado end-to-end (30-nov-2026)
- `GET /rest/v1/eventos` y `/programados` → 200 con la publishable key.
- `POST /rest/v1/eventos` desde curl → 201, con `apikey` sola o `apikey` + `Bearer`.
- Reporte enviado desde la UI de la app → aparece en Supabase con `device_id` del teléfono.
- Filas de prueba borradas: ambos conteos en 0.
- RLS activo: `select`/`insert` para `anon`, sin `update`/`delete` desde el cliente.

## Decisiones tomadas por el usuario
- **Granularidad:** municipio/zona completa (mapa, no solo su sector).
- **Auth:** anónimo con seudónimo local (sin Google/email). → publishable key + RLS.
- **Aviso:** detección AUTOMÁTICA del corte, aunque el usuario no reporte.
- **Fase:** prototipo web/PWA primero (hecho), luego APK.

## Archivos
| archivo | qué es |
|---|---|
| `web/index.html` | app completa (se sirve/abre tal cual) |
| `web/app.html` | **fuente a editar** — al cambiar: `cp app.html index.html` |
| `web/prototipo-v01.html` | versión 0.1 sin backend, congelada |
| `web/manifest.webmanifest` | manifiesto PWA (instalable desde Chrome) |
| `supabase/schema.sql` | tablas + RLS (ya aplicado; idempotente si hay que recrear) |

## Arquitectura
- Un solo HTML, sin build ni SDK: Supabase por **REST** (`/rest/v1/...`) con `apikey` (+ `Bearer`).
- **Doble modo:** sin URL/key → localStorage puro. Con URL/key → lee/escribe en Supabase y guarda caché local.
- **Cola offline:** los reportes se encolan y se reintentan al volver la conexión.
- Estado por zona **derivado, nunca guardado**: ≥3 cortes en 40 min → SIN LUZ; retornos ≥ cortes → CON LUZ; programado activo ahora → PROGRAMADO; si no → SIN DATOS (gris).
- Programados: `fuente` obligatoria; con <2 confirmaciones se muestra "no confirmado".

## Bugs ya corregidos (no reintroducir)
- `const mins/VENTANA` declarados después del primer `render()` → TDZ, pantalla vacía al recargar con datos.
- "Hoy" con `toISOString()` (UTC) → los programados nunca activaban de noche en Venezuela (UTC-4); usar `hoyLocal()`.
- Validación de key que exigía JWT → rechazaba las publishable keys nuevas; ahora acepta `sb_publishable_…` y rechaza `sb_secret…`.

## Detección automática — hallazgos reales (verificados)
- Android no tiene broadcast fiable de "cambio a batería"; WorkManager periódico mínimo 15 min y no corre exacto (Doze, batería baja, ahorro).
- Al cortar la luz caen WiFi/router: el cel pasa a datos móviles y de carga a descarga.
- Señales a fusionar: AC desconectado + pendiente de batería negativa + ping fallando; confirmar con ≥2 vecinos de la misma parroquia.
- Nunca confundir "batería descargando" con corte. Eventos con `origen` = manual | automatico | vecino.

## Fuentes de cortes PROGRAMADOS (verificado 30-nov-2026)
- `corpoelec.gob.ve/mantenimientos/` caído/refused desde aquí; los buscadores ven caché y la prensa replica horarios.
- Formato oficial: noticia con fecha, municipio, sector y rango horario. No hay API pública.
- Nunca inventar la tabla de racionamiento; mostrar solo lo que tenga fuente.

## Pendiente (en orden)
1. Publicar el PWA (GitHub Pages / Netlify / Vercel) para instalarlo desde el teléfono sin cable.
2. Job diario (cron Hermes) que revise prensa/CORPOELEC y cargue programados con `fuente` + `url_fuente`.
3. Detección automática en Android (TWA + plugin o Kotlin) con señales AC/batería/red.
4. Anti-abuso: límite de inserts por `device_id` (Edge Function o trigger) — hoy cualquiera con la key puede escribir.
