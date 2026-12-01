#!/usr/bin/env python3
"""LuzVE — sync sin usuarios.

1) Señal de red: prefijos BGP visibles de Venezuela y de CANTV (IODA, Georgia Tech).
   Si caen de golpe, hay apagón grande aunque nadie reporte.
2) Cortes anunciados/reportados: RSS de prensa venezolana -> tabla programados,
   con fuente y enlace. Solo lo que menciona un estado real.

Escribe en Supabase con la publishable key (RLS permite select/insert a anon).
Doc: docs/decisiones.md
"""
import json
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, date
from statistics import median
from xml.etree import ElementTree as ET

SB = "https://toqqldybphdpuynicrjr.supabase.co"
KEY = "sb_publishable_vDvpjQJmnqJ8b7wKI8BnIQ_KeQQbL4B"

IODA = "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw"

# (nombre legible, tipo en la tabla, entidad IODA)
SENALES = [
    ("Venezuela", "internet_ve", "country/VE"),
    ("CANTV (AS8048)", "internet_cantv", "asn/8048"),
]

FEEDS = [
    ("El Pitazo", "https://www.elpitazo.net/feed/"),
    ("Efecto Cocuyo", "https://efectococuyo.com/feed/"),
    ("TalCual", "https://talcualdigital.com/feed/"),
    ("Noticia al Día", "https://noticiaaldia.com/feed/"),
    ("Monitoreamos", "https://monitoreamos.com/feed/"),
    ("Caraota Digital", "https://caraotadigital.net/feed/"),
    ("2001", "https://www.2001online.com/feed/"),
]

ESTADOS = [
    "Amazonas", "Anzoátegui", "Apure", "Aragua", "Barinas", "Bolívar", "Carabobo",
    "Cojedes", "Delta Amacuro", "Distrito Capital", "Falcón", "Guárico", "Lara",
    "Mérida", "Miranda", "Monagas", "Nueva Esparta", "Portuguesa", "Sucre",
    "Táchira", "Trujillo", "Vargas", "Yaracuy", "Zulia",
]

# municipios -> estado (solo los que salen en prensa a menudo)
MUNICIPIOS = {
    "Maracaibo": "Zulia", "San Francisco": "Zulia", "Cabimas": "Zulia",
    "Machiques": "Zulia", "Villa del Rosario": "Zulia", "Jesús Enrique Lossada": "Zulia",
    "Libertador": "Distrito Capital", "Sucre": "Miranda", "Baruta": "Miranda",
    "Chacao": "Miranda", "Guaicaipuro": "Miranda", "Valencia": "Carabobo",
    "Naguanagua": "Carabobo", "San Diego": "Carabobo", "Iribarren": "Lara",
    "Sotillo": "Anzoátegui", "Anaco": "Anzoátegui", "Bolívar": "Anzoátegui",
    "Girardot": "Aragua", "Santiago Mariño": "Aragua", "Caroní": "Bolívar",
    "Heres": "Bolívar", "Mariño": "Nueva Esparta", "Vargas": "Vargas",
    "San Cristóbal": "Táchira", "Maturín": "Monagas", "Barinas": "Barinas",
    "Páez": "Portuguesa", "Miranda": "Falcón", "Colina": "Falcón",
    "Tucupita": "Delta Amacuro", "Atures": "Amazonas",
}

# parroquias/sectores que salen en prensa -> municipio
PARROQUIAS = {
    "Petare": "Libertador", "Catia": "Libertador", "Antímano": "Libertador",
    "El Valle": "Libertador", "Caricuao": "Libertador", "El Recreo": "Libertador",
    "Chacao": "Chacao", "Los Palos Grandes": "Chacao", "Casanova": "Chacao",
    "Baruta": "Baruta", "Las Minas": "Baruta", "Los Teques": "Guaicaipuro",
    "Maiquetía": "Vargas", "Catia La Mar": "Vargas", "Porlamar": "Mariño",
    "Pampatar": "Mariño", "Puerto La Cruz": "Sotillo", "Pozuelos": "Sotillo",
    "Lechería": "Bolívar", "El Tigre": "Bolívar", "Turmero": "Santiago Mariño",
    "San Félix": "Caroní", "Alta Vista": "Caroní", "Acarigua": "Páez",
    "Araure": "Páez", "Cumaná": "Sucre", "Valera": "Trujillo",
    "Valle de la Pascua": "Infante", "Puerto Ayacucho": "Atures",
    "Alto Barinas": "Barinas", "La Concepción": "Jesús Enrique Lossada",
    "Sinamaica": "Jesús Enrique Lossada", "El Rosario de Perijá": "Villa del Rosario",
    "Tucucu": "Machiques", "Ciudad Ojeda": "Cabimas", "Santa Bárbara del Zulia": "Colón",
}

# Solo noticias de CORTE (las de obras de Corpoelec no sirven: no dicen que no hay luz)
KW = re.compile(
    r"(apag[oó]n|sin luz|sin electricidad|sin servicio el[eé]ctrico|"
    r"corte[s]? (de|del) (luz|electricidad|servicio|fluido)|corte el[eé]ctrico|"
    r"falla[s]? el[eé]ctrica|racionamiento|fluctuaci[oó]n el[eé]ctrica|"
    r"baj[oó]n de (luz|tensi[oó]n|voltaje)|interrupci[oó]n del servicio el[eé]ctrico)",
    re.I,
)
# medio local: si no nombra estado, se asume su región
MEDIO_LOCAL = {"Noticia al Día": "Zulia"}
TAG = re.compile(r"<[^>]+>")
TZ = timezone.utc


def log(msg):
    print(f"{datetime.now(TZ).isoformat(timespec='seconds')} {msg}", flush=True)


def get_json(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "LuzVE-sync/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def get_text(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "LuzVE-sync/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def sb_insert(table, rows, on_conflict=None, timeout=40):
    """Insert vía REST con la publishable key. Devuelve nº de filas aceptadas."""
    if not rows:
        return 0
    url = f"{SB}/rest/v1/{table}"
    if on_conflict:
        url += f"?on_conflict={on_conflict}"
    body = json.dumps(rows).encode()
    headers = {
        "apikey": KEY,
        "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal" + (",resolution=merge-duplicates" if on_conflict else ""),
    }
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return len(rows) if r.status < 300 else 0
    except urllib.error.HTTPError as e:
        log(f"ERROR insert {table}: {e.code} {e.read()[:200]!r}")
        return 0


# ---------------------------------------------------------------- señal de red
def leer_senal(nombre, tipo, entidad):
    ahora = int(time.time())
    desde = ahora - 24 * 3600
    url = f"{IODA}/{entidad}?from={desde}&until={ahora}&datasource=bgp"
    try:
        d = get_json(url)
    except Exception as e:
        log(f"{tipo}: no pude leer IODA ({e})")
        return None
    if d.get("error") or not d.get("data"):
        log(f"{tipo}: IODA sin datos ({str(d.get('error'))[:80]})")
        return None
    serie = d["data"][0][0]["values"]
    vivos = [v for v in serie if isinstance(v, (int, float))]
    if len(vivos) < 24:                     # menos de 2 h de datos: no opinar
        log(f"{tipo}: serie muy corta ({len(vivos)})")
        return None

    # línea base: mediana de todo menos la última hora; actual: mediana de los últimos 6 puntos (30 min)
    corte = max(6, len(vivos) - 12)
    base = median(vivos[:corte])
    actual = median(vivos[-6:])
    if not base:
        return None
    var = (actual - base) / base

    if var <= -0.35:
        nivel = "caida"
    elif var <= -0.10:
        nivel = "baja"
    else:
        nivel = "normal"

    fila = {
        "tipo": tipo,
        "valor": float(actual),
        "linea_base": float(base),
        "variacion": round(float(var), 4),
        "nivel": nivel,
        "detalle": {"nombre": nombre, "entidad": entidad, "muestras": len(vivos), "ventana_min": 30},
    }
    log(f"{tipo}: actual={actual:.0f} base={base:.0f} var={var:+.1%} -> {nivel}")
    return fila


# ------------------------------------------------------------------- prensa
def limpiar(txt):
    return re.sub(r"\s+", " ", TAG.sub(" ", txt or "")).strip()


def detectar_estado(texto):
    for e in ESTADOS:
        if re.search(rf"\b{re.escape(e)}\b", texto, re.I):
            return e
    return None


def detectar_municipio(texto, estado=None):
    for m, e in MUNICIPIOS.items():
        if estado not in (None, "") and e != estado:
            continue
        if re.search(rf"\b{re.escape(m)}\b", texto, re.I):
            return m
    return None


def detectar_parroquia(texto):
    for p in PARROQUIAS:
        if re.search(rf"\b{re.escape(p)}\b", texto, re.I):
            return p
    return None


def leer_feed(medio, url):
    try:
        xml = get_text(url)
    except Exception as e:
        log(f"feed {medio}: error ({e})")
        return []
    try:
        root = ET.fromstring(xml.encode("utf-8", "replace"))
    except Exception as e:
        log(f"feed {medio}: XML inválido ({e})")
        return []

    hoy = date.today().isoformat()
    filas, vistos = [], set()
    for it in root.iter("item"):
        titulo = limpiar((it.findtext("title") or ""))
        link = (it.findtext("link") or "").strip()
        desc = limpiar((it.findtext("description") or ""))
        texto = f"{titulo}. {desc}"
        if not link or link in vistos:
            continue
        if not KW.search(texto):
            continue
        muni = detectar_municipio(texto)
        parro = detectar_parroquia(texto)
        if not muni and parro:
            muni = PARROQUIAS.get(parro)
        estado = detectar_estado(texto) or (MUNICIPIOS.get(muni) if muni else None) or MEDIO_LOCAL.get(medio)
        if not estado:
            continue
        muni = detectar_municipio(texto, estado) or muni or estado
        vistos.add(link)
        filas.append({
            "estado": estado,
            "municipio": muni,
            "parroquia": parro,
            "fecha": hoy,
            "h0": None,
            "h1": None,
            "fuente": f"Prensa · {medio}",
            "url_fuente": link,
            "verificados": 1,
        })
    return filas


# ------------------------------------------------------------------- main
def main():
    errores = 0

    senales = [s for s in (leer_senal(*cfg) for cfg in SENALES) if s]
    if senales:
        n = sb_insert("senal", senales)
        log(f"senal: {n} fila(s) escritas")
    else:
        errores += 1
        log("senal: nada que escribir")

    noticias = []
    for medio, url in FEEDS:
        filas = leer_feed(medio, url)
        log(f"feed {medio}: {len(filas)} nota(s) de electricidad")
        noticias.extend(filas)

    if noticias:
        # dedupe por url en el propio lote
        unicas, vistos = [], set()
        for f in noticias:
            if f["url_fuente"] not in vistos:
                vistos.add(f["url_fuente"])
                unicas.append(f)
        n = sb_insert("programados", unicas, on_conflict="url_fuente")
        log(f"programados: {n} fila(s) enviadas")
    else:
        log("programados: sin notas nuevas")

    return 0 if errores == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
