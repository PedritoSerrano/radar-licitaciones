"""Contraste de cobertura con el buscador web de PLACSP.

El buscador (Licitaciones > Formulario; filtros: fecha de publicación 24-11-2026 a 24-11-2026,
CPV 72000000 y 48000000) se consultó con el navegador y su listado (expediente+título | tipo | estado |
importe | fecha de presentación | órgano) se guardó tal cual en data/raw/web_busqueda_*.txt.
Ese buscador devuelve TODO expediente con cualquier publicación ese día (adjudicaciones, rectificaciones…),
así que cada fila se resuelve contra el feed y se explica por qué está o no en la lista.
"""
from __future__ import annotations

from pathlib import Path


def cargar_web(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("|")
        if len(c) < 6:
            continue
        out.append({"exp_titulo": c[0].strip(), "tipo": c[1], "estado": c[2], "importe": c[3], "presentacion": c[4],
                    "organo": c[5]})
    return out


def _importe(s: str) -> float | None:
    try:
        return float(s.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def contrastar(web: list[dict], entries: dict[str, dict], fecha: str, seleccion: set[str]) -> list[dict]:
    """Para cada fila web: localiza el expediente en el feed (por prefijo expediente + órgano) y explica."""
    por_exp: dict[str, list[dict]] = {}
    for d in entries.values():
        if d.get("expediente"):
            por_exp.setdefault(d["expediente"].strip(), []).append(d)
    exps = sorted(por_exp, key=len, reverse=True)
    res = []
    for w in web:
        exp = next((e for e in exps if w["exp_titulo"].startswith(e + " ") or w["exp_titulo"] == e), None)
        r = {**w, "expediente": exp, "importe_num": _importe(w["importe"])}
        if not exp:
            r["resultado"] = "NO ENCONTRADO EN FEED"
        else:
            cands = por_exp[exp]
            d = next((x for x in cands if (x.get("organo") or "")[:20] in w["organo"]), cands[0])
            r["fecha_cn"] = d.get("fecha_cn")
            r["id"] = d["id"]
            if d["id"] in seleccion:
                r["resultado"] = "EN LISTA DE CANDIDATAS"
            elif d.get("fecha_cn") != fecha:
                r["resultado"] = (f"Publicada el {d.get('fecha_cn')} (el {fecha} hubo otra publicación: "
                                  f"{', '.join(a for a in d.get('fechas_aviso', []) if a.endswith(fecha)) or 'actualización'})")
            elif (d.get("importe_sin_iva") or 0) >= 70000:
                r["resultado"] = f"Publicada el {fecha} pero importe sin IVA {d.get('importe_sin_iva')} ≥ 70.000"
            else:
                r["resultado"] = "Publicada el día y < 70k: revisar"
        res.append(r)
    return res


def categoria(r: dict) -> str:
    res = r.get("resultado", "")
    if res == "EN LISTA DE CANDIDATAS":
        return "En la lista de candidatas (luego clasificada INCLUIDA/EXCLUIDA)"
    if res.startswith("NO ENCONTRADO"):
        return "NO ENCONTRADO EN FEED (hueco de cobertura)"
    if "≥ 70.000" in res:
        return "Publicada ese día pero ≥ 70.000 € sin IVA"
    if "revisar" in res:
        return "Publicada ese día y < 70k: revisar"
    if any(t in res for t in ("DOC_CAN_ADJ", "DOC_FORM", "DOC_MOD", "RENUNCIA", "DESISTIMIENTO", "DOC_CD")):
        return "No es una licitación nueva ese día (adjudicación, formalización, modificación, desistimiento…)"
    return "Licitación publicada otro día (ese día solo hubo actualización, rectificación o PIN)"


def resumen(rows: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        k = categoria(r)
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))
