"""Tests mínimos del parser CODICE con un fragmento real del feed de PLACSP (sindicación 643)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import filter as flt  # noqa: E402
from parse_codice import dedup, iter_files  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "feed_fragmento.atom"


def _entries():
    return {d["expediente"]: d for d in iter_files([FIX], "placsp")}


def test_campos_basicos():
    d = _entries()["SC 71/2026"]
    assert d["organo"] == "Alcaldia del Ayuntamiento de San Fernando"
    assert d["estado"] == "EV"
    assert d["importe_sin_iva"] == 29329.26
    assert d["importe_con_iva"] == 35488.4
    assert d["valor_estimado"] == 49859.74
    assert d["cpv"] == ["50710000"]
    assert d["tipo_contrato"] == "Servicios"
    assert d["procedimiento"] == "Abierto simplificado"
    assert d["link"].startswith("https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion&idEvl=")
    assert "&amp;" not in d["link"]
    assert d["duracion"] == "2 años"
    assert "prorrogarse" in d["prorroga_feed"]


def test_fechas_y_cierre():
    d = _entries()["SC 71/2026"]
    assert d["fecha_cn"] == "2026-10-09"
    assert (d["cierre_fecha"], d["cierre_hora"]) == ("2026-10-26", "23:59:00")


def test_documentos_y_criterios():
    d = _entries()["SC 71/2026"]
    tipos = {x["tipo"] for x in d["documentos"]}
    assert {"Legal", "Technical"} <= tipos
    assert all("GetDocumentByIdServlet" in x["uri"] and "&amp;" not in x["uri"]
               for x in d["documentos"] if x["tipo"] in ("Legal", "Technical"))
    assert d["criterios"][0]["peso"] == 100.0 and d["criterios"][0]["tipo"] == "OBJ"


def test_lotes():
    d = _entries()["2026/00088S"]
    assert [l["id"] for l in d["lotes"]] == ["1", "2", "3"]
    assert all(l["importe_sin_iva"] is not None for l in d["lotes"])


def test_dedup_y_filtros():
    es = list(iter_files([FIX, FIX], "placsp"))
    last, first, n = dedup(es)
    assert n == 4 and len(last) == 2
    d = _entries()["SC 71/2026"]
    assert flt.es_del_dia(d, "2026-10-09") == "principal"
    assert flt.es_del_dia(d, "2026-11-24") is None
    assert flt.importe(d)["importe_ok"] is True
    t = flt.tematica({"titulo": "Desarrollo de la nueva sede electrónica y app móvil", "cpv": ["72413000"], "lotes": []})
    assert t["tematica"] and "72413000" in t["cpv_hit"] and "sede electronica" in t["kw_hit"]
    assert not flt.tematica({"titulo": "Limpieza de colegios", "cpv": ["90910000"], "lotes": []})["tematica"]
