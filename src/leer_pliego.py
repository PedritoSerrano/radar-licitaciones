"""Herramienta de lectura asistida: imprime los datos del feed y los pasajes relevantes de los pliegos
(con marca de documento y página) para que el modelo redacte la extracción.

Uso: python src/leer_pliego.py <expediente> [patron_extra] [--max N]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from download_docs import slug  # noqa: E402

PATRONES = {
    "objeto": r"objeto del contrato|objecte del contracte|1\.\s*objeto",
    "presupuesto": r"presupuesto base de licitaci|pressupost base|valor estimado|valor estimat",
    "duracion": r"plazo de ejecuci|duraci[oó]n del contrato|durada del contracte|termini d.execuci",
    "prorroga": r"pr[oò]rroga",
    "pago": r"forma de pago|r[eé]gimen de pago|abono del precio|pago del precio|factura|forma de pagament|pagament del preu",
    "criterios": r"criterios de adjudicaci|criteris d.adjudicaci|criterios de valoraci|criteris de valoraci",
    "formula": r"f[oó]rmula|puntuaci[oó]n m[aá]xima|P\s*=|Pi\s*=",
    "anormal": r"anormal|desproporcionad|temerari|149",
    "presentacion": r"plazo de presentaci|termini de presentaci|lugar de presentaci|presentaci[oó]n de (las )?(ofertas|proposiciones)|hora",
}


def pasajes(texto: str, rx: str, ventana: int, maxn: int) -> list[str]:
    out, last = [], -1
    for m in re.finditer(rx, texto, re.I):
        if m.start() < last:
            continue
        a, b = max(0, m.start() - 150), min(len(texto), m.start() + ventana)
        pg = texto.rfind("=== [", 0, m.start())
        marca = texto[pg:texto.find("]", pg) + 1] if pg >= 0 else ""
        out.append(f"{marca} …{texto[a:b]}")
        last = b
        if len(out) >= maxn:
            break
    return out


def main():
    exp = sys.argv[1]
    secciones = sys.argv[2].split(",") if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else list(PATRONES)
    maxn = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 3
    ventana = int(sys.argv[sys.argv.index("--ventana") + 1]) if "--ventana" in sys.argv else 700
    fecha = "2026-11-24"
    r = json.loads((ROOT / "data" / f"candidatas_{fecha}.json").read_text(encoding="utf-8"))
    d = next(x for x in r["candidatas"] if x["expediente"] == exp)
    if "feed" in secciones or len(secciones) == len(PATRONES):
        print(json.dumps({k: d.get(k) for k in ("expediente", "organo", "titulo", "importe_sin_iva", "importe_con_iva",
                                                "valor_estimado", "duracion", "prorroga_feed", "criterios", "cierre_fecha",
                                                "cierre_hora", "procedimiento", "lugar_presentacion_feed", "link")},
                         ensure_ascii=False, indent=0))
    carpeta = ROOT / "data" / "pliegos" / slug(exp)
    for p in sorted(carpeta.glob("*.txt")):
        if "GENERAL" in p.name:
            continue
        t = re.sub(r"[ \t]+", " ", p.read_text(encoding="utf-8"))
        t = re.sub(r"\n\s*\n+", "\n", t)
        print(f"\n######## {p.name}")
        for s in secciones:
            if s not in PATRONES:
                continue
            ps = pasajes(t, PATRONES[s], ventana, maxn)
            if ps:
                print(f"\n--- {s} ---")
                print("\n…\n".join(x.replace("\n", " ") for x in ps))


if __name__ == "__main__":
    main()
