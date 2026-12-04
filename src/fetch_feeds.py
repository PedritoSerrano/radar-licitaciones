"""Descarga paginada (hacia atrás) de los feeds ATOM oficiales de PLACSP, con caché en data/raw/.

- Envía siempre Accept: application/atom+xml,*/* y un User-Agent de navegador (si no, el WAF
  devuelve HTTP 200 con un HTML "Request Rejected"; se detecta y se reintenta).
- Las páginas antiguas tienen nombre inmutable (..._AAAAMMDD_HHMMSS.atom) => se cachean para siempre.
  La cabecera (página sin sello) se vuelve a pedir en cada ejecución.
- Se recorre hasta que la entrada más antigua de una página es anterior a `hasta` (margen incluido).
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path

import requests

log = logging.getLogger(__name__)

BASE = "https://contrataciondelsectorpublico.gob.es/sindicacion"
FEEDS = {
    "placsp": f"{BASE}/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom",
    "agregadas": f"{BASE}/sindicacion_1044/PlataformasAgregadasSinMenores.atom",
}
HEADERS = {
    "Accept": "application/atom+xml,*/*",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9",
}
PAUSA = 1.0  # segundos entre peticiones (respeto a la infraestructura pública)

_session = requests.Session()
_session.headers.update(HEADERS)


def _rejected(content: bytes) -> bool:
    head = content[:2000].lower()
    return b"request rejected" in head or (b"<html" in head and b"<feed" not in head)


def get(url: str, retries: int = 6, timeout: int = 120, accept: str | None = None) -> bytes:
    """GET con reintentos y detección del rechazo del WAF."""
    # Los enlaces 'next' apuntan a contrataciondelestado.es: normalizamos al dominio actual.
    url = url.replace("https://contrataciondelestado.es/", "https://contrataciondelsectorpublico.gob.es/")
    last = None
    for i in range(retries):
        try:
            h = {"Accept": accept} if accept else None
            r = _session.get(url, timeout=timeout, headers=h)
            if r.status_code == 200 and not (accept is None and _rejected(r.content)):
                return r.content
            last = f"HTTP {r.status_code} ({'WAF reject' if _rejected(r.content) else 'error'})"
            if r.status_code == 404:
                break  # no existe (p. ej. ZIP del mes en curso): no tiene sentido reintentar
        except requests.RequestException as e:  # noqa: PERF203
            last = repr(e)
        wait = 3 * (i + 1)
        log.warning("Fallo %s en %s; reintento en %ss", last, url, wait)
        time.sleep(wait)
    raise RuntimeError(f"No se pudo descargar {url}: {last}")


_NEXT = re.compile(rb'<link href="([^"]+)" rel="next"/>')
_UPD = re.compile(rb"<entry>.*?<updated>([^<]+)</updated>", re.S)


def page_info(content: bytes) -> tuple[str | None, str | None]:
    """(url siguiente, updated más antiguo de las entradas)."""
    m = _NEXT.search(content)
    nxt = m.group(1).decode().replace("&amp;", "&") if m else None
    ups = sorted(u.decode() for u in re.findall(rb"<updated>([^<]+)</updated>", content)[1:])
    return nxt, (ups[0] if ups else None)


def short_name(name: str) -> str:
    m = re.search(r"(\d{8}_\d{6}(?:_\d+)?\.atom)$", name)
    return m.group(1) if m else "head.atom"


def crawl(feed: str, hasta: str, raw_dir: Path) -> list[Path]:
    """Descarga páginas de `feed` desde la cabecera hasta cubrir la fecha `hasta` (YYYY-MM-DD)."""
    out_dir = raw_dir / feed
    out_dir.mkdir(parents=True, exist_ok=True)
    url = FEEDS[feed]
    files: list[Path] = []
    first = True
    while url:
        name = url.rsplit("/", 1)[-1]
        path = out_dir / short_name(name)
        if path.exists() and not first:
            content = path.read_bytes()
        else:
            content = get(url)
            path.write_bytes(content)
            time.sleep(PAUSA)
        first = False
        files.append(path)
        nxt, oldest = page_info(content)
        log.info("%s %s oldest=%s", feed, name, oldest)
        if oldest and oldest[:10] < hasta:
            break
        url = nxt
    return files


ZIPS = {
    "placsp": f"{BASE}/sindicacion_643/licitacionesPerfilesContratanteCompleto3_{{ym}}.zip",
    "agregadas": f"{BASE}/sindicacion_1044/PlataformasAgregadasSinMenores_{{ym}}.zip",
}
_PAGE_DATE = re.compile(r"(?:^|_)(\d{8})_\d{6}(?:_\d+)?\.atom$")


def zip_pages(zip_path: Path, desde: str, hasta: str, out_dir: Path) -> list[Path]:
    """Extrae del ZIP mensual (aunque esté incompleto: se leen las cabeceras locales en orden)
    las páginas cuyo sello de día está en [desde, hasta] (AAAAMMDD) más la página cabecera."""
    import struct
    import zlib

    out_dir.mkdir(parents=True, exist_ok=True)
    data = zip_path.read_bytes()
    out, i = [], 0
    while True:
        j = data.find(b"PK\x03\x04", i)
        if j < 0 or j + 30 > len(data):
            break
        method = struct.unpack("<H", data[j + 8:j + 10])[0]
        cs = struct.unpack("<I", data[j + 18:j + 22])[0]
        nl, el = struct.unpack("<HH", data[j + 26:j + 30])
        name = data[j + 30:j + 30 + nl].decode("latin1")
        start = j + 30 + nl + el
        if start + cs > len(data):
            break  # ZIP truncado: paramos en la última página completa
        m = _PAGE_DATE.search(name)
        es_cabecera = not m and name.endswith(".atom")
        if es_cabecera or (m and desde <= m.group(1) <= hasta):
            raw = data[start:start + cs]
            content = zlib.decompress(raw, -15) if method == 8 else raw
            p = out_dir / (f"head_{zip_path.stem}.atom" if es_cabecera else short_name(name))  # nombre corto: límite de 260 caracteres de ruta en Windows
            p.write_bytes(content)
            out.append(p)
        i = start + cs
    return out


def download_zip(feed: str, ym: str, raw_dir: Path) -> Path | None:
    p = raw_dir / "zips" / f"{feed}_{ym}.zip"
    # El ZIP del mes en curso crece cada día: la copia en caché caduca a las 12 h.
    en_curso = ym == datetime.now().strftime("%Y%m")
    caducado = en_curso and p.exists() and (time.time() - p.stat().st_mtime) > 12 * 3600
    if p.exists() and p.stat().st_size > 0 and not caducado:
        try:
            import zipfile

            zipfile.ZipFile(p)  # completo
            return p
        except Exception:  # noqa: BLE001
            pass
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        content = get(ZIPS[feed].format(ym=ym), timeout=3600, accept="application/zip,*/*")
    except RuntimeError:
        return None
    if not content.startswith(b"PK"):
        return None
    p.write_bytes(content)
    return p


def run(fecha: str, raw_dir: Path, margen_dias: int = 1, dias_despues: int = 15,
        usar_zip: bool | None = None) -> dict[str, list[Path]]:
    """Obtiene las páginas que cubren [fecha - margen, fecha + dias_despues].

    Se toman también días posteriores para quedarnos con la versión más reciente de cada
    expediente publicado ese día (rectificaciones, cambios de plazo...).

    1) Si existe el ZIP mensual (meses cerrados), se extraen de él las páginas de esos días.
    2) Si no, se recorre el feed vivo hacia atrás con `crawl` hasta cubrir la fecha.

    Por defecto (usar_zip=None) se elige solo: para fechas de los últimos 7 días (ejecución diaria)
    el feed vivo es más barato (unas decenas de páginas) que bajar el ZIP del mes en curso.
    """
    if usar_zip is None:
        usar_zip = (datetime.now() - datetime.strptime(fecha, "%Y-%m-%d")).days > 7
    o = datetime.strptime(fecha, "%Y-%m-%d").toordinal()
    desde = datetime.fromordinal(o - margen_dias)
    hasta = min(datetime.fromordinal(o + dias_despues), datetime.now())
    res = {}
    for feed in FEEDS:
        files: list[Path] = []
        if usar_zip:
            for ym in sorted({desde.strftime("%Y%m"), hasta.strftime("%Y%m")}):
                z = download_zip(feed, ym, raw_dir)
                if z:
                    files += zip_pages(z, desde.strftime("%Y%m%d"), hasta.strftime("%Y%m%d"), raw_dir / feed)
        # Si el ZIP no cubre el último día (mes en curso), se completa con el feed vivo.
        dias = [m.group(1) for f in files if (m := _PAGE_DATE.search(f.name))]
        # El ZIP de un mes cerrado cubre todo el mes; si el rango llega al mes siguiente y
        # aún no hay ZIP de ese mes, se completa con el feed vivo.
        if not files:
            files += crawl(feed, desde.strftime("%Y-%m-%d"), raw_dir)
        res[feed] = sorted(set(files))
    return res


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    run(sys.argv[1] if len(sys.argv) > 1 else "2026-11-24", Path("data/raw"))
