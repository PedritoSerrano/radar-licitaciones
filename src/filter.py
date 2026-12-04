"""Filtros: fecha de publicación (DOC_CN), temática (CPV + palabras clave) e importe."""
from __future__ import annotations

import re
import unicodedata

UMBRAL = 70_000.0

CPV_PREFIJOS = ("72", "48")
CPV_DESTACADOS = {"72200000", "72210000", "72212000", "72230000", "72260000", "72262000", "72413000",
                  "72415000", "72416000", "72421000", "72500000", "72600000", "48000000"}

KEYWORDS = [
    r"desarrollo", r"software", r"aplicacion(es)?", r"\bapps?\b", r"\bweb\b", r"portal(es)?\b", r"pagina web",
    r"sede electronica", r"plataforma digital", r"programacion", r"inteligencia artificial", r"\bia\b",
    r"chatbot", r"asistente virtual", r"machine learning", r"analitica de datos", r"big data", r"automatizacion",
    r"mantenimiento evolutivo", r"implantacion", r"licencias?", r"\berp\b", r"\bcrm\b", r"gestor de expedientes",
    # catalán / gallego / euskera (muchas plataformas autonómicas publican el título en su lengua)
    r"desenvolupament", r"programari", r"aplicacio\b", r"aplicacions", r"intel.?ligencia artificial", r"llicencies",
    r"lloc web", r"seu electronica", r"implantacio\b", r"automatitzacio", r"xatbot",
    r"desenvolvemento", r"intelixencia artificial", r"aplicacions informaticas", r"sede electronica",
    r"adimen artifizial", r"software", r"informatic",
    r"entorno digital", r"digitalizacion", r"digitalitzacio",
]
_KW = [(k, re.compile(k)) for k in KEYWORDS]


def norm(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def es_del_dia(d: dict, fecha: str) -> str | None:
    """'principal' si el primer DOC_CN es `fecha`; 'limite' si hay otro aviso ese día; None si no."""
    if d.get("procedimiento_cod") == "6":  # contrato menor: fuera de la lista principal
        return None
    if d.get("fecha_cn") == fecha:
        return "principal"
    if fecha in (d.get("fechas_cn") or []):
        return "limite:DOC_CN repetido (primer CN %s)" % d.get("fecha_cn")
    if not d.get("fechas_cn") and any(a.endswith(":" + fecha) and a.startswith("DOC_PIN") for a in d.get("fechas_aviso", [])):
        return "limite:solo DOC_PIN"
    return None


def tematica(d: dict) -> dict:
    cpv_hit = [c for c in d.get("cpv", []) if c.startswith(CPV_PREFIJOS)]
    texto = " | ".join(filter(None, [d.get("titulo"), d.get("descripcion")] + [l.get("titulo") for l in d.get("lotes", [])]))
    t = norm(texto)
    kw_hit = [k.replace("\\b", "") for k, rx in _KW if rx.search(t)]
    return {"cpv_hit": cpv_hit, "kw_hit": kw_hit, "tematica": bool(cpv_hit or kw_hit)}


def importe(d: dict) -> dict:
    """Criterio principal: presupuesto base sin IVA < 70.000 €. Marca si otro criterio cambia el resultado."""
    sin, con, ve = d.get("importe_sin_iva"), d.get("importe_con_iva"), d.get("valor_estimado")
    ok = sin is not None and sin < UMBRAL
    alt = {"con_iva": con is not None and con < UMBRAL, "valor_estimado": ve is not None and ve < UMBRAL}
    cambia = [k for k, v in alt.items() if v != ok and (d.get("importe_con_iva" if k == "con_iva" else k) is not None)]
    lotes_ok = [l["id"] for l in d.get("lotes", []) if (l.get("importe_sin_iva") or 1e12) < UMBRAL]
    return {"importe_ok": ok, "criterio_cambia": cambia, "lotes_bajo_umbral": lotes_ok}
