"""Exportación a Excel (openpyxl) y Markdown."""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

NC = "No consta en pliegos"
HFILL = PatternFill("solid", fgColor="1F3864")
HFONT = Font(bold=True, color="FFFFFF")
EMBUDO = {
    "entradas_descargadas": "Entradas descargadas (todas las versiones, ambos feeds)",
    "unicas": "Licitaciones únicas (deduplicado por id)",
    "publicadas_dia": "Publicadas ese día (primer DOC_CN en perfil)",
    "casos_limite_dia": "Casos límite de fecha (DOC_CN repetido o solo PIN) revisados",
    "tematicas": "Temática web/software/IA (CPV 72/48 o palabras clave)",
    "bajo_70k": "Con importe sin IVA < 70.000 € (candidatas revisadas)",
    "finales": "INCLUIDAS tras revisión manual con evidencia",
}


def _eur(x) -> str:
    if x is None:
        return "—"
    return f"{x:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _pts(x) -> str:
    if x is None:
        return "—"
    return str(int(x)) if float(x).is_integer() else str(x).replace(".", ",")


def _cit(citas) -> str:
    return "; ".join(f"{c['documento']}" + (f" p. {c['pagina']}" if c.get("pagina") else "") for c in (citas or []))


def _sheet(wb, title, headers, rows, widths=None, link_col=None):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.font, c.fill = HFONT, HFILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    if link_col is not None:
        for row in ws.iter_rows(min_row=2):
            c = row[link_col]
            if c.value and str(c.value).startswith("http"):
                c.hyperlink = c.value
                c.style = "Hyperlink"
                c.alignment = Alignment(wrap_text=False, vertical="top")
    for i, h in enumerate(headers, 1):
        w = (widths or {}).get(h) or min(60, max(12, len(h) + 2))
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


ENC_FILL = {"Alto": PatternFill("solid", fgColor="C6EFCE"), "Medio": PatternFill("solid", fgColor="FFEB9C"),
            "Bajo": PatternFill("solid", fgColor="FFC7CE")}


def _enc_cols(e: dict) -> list:
    en = e.get("encaje")
    if not en:
        return [NC, NC, NC, "pendiente de extracción", "", ""]
    return [en["solvencia_economica"], en["solvencia_tecnica"], en["equipo_requerido"], en["encaje_impulsax"],
            en["motivo_encaje"], _cit(en.get("citas"))]


def _cierre(e, d):
    c = e["cierre"]
    f = c.get("fecha") or d.get("cierre_fecha")
    h = c.get("hora") or (d.get("cierre_hora") or "")[:5]
    return f"{f or '—'} {h or ''}".strip()


def _xlsx_determinista(path: Path, fecha: str) -> None:
    """openpyxl graba la hora actual (docProps/core.xml y fechas del zip). Se fijan a la fecha de publicación
    para que el mismo resultado produzca los mismos bytes: el workflow diario solo hace commit si algo cambió."""
    import re
    import zipfile

    fijo = f"{fecha}T00:00:00Z"
    with zipfile.ZipFile(path) as z:
        items = [(i.filename, z.read(i.filename)) for i in z.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in items:
            if nombre == "docProps/core.xml":
                datos = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*", lambda m: m.group(1) + fijo.encode(), datos)
            info = zipfile.ZipInfo(nombre, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, datos)


def exportar(fecha: str, res: dict, finales: dict, out: Path, meta: dict | None = None) -> None:
    meta = meta or {}
    out.mkdir(parents=True, exist_ok=True)
    inc = sorted(finales["incluidas"], key=lambda d: (d.get("importe_sin_iva") or 0), reverse=True)
    emb = res["embudo"]

    # ------------------------------------------------------------------ Excel
    wb = Workbook()
    wb.remove(wb.active)
    H = ["Expediente", "Órgano de contratación", "Título", "Enlace", "CPV", "Procedimiento", "Tipo contrato",
         "Importe sin IVA (€)", "Importe con IVA (€)", "Valor estimado (€)", "Duración", "Prórrogas", "Forma de pago",
         "Cierre (fecha y hora)", "Lugar de presentación", "Fuente", "Provincia", "Clasificación", "Motivo inclusión",
         "Estado extracción", "Notas importe/lotes", "solvencia_economica", "solvencia_tecnica", "equipo_requerido",
         "encaje_impulsax", "motivo_encaje", "Cita encaje"]
    rows = []
    for d in inc:
        e = d["extraccion"]
        cp = e["cuanto_pagan"]
        rows.append([d["expediente"], d["organo"], d["titulo"], d["link"], ", ".join(d["cpv"]), d["procedimiento"],
                     d["tipo_contrato"], cp.get("importe_sin_iva") or d.get("importe_sin_iva"),
                     cp.get("importe_con_iva") or d.get("importe_con_iva"), cp.get("valor_estimado") or d.get("valor_estimado"),
                     cp["duracion"], cp["prorrogas"], cp["forma_pago"], _cierre(e, d), e["cierre"]["lugar"],
                     "PLACSP" if d["fuente"] == "placsp" else "Autonómica (agregada en PLACSP)", d.get("provincia"),
                     d["clasificacion"], d.get("motivo"), e["estado_extraccion"],
                     "; ".join(filter(None, [("Con otro criterio de importe cambiaría: " + ", ".join(d["criterio_cambia"]))
                                             if d.get("criterio_cambia") else "", cp.get("lotes") or "",
                                             cp.get("discrepancias_feed") or ""]))] + _enc_cols(e))
    ws = _sheet(wb, "Resumen", H, rows, {"Título": 60, "Órgano de contratación": 35, "Enlace": 30, "Forma de pago": 40,
                                         "Prórrogas": 30, "Lugar de presentación": 35, "Motivo inclusión": 45,
                                         "Notas importe/lotes": 40, "Duración": 20, "solvencia_economica": 45,
                                         "solvencia_tecnica": 50, "equipo_requerido": 50, "encaje_impulsax": 16,
                                         "motivo_encaje": 60, "Cita encaje": 40}, link_col=3)
    for row in ws.iter_rows(min_row=2, min_col=8, max_col=10):
        for c in row:
            c.number_format = '#,##0.00 "€"'

    brow = []
    for d in inc:
        b = d["extraccion"]["baremo"]
        for c in b["criterios"]:
            brow.append([d["expediente"], c["criterio"], c["puntos"], c["como_se_calcula"], c["tipo"],
                         _cit([c["cita"]] if c.get("cita") else b.get("citas"))])
        brow.append([d["expediente"], "Fórmula del precio", None, b["formula_precio"] +
                     (f" — Variables: {b['variables_formula']}" if b.get("variables_formula") else ""), "automático", _cit(b.get("citas"))])
        brow.append([d["expediente"], "Ofertas anormalmente bajas (baja temeraria)", None, b["anormalidad"], "—", _cit(b.get("citas"))])
        if b.get("cruce_feed"):
            brow.append([d["expediente"], "Cruce con AwardingCriteria del feed", None, b["cruce_feed"], "—", "Feed CODICE"])
    _sheet(wb, "Baremos", ["Expediente", "Criterio", "Puntos", "Cómo se calcula", "Tipo", "Fuente"], brow,
           {"Criterio": 45, "Cómo se calcula": 90, "Fuente": 35})

    drow = []
    for d in inc:
        e = d["extraccion"]
        cp = e["cuanto_pagan"]
        drow.append([d["expediente"], "Qué piden", e["que_piden"]["resumen"], _cit(e["que_piden"]["citas"])])
        drow.append([d["expediente"], "Cuánto pagan",
                     f"Sin IVA: {_eur(cp.get('importe_sin_iva'))} | Con IVA: {_eur(cp.get('importe_con_iva'))} | "
                     f"Valor estimado: {_eur(cp.get('valor_estimado'))} | Duración: {cp['duracion']} | Prórrogas: {cp['prorrogas']} | "
                     f"Forma de pago: {cp['forma_pago']}" + (f" | Lotes: {cp['lotes']}" if cp.get("lotes") else "")
                     + (f" | Discrepancias con feed: {cp['discrepancias_feed']}" if cp.get("discrepancias_feed") else ""),
                     _cit(cp["citas"])])
        b = e["baremo"]
        drow.append([d["expediente"], "Baremo",
                     " | ".join(f"{c['criterio']}: {c['puntos']} pts ({c['tipo']})" for c in b["criterios"])
                     + f" || Fórmula precio: {b['formula_precio']} || Anormalidad: {b['anormalidad']}"
                     + (f" || Cruce feed: {b['cruce_feed']}" if b.get("cruce_feed") else ""), _cit(b["citas"])])
        c = e["cierre"]
        drow.append([d["expediente"], "Cierre", f"{_cierre(e, d)} — {c['lugar']}" +
                     (f" | Cruce feed: {c['cruce_feed']}" if c.get("cruce_feed") else ""), _cit(c["citas"])])
        if e.get("notas"):
            drow.append([d["expediente"], "Notas", e["notas"], ""])
    _sheet(wb, "Detalle", ["Expediente", "Bloque", "Contenido", "Cita (documento y página)"], drow,
           {"Contenido": 120, "Cita (documento y página)": 45})

    erow = []
    for d in inc:
        en = d["extraccion"].get("encaje")
        if not en:
            erow.append([d["expediente"], d["organo"], "pendiente de extracción"] + [NC] * 5 + ["", ""])
            continue
        erow.append([d["expediente"], d["organo"], en["encaje_impulsax"], en["solvencia_economica"], en["solvencia_tecnica"],
                     en["clasificacion"], en["equipo_requerido"], en["subcontratacion_lotes"], en["motivo_encaje"],
                     _cit(en.get("citas"))])
    ws = _sheet(wb, "Encaje", ["Expediente", "Órgano", "encaje_impulsax", "solvencia_economica", "solvencia_tecnica",
                               "Clasificación", "equipo_requerido", "Subcontratación y lotes", "motivo_encaje", "Cita"], erow,
                {"Órgano": 30, "solvencia_economica": 45, "solvencia_tecnica": 55, "Clasificación": 30,
                 "equipo_requerido": 60, "Subcontratación y lotes": 40, "motivo_encaje": 70, "Cita": 45})
    for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
        for c in row:
            c.fill = ENC_FILL.get(c.value, PatternFill())
            c.font = Font(bold=True)

    xrow = []
    for d in finales["excluidas"] + finales.get("sobre_umbral", []) + meta.get("descartes_extra", []):
        xrow.append([d.get("expediente"), d.get("organo"), d.get("titulo"), d.get("link"), ", ".join(d.get("cpv") or []),
                     d.get("importe_sin_iva"), d.get("fecha_cn"), d.get("motivo"), d.get("evidencia")])
    _sheet(wb, "Descartadas", ["Expediente", "Órgano", "Título", "Enlace", "CPV", "Importe sin IVA (€)",
                               "Fecha 1er anuncio (perfil)", "Motivo", "Evidencia"], xrow,
           {"Título": 60, "Órgano": 35, "Motivo": 50, "Evidencia": 80, "Enlace": 30}, link_col=3)

    mrow = [["Embudo", EMBUDO.get(k, k), v] for k, v in emb.items()]
    mrow += [[s, k, v] for s, kv in meta.get("metodologia", {}).items() for k, v in kv.items()]
    _sheet(wb, "Metodología", ["Sección", "Concepto", "Detalle"], mrow, {"Concepto": 40, "Detalle": 120})
    if meta.get("cobertura_filas"):
        from cobertura import categoria
        crow = [[r.get("expediente") or r["exp_titulo"][:40], r["exp_titulo"], r["organo"], r["estado"], r["importe_num"],
                 r.get("fecha_cn"), categoria(r), r["resultado"]] for r in meta["cobertura_filas"]]
        ws = _sheet(wb, "Cobertura", ["Expediente", "Expediente + título (buscador web)", "Órgano", "Estado web",
                                      "Importe web (€)", "1er anuncio en feed", "Categoría", "Explicación"], crow,
                    {"Expediente + título (buscador web)": 60, "Órgano": 35, "Categoría": 45, "Explicación": 60})
        for row in ws.iter_rows(min_row=2, min_col=5, max_col=5):
            for c in row:
                c.number_format = '#,##0.00 "€"'
    wb.properties.creator = "radar-licitaciones"
    wb.save(out / f"licitaciones_{fecha}.xlsx")
    _xlsx_determinista(out / f"licitaciones_{fecha}.xlsx", fecha)

    # ------------------------------------------------------------------ Markdown
    L = [f"# Licitaciones TIC (desarrollo web, software e IA) < 70.000 € publicadas el {fecha}", ""]
    L += ["## Resumen ejecutivo", "", meta.get("resumen", ""), ""]
    L += ["### Embudo", "", "| Paso | Nº |", "|---|---:|"] + [f"| {EMBUDO.get(k, k)} | {v} |" for k, v in emb.items()] + [""]
    L += ["### Tabla general", "",
          "| # | Expediente | Órgano | Título | Sin IVA | Con IVA | Cierre | Fuente | Encaje Impulsax |",
          "|---:|---|---|---|---:|---:|---|---|---|"]
    for i, d in enumerate(inc, 1):
        e = d["extraccion"]
        cp = e["cuanto_pagan"]
        L.append(f"| {i} | [{d['expediente']}]({d['link']}) | {d['organo']} | {d['titulo'][:120]} | "
                 f"{_eur(cp.get('importe_sin_iva') or d.get('importe_sin_iva'))} | {_eur(cp.get('importe_con_iva') or d.get('importe_con_iva'))} | "
                 f"{_cierre(e, d)} | {'PLACSP' if d['fuente'] == 'placsp' else 'Autonómica'} | "
                 f"{(e.get('encaje') or {}).get('encaje_impulsax', 'pendiente')} |")
    L.append("")
    for i, d in enumerate(inc, 1):
        e = d["extraccion"]
        cp, b, c = e["cuanto_pagan"], e["baremo"], e["cierre"]
        L += [f"## {i}. {d['titulo']}", "",
              f"- **Expediente:** {d['expediente']}", f"- **Órgano de contratación:** {d['organo']} ({d.get('organo_jerarquia', '')})",
              f"- **Enlace:** {d['link']}", f"- **CPV:** {', '.join(d['cpv'])} · **Procedimiento:** {d['procedimiento']} · "
              f"**Tipo:** {d['tipo_contrato']}", f"- **Por qué entra:** {d.get('motivo', '')}",
              f"- **Estado de la extracción:** {e['estado_extraccion']}", "",
              "### Qué piden", "", e["que_piden"]["resumen"], "", f"*Fuente: {_cit(e['que_piden']['citas'])}*", "",
              "### Cuánto pagan", "",
              f"- Importe sin IVA: **{_eur(cp.get('importe_sin_iva'))}** · con IVA: **{_eur(cp.get('importe_con_iva'))}** · "
              f"valor estimado: {_eur(cp.get('valor_estimado'))}",
              f"- Duración: {cp['duracion']}", f"- Prórrogas: {cp['prorrogas']}", f"- Forma de pago: {cp['forma_pago']}"]
        if cp.get("lotes"):
            L.append(f"- Lotes: {cp['lotes']}")
        if cp.get("discrepancias_feed"):
            L.append(f"- Cruce con el feed: {cp['discrepancias_feed']}")
        L += ["", f"*Fuente: {_cit(cp['citas'])}*", "", "### Baremo", "",
              "| Criterio | Puntos | Cómo se calcula | Tipo |", "|---|---:|---|---|"]
        for cr in b["criterios"]:
            L.append(f"| {cr['criterio']} | {_pts(cr['puntos'])} | "
                     f"{cr['como_se_calcula'].replace('|', '/')} | {cr['tipo']} |")
        L += ["", f"- **Fórmula del precio:** {b['formula_precio']}"]
        if b.get("variables_formula"):
            L.append(f"  - Variables: {b['variables_formula']}")
        L.append(f"- **Ofertas anormalmente bajas:** {b['anormalidad']}")
        if b.get("cruce_feed"):
            L.append(f"- **Cruce con el feed:** {b['cruce_feed']}")
        L += ["", f"*Fuente: {_cit(b['citas'])}*", "", "### Cierre", "",
              f"- **Fecha y hora:** {_cierre(e, d)}", f"- **Dónde se presenta:** {c['lugar']}"]
        if c.get("cruce_feed"):
            L.append(f"- **Cruce con el feed:** {c['cruce_feed']}")
        L += ["", f"*Fuente: {_cit(c['citas'])}*", ""]
        en = e.get("encaje")
        if en:
            L += [f"### Encaje con Impulsax: **{en['encaje_impulsax']}**", "", en["motivo_encaje"], "",
                  f"- **Solvencia económica:** {en['solvencia_economica']}",
                  f"- **Solvencia técnica:** {en['solvencia_tecnica']}",
                  f"- **Clasificación:** {en['clasificacion']}",
                  f"- **Equipo requerido:** {en['equipo_requerido']}",
                  f"- **Subcontratación y lotes:** {en['subcontratacion_lotes']}", "",
                  f"*Fuente: {_cit(en.get('citas'))}*", ""]
        if e.get("notas"):
            L += [f"> Nota: {e['notas']}", ""]
    if meta.get("metodologia_md"):
        L += ["## Metodología", "", meta["metodologia_md"], ""]
    if meta.get("cobertura_filas"):
        from cobertura import categoria
        cnt: dict[str, int] = {}
        for r in meta["cobertura_filas"]:
            cnt[categoria(r)] = cnt.get(categoria(r), 0) + 1
        L += ["### Contraste de cobertura con el buscador web de PLACSP", "",
              "| Categoría | Filas |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])]
        L += ["", "El detalle fila a fila está en la hoja *Cobertura* del Excel.", ""]
    L += ["## Descartadas tras revisión (temática o fecha)", "", "| Expediente | Título | Motivo |", "|---|---|---|"]
    for d in finales["excluidas"]:
        L.append(f"| [{d['expediente']}]({d['link']}) | {(d['titulo'] or '')[:90].replace('|', '/')} | "
                 f"{(d.get('motivo') or '').replace('|', '/')} |")
    L += ["", f"Las {len(finales.get('sobre_umbral', []))} licitaciones temáticas de ese día con importe ≥ 70.000 € figuran "
          "en la hoja *Descartadas* del Excel.", ""]
    (out / f"licitaciones_{fecha}.md").write_text("\n".join(L), encoding="utf-8")

    # ------------------------------------------------------------------ JSON (lo consume src/export_web.py)
    campos = ("id", "expediente", "organo", "titulo", "link", "cpv", "procedimiento", "tipo_contrato", "fuente",
              "provincia", "importe_sin_iva", "importe_con_iva", "valor_estimado", "cierre_fecha", "cierre_hora",
              "clasificacion", "motivo", "evidencia", "criterio_cambia", "extraccion")
    datos = {
        "fecha": fecha, "embudo": [{"paso": EMBUDO.get(k, k), "n": v} for k, v in emb.items()],
        "resumen": meta.get("resumen", ""), "metodologia": meta.get("metodologia", {}),
        "cobertura": meta.get("cobertura_resumen", {}),
        "incluidas": [{k: d.get(k) for k in campos} for d in inc],
        "excluidas": [{k: d.get(k) for k in ("expediente", "organo", "titulo", "link", "importe_sin_iva", "motivo")}
                      for d in finales["excluidas"]],
        "sobre_umbral": len(finales.get("sobre_umbral", [])),
    }
    (out / f"licitaciones_{fecha}.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
