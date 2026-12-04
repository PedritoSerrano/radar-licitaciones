"""Pipeline completo: python run.py --fecha 2026-11-24

Etapas (cada una cachea su salida en data/):
  1. fetch     -> data/raw/<feed>/*.atom (ZIP mensual o feed vivo)
  2. parse     -> data/entries_<fecha>.json (deduplicado por <id>, versión más reciente + original)
  3. filter    -> data/candidatas_<fecha>.json (+ embudo)
  4. classify  -> aplica config/decisiones.json (INCLUIDA/EXCLUIDA con evidencia)
  5. docs      -> data/pliegos/<expediente>/ (PCAP, PPT, anexos) + texto extraído
  6. extract   -> data/extraccion/<expediente>.json (4 bloques, validados con pydantic)
  7. export    -> resultado/licitaciones_<fecha>.xlsx / .md
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

import fetch_feeds  # noqa: E402
import filter as flt  # noqa: E402
import parse_codice  # noqa: E402

DATA = ROOT / "data"
log = logging.getLogger("run")


def stage_parse(fecha: str, files: dict[str, list[Path]]) -> dict:
    allentries = []
    for feed, fs in files.items():
        allentries += list(parse_codice.iter_files(fs, feed))
    last, first, n = parse_codice.dedup(allentries)
    # Frescura: última <updated> vista en cada feed. Si no pasa del día pedido, ese feed aún no
    # cubre el día completo (retraso de la fuente) y se avisa.
    frescura = {}
    for d in last.values():
        f = d.get("fuente")
        if d.get("updated") and d["updated"] > frescura.get(f, ""):
            frescura[f] = d["updated"]
    for f in files:
        if frescura.get(f, "")[:10] <= fecha:
            log.warning("El feed %s no tiene entradas posteriores al %s (última: %s): el día puede estar incompleto",
                        f, fecha, frescura.get(f) or "ninguna")
    return {"descargadas": n, "paginas": {k: len(v) for k, v in files.items()}, "last": last, "first": first,
            "frescura": frescura}


def stage_filter(fecha: str, parsed: dict) -> dict:
    last, first = parsed["last"], parsed["first"]
    emb = {"entradas_descargadas": parsed["descargadas"], "unicas": len(last)}
    dia, limite = [], []
    for k, d in last.items():
        # la fecha de publicación se toma de la versión más reciente, pero si la original
        # tenía un DOC_CN distinto se anota.
        r = flt.es_del_dia(d, fecha) or flt.es_del_dia(first[k], fecha)
        if r == "principal":
            dia.append(d)
        elif r:
            d["_limite"] = r
            limite.append(d)
    emb["publicadas_dia"] = len(dia)
    emb["casos_limite_dia"] = len(limite)
    tem = []
    for d in dia + limite:
        d.update(flt.tematica(d))
        if d["tematica"]:
            tem.append(d)
    emb["tematicas"] = len(tem)
    cand = []
    for d in tem:
        d.update(flt.importe(d))
        if d["importe_ok"] or d["lotes_bajo_umbral"]:
            cand.append(d)
    emb["bajo_70k"] = len(cand)
    # también guardamos las temáticas por encima del umbral para la hoja de descartes
    sobre = [d for d in tem if d not in cand]
    return {"embudo": emb, "candidatas": cand, "sobre_umbral": sobre}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", required=True)
    ap.add_argument("--hasta-etapa", default="export",
                    choices=["fetch", "parse", "filter", "docs", "extract", "export"])
    ap.add_argument("--sin-zip", action="store_true")
    ap.add_argument("--sin-web", action="store_true", help="No regenerar docs/")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    fecha = a.fecha

    files = fetch_feeds.run(fecha, DATA / "raw", usar_zip=False if a.sin_zip else None)
    log.info("páginas: %s", {k: len(v) for k, v in files.items()})
    if a.hasta_etapa == "fetch":
        return
    parsed = stage_parse(fecha, files)
    if a.hasta_etapa == "parse":
        return
    res = stage_filter(fecha, parsed)
    out = DATA / f"candidatas_{fecha}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("embudo: %s", res["embudo"])
    if a.hasta_etapa == "filter":
        return

    import download_docs
    import export
    import extract_pliegos

    finales = download_docs.aplicar_decisiones(res, ROOT / "config" / "decisiones.json", fecha)
    res["embudo"]["finales"] = len(finales["incluidas"])
    for d in finales["incluidas"]:
        download_docs.descargar(d, DATA / "pliegos")
    if a.hasta_etapa == "docs":
        return
    for d in finales["incluidas"]:
        extract_pliegos.extraer_texto(d, DATA / "pliegos")
        d["extraccion"] = extract_pliegos.cargar_o_extraer(d, DATA / "extraccion", DATA / "pliegos")
    if a.hasta_etapa == "extract":
        return
    cob = stage_cobertura(fecha, parsed, res)
    export.exportar(fecha, res, finales, ROOT / "resultado", construir_meta(fecha, parsed, res, finales, cob))
    if not a.sin_web:
        import export_web
        log.info("web: %s", export_web.generar())


def stage_cobertura(fecha: str, parsed: dict, res: dict) -> dict | None:
    """Contrasta el listado guardado del buscador web de PLACSP con lo que hay en el feed."""
    import cobertura
    webs = sorted((DATA / "raw").glob(f"web_busqueda_placsp_{fecha}*.txt"))
    if not webs:
        log.warning("Sin listado del buscador web para %s: no se contrasta la cobertura", fecha)
        return None
    web = [r for p in webs for r in cobertura.cargar_web(p)]
    sel = {d["id"] for d in res["candidatas"]}
    filas = cobertura.contrastar(web, parsed["last"], fecha, sel)
    (DATA / f"cobertura_{fecha}.json").write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"fuente": [p.name for p in webs], "filas": filas, "resumen": cobertura.resumen(filas)}


def construir_meta(fecha: str, parsed: dict, res: dict, finales: dict, cob: dict | None) -> dict:
    inc = finales["incluidas"]
    tot = sum((d["extraccion"]["cuanto_pagan"].get("importe_sin_iva") or d.get("importe_sin_iva") or 0) for d in inc)
    pend = [d["expediente"] for d in inc if d["extraccion"]["estado_extraccion"] != "completa"]
    fuentes = {}
    for d in inc:
        fuentes[d["fuente"]] = fuentes.get(d["fuente"], 0) + 1
    # Primer cierre útil: se ignoran los plazos ya vencidos que trae el feed (republicaciones o datos desactualizados)
    cierres = sorted(c for c in (d["extraccion"]["cierre"].get("fecha") or d.get("cierre_fecha") for d in inc)
                     if c and c >= fecha)
    sin_rev = [d for d in inc if d.get("motivo", "").startswith("Sin revisar")]
    resumen = (f"El {fecha} se publicaron **{len(inc)} licitaciones** de desarrollo web, software o IA con presupuesto "
               f"base de licitación inferior a 70.000 € sin IVA, por un total de "
               + f"{tot:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " € sin IVA" +
               f". Por origen: {fuentes.get('placsp', 0)} de perfiles de PLACSP y {fuentes.get('agregadas', 0)} de "
               f"plataformas autonómicas agregadas. El primer cierre es el {cierres[0] if cierres else '—'}. " +
               (f"Se revisaron {res['embudo']['bajo_70k']} candidatas: {len(finales['excluidas'])} se excluyeron con "
                f"evidencia (temática o fecha real de publicación)" if not sin_rev else
                f"De {res['embudo']['bajo_70k']} candidatas, **{len(sin_rev)} están sin revisar** y se incluyen por defecto "
                f"(ejecución automática: pueden contener falsos positivos), {len(finales['excluidas'])} excluidas con evidencia") +
               f" y {len(res.get('sobre_umbral', []))} temáticas quedaron fuera por importe. " + (f"Extracción pendiente en: {', '.join(pend)}." if pend else
                                         "Los 4 bloques de todas las incluidas se extrajeron de los pliegos, con cita."))
    enc: dict[str, list[str]] = {}
    for d in inc:
        k = (d["extraccion"].get("encaje") or {}).get("encaje_impulsax", "pendiente")
        enc.setdefault(k, []).append(d["expediente"])
    resumen += " Encaje con Impulsax: " + "; ".join(
        f"{k} {len(v)} ({', '.join(v)})" for k, v in sorted(enc.items(), key=lambda kv: ["Alto", "Medio", "Bajo"].index(kv[0])
                                                              if kv[0] in ("Alto", "Medio", "Bajo") else 9)) + "."
    cob_txt = "No se contrastó (no hay listado del buscador web guardado)."
    if cob:
        cob_txt = (f"Listado del buscador web de PLACSP ({', '.join(cob['fuente'])}): {len(cob['filas'])} filas. " +
                   "; ".join(f"{k}: {v}" for k, v in cob["resumen"].items()) + ".")
    metodologia = {
        "Fuentes": {
            "Feed PLACSP (perfiles)": "Sindicación 643, licitacionesPerfilesContratanteCompleto3: ZIP mensual (y siguiente, "
                                      "parcial) + feed vivo como respaldo. Cabecera Accept: application/atom+xml y User-Agent "
                                      "de navegador (sin ello el WAF devuelve 'Request Rejected').",
            "Feed plataformas autonómicas": "Sindicación 1044, PlataformasAgregadasSinMenores (Cataluña, Euskadi, Madrid, "
                                            "Andalucía, Galicia, Navarra, La Rioja…).",
            "Contratos menores": "No se mezclan: la sindicación 1143 queda fuera y en 643/1044 se descarta el procedimiento 6.",
            "TED/DOUE": "No aplica: por debajo de 70.000 € no hay obligación de publicar en el DOUE (los umbrales armonizados "
                        "son muy superiores), salvo que el valor estimado con prórrogas supere el umbral (caso de 006_26001719, "
                        "que por eso se anuncia también en el DOUE). Todo contrato del sector público español sale en PLACSP o en su plataforma "
                        "autonómica, agregada en 1044.",
            "Caché": "data/raw/ (ZIPs y páginas .atom). Descargas secuenciales con pausa; no se repite lo ya descargado.",
        },
        "Reglas": {
            "Fecha de publicación": "Primer DOC_CN del medio 'Perfil del contratante' (si no hay, el primer DOC_CN). Un DOC_CN "
                                    "repetido ese día (las autonómicas lo reemiten al actualizar) no cuenta como publicación "
                                    "nueva; esos casos límite se revisaron uno a uno.",
            "Deduplicación": "Por <id> de entrada, con la versión de <updated> más reciente (se conserva también la primera).",
            "Temática": "CPV 72* o 48*, o palabras clave en título, descripción y lotes (castellano, catalán, gallego y "
                        "euskera). Después, revisión manual de cada candidata con evidencia: config/decisiones.json.",
            "Importe": "Presupuesto base de licitación sin IVA < 70.000 €. Si otro criterio (con IVA o valor estimado) "
                       "cambiaría el resultado, se indica en la columna de notas.",
            "Clasificación": "Solo INCLUIDA o EXCLUIDA. Ante duda razonable, se incluye.",
            "Extracción": "Texto de los PDF con PyMuPDF y marcas de página. Los 4 bloques se validan con pydantic "
                          "(src/extract_pliegos.py) según prompts/extraccion_pliego.md. Sin dato: 'No consta en pliegos'.",
            "Cruces": "Baremo frente a AwardingCriteria y cierre frente a TenderSubmissionDeadlinePeriod del feed, anotados "
                      "en cada licitación.",
        },
        "Cobertura": {"Contraste con el buscador web": cob_txt,
                      **{f"Última actualización vista en el feed {k}": v + (
                          "" if v[:10] > fecha else " (NO cubre el día completo: se reprocesará)")
                         for k, v in parsed.get("frescura", {}).items()}},
    }
    md = "\n".join(f"**{s}**\n\n" + "\n".join(f"- *{k}:* {v}" for k, v in kv.items()) + "\n" for s, kv in metodologia.items())
    return {"resumen": resumen, "metodologia": metodologia, "metodologia_md": md,
            "cobertura_filas": (cob or {}).get("filas", []), "cobertura_resumen": (cob or {}).get("resumen", {})}


if __name__ == "__main__":
    main()
