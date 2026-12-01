# LuzVE — decisiones y arquitectura (v0.4, 1-dic-2026)

## Publicado
| | |
|---|---|
| App | https://emba14.github.io/luzve/ |
| Repo | https://github.com/emba14/luzve (público, rama `main`, Pages desde `/`) |
| SW | `sw.js` cachea el shell; Supabase siempre va a red |
| Verificado | HTTP 200, `index.html` servido byte a byte igual al local (sha256), MIME `text/html`/`application/manifest+json`/`application/javascript`, SW registrado, reporte escrito desde la versión publicada y leído por la API |

## Backend
| dato | valor |
|---|---|
| Org | `emba luzve` (plan Free) |
| Proyecto | `luzve` · ref `toqqldybphdpuynicrjr` |
| URL | `https://toqqldybphdpuynicrjr.supabase.co` |
| Región | East US (North Virginia) · us-east-1 · Nano |
| Key en la app | publishable `sb_publishable_…` (pública, embebida en el HTML) |
| Key que NUNCA va al cliente | secret `sb_secret_…` (Settings → API Keys) |
| Contraseña Postgres | `~/luzve/.db-password.txt` (en .gitignore) |

## Verificado end-to-end
- `GET`/`POST` a `eventos` y `programados` con la publishable key: 200 / 201.
- Reporte desde la UI publicada → fila en Supabase con `device_id` → lectura de vuelta.
- RLS activo: `select`/`insert` para `anon`, sin `update`/`delete` desde el cliente.
- Filas de prueba borradas (conteos en 0).

## Archivos del repo
| archivo | qué es |
|---|---|
| `index.html` | la app servida por Pages (copia de `app.html`) |
| `app.html` | **fuente a editar**; al cambiar: `cp app.html index.html` + commit |
| `manifest.webmanifest` | manifiesto PWA |
| `sw.js` | service worker (instalable + offline) |
| `supabase/schema.sql` | tablas + RLS (idempotente) |
| `docs/decisiones.md` | este archivo |
| `web/` | copia de trabajo anterior (prototipo v01 incluido) |

## Rutas que NO funcionan para hospedar esto (probadas)
- **Supabase Storage público**: sirve el HTML como `text/plain` con `Content-Security-Policy: default-src 'none'; sandbox` → el navegador no ejecuta nada. Sirve para archivos, no para páginas.

## Publicar cambios
```
cd ~/luzve
cp app.html index.html
git add -A && git commit -m "…"
git push
```
Si `git push` se queda colgado en este equipo/red (falla tras el handshake TLS), usar el header de auth explícito:
```
TOKEN=$(gh auth token); AUTH=$(printf 'x-access-token:%s' "$TOKEN" | base64 -w0)
git -c "http.extraHeader=Authorization: Basic $AUTH" push
```

## Decisiones del usuario
- **Granularidad:** municipio/zona completa (mapa, no solo su sector).
- **Auth:** anónimo con seudónimo local. → publishable key + RLS.
- **Aviso:** detección AUTOMÁTICA del corte.
- **Fase:** PWA primero (hecho y publicado), luego APK.

## Reglas del producto
- Estado por zona derivado, nunca guardado: ≥3 cortes en 40 min → SIN LUZ; retornos ≥ cortes → CON LUZ; programado activo ahora → PROGRAMADO; si no → SIN DATOS (gris).
- Programados: `fuente` obligatoria; <2 confirmaciones → "no confirmado". Nunca inventar la tabla de racionamiento.
- Reportes encolados si no hay conexión; se reintentan al volver.

## Bugs ya corregidos (no reintroducir)
- `const mins/VENTANA` declarados después del primer `render()` → TDZ, pantalla vacía al recargar con datos.
- "Hoy" con `toISOString()` (UTC) → los programados nunca activaban de noche en Venezuela (UTC-4); usar `hoyLocal()`.
- Validación de key que exigía JWT → rechazaba las publishable keys nuevas.

## Detección automática — hallazgos reales
- Android no tiene broadcast fiable de "cambio a batería"; WorkManager periódico mínimo 15 min y no corre exacto (Doze, batería baja, ahorro).
- Al cortar la luz caen WiFi/router: el cel pasa a datos móviles y de carga a descarga.
- Fusionar señales: AC desconectado + pendiente de batería negativa + ping fallando; confirmar con ≥2 vecinos de la misma parroquia.
- Nunca confundir "batería descargando" con corte. `origen` = manual | automatico | vecino.

## Pendiente (en orden)
1. Job diario (cron Hermes) que revise prensa/CORPOELEC y cargue programados con `fuente` + `url_fuente`.
2. Detección automática en Android (TWA + plugin o Kotlin).
3. Anti-abuso: límite de inserts por `device_id` — hoy cualquiera con la key puede escribir.
4. Iconos PWA 192/512 (hoy el manifest no declara iconos; Chrome instala con icono genérico).
