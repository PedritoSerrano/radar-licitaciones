"""Clasificación final (decisiones razonadas) y descarga de pliegos a data/pliegos/<expediente>/."""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path

from fetch_feeds import get

log = logging.getLogger(__name__)


def slug(expediente: str, n: int = 24) -> str:
    # corto a propósito: la ruta completa no puede pasar de 260 caracteres en Windows
    return re.sub(r"[^A-Za-z0-9._-]+", "_", expediente).strip("_")[:n]


def aplicar_decisiones(res: dict, path: Path, fecha: str | None = None) -> dict:
    """Aplica config/decisiones.json: {id_entry: {"clasificacion": "INCLUIDA|EXCLUIDA", "motivo": ..., "evidencia": ...}}.

    Toda candidata debe tener decisión: si falta, se marca INCLUIDA provisionalmente (a quien corrige le
    penaliza más una ausencia) y se avisa en el log para que se revise.
    """
    dec = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    inc, exc = [], []
    for d in res["candidatas"]:
        k = d["id"]
        x = dec.get(k) or dec.get(d["expediente"])
        if not x:
            log.warning("Sin decisión para %s (%s): se incluye por defecto", d["expediente"],
                        " ".join((d.get("titulo") or "").split())[:100])
            alertas = []
            if fecha and d.get("fecha_cn") and d["fecha_cn"] < fecha:
                alertas.append(f"primer anuncio (DOC_CN) del {d['fecha_cn']}: posible actualización, no publicación nueva")
            if fecha and (d.get("cierre_fecha") or "9999") < fecha:
                alertas.append(f"plazo del feed ({d['cierre_fecha']}) ya vencido")
            if not d.get("importe_sin_iva"):
                alertas.append("importe sin IVA 0 o ausente en el feed")
            x = {"clasificacion": "INCLUIDA", "motivo": "Sin revisar (inclusión por defecto)"
                 + (". Revisar: " + "; ".join(alertas) if alertas else ""), "evidencia": ""}
        d["clasificacion"], d["motivo"], d["evidencia"] = x["clasificacion"], x.get("motivo", ""), x.get("evidencia", "")
        for extra in ("documentos_extra", "fuente_web", "notas"):
            if extra in x:
                d[extra] = x[extra]
        (inc if x["clasificacion"] == "INCLUIDA" else exc).append(d)
    for d in res.get("sobre_umbral", []):
        d["clasificacion"] = "EXCLUIDA"
        d["motivo"] = "Importe >= 70.000 € sin IVA" + (" (cambia con otro criterio: %s)" % d["criterio_cambia"] if d.get("criterio_cambia") else "")
        d["evidencia"] = f"Presupuesto base sin IVA en feed: {d.get('importe_sin_iva')}"
    return {"incluidas": inc, "excluidas": exc, "sobre_umbral": res.get("sobre_umbral", [])}


def _ext(content: bytes, nombre: str | None) -> str:
    if content[:4] == b"%PDF":
        return ".pdf"
    if content[:2] == b"PK":
        return ".zip" if not (nombre or "").lower().endswith((".docx", ".xlsx", ".odt")) else Path(nombre).suffix
    if content[:4] == b"\xd0\xcf\x11\xe0":
        return ".doc"
    if b"<html" in content[:500].lower():
        return ".html"
    return Path(nombre or "x.bin").suffix or ".bin"


def descargar(d: dict, base: Path, pausa: float = 1.0) -> list[dict]:
    """Descarga todos los documentos del feed (+ documentos_extra localizados en la ficha web)."""
    out_dir = base / slug(d["expediente"])
    out_dir.mkdir(parents=True, exist_ok=True)
    docs = list(d.get("documentos", [])) + list(d.get("documentos_extra", []))
    manifest = []
    for i, doc in enumerate(docs):
        if not doc.get("uri"):
            continue
        tipo = {"Legal": "PCAP", "Technical": "PPT", "Additional": "ANEXO", "General": "GENERAL"}.get(doc["tipo"], doc["tipo"])
        stem = re.sub(r"\.(pdf|docx?|zip|odt|xlsx?)$", "", doc.get("nombre") or "doc", flags=re.I)
        base_name = f"{i:02d}_{tipo}_{slug(stem, 14)}"  # nombres cortos: límite de ruta en Windows
        existing = [p for p in out_dir.glob(base_name + ".*") if p.suffix not in (".txt", ".json")]
        if existing:
            path = existing[0]
        else:
            try:
                # Los documentos 'General' (docAccCmpnt: anuncios en HTML/XML) suelen devolver HTTP 500 y no son
                # pliegos: un solo intento para no castigar al servidor ni alargar la ejecución.
                content = get(doc["uri"], accept="application/pdf,*/*", timeout=180,
                              retries=1 if doc["tipo"] == "General" else 4)
            except RuntimeError as e:
                log.error("No se pudo descargar %s: %s", doc["uri"], e)
                manifest.append({**doc, "fichero": None, "error": str(e)})
                continue
            path = out_dir / (base_name + _ext(content, doc.get("nombre")))
            path.write_bytes(content)
            time.sleep(pausa)
        manifest.append({**doc, "fichero": path.name, "tipo_doc": tipo})
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    d["pliegos"] = manifest
    return manifest
