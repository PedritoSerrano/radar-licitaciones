"""Extracción de texto de pliegos (PyMuPDF, con marcado de escaneados) y de los 4 bloques.

Los 4 bloques los extrae un LLM leyendo el texto con el prompt de prompts/extraccion_pliego.md.
La salida se valida con el modelo pydantic `Extraccion`. Flujo:
  - si existe data/extraccion/<exp>.json (extracción ya hecha y revisada) se carga y valida;
  - si no, y hay ANTHROPIC_API_KEY, se llama al modelo;
  - si no, se devuelve una extracción "pendiente de extracción" con los datos del feed.
"""
from __future__ import annotations

import json
import logging
import os
import re
import zipfile
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

from download_docs import slug

log = logging.getLogger(__name__)
NC = "No consta en pliegos"


# ----------------------------------------------------------------------------- modelo
class Cita(BaseModel):
    documento: str = Field(description="Nombre del fichero (PCAP, PPT, anexo, ficha web...)")
    pagina: Optional[str] = Field(None, description="Página(s) o cláusula/apartado")


class Criterio(BaseModel):
    criterio: str
    puntos: Optional[float] = None
    como_se_calcula: str
    tipo: Literal["automático", "juicio de valor"]
    cita: Optional[Cita] = None


class QuePiden(BaseModel):
    resumen: str = Field(description="Objeto y trabajos en 3-4 líneas")
    citas: list[Cita] = []


class CuantoPagan(BaseModel):
    importe_sin_iva: Optional[float] = None
    importe_con_iva: Optional[float] = None
    valor_estimado: Optional[float] = None
    duracion: str = NC
    prorrogas: str = NC
    forma_pago: str = NC
    lotes: Optional[str] = None
    discrepancias_feed: Optional[str] = None
    citas: list[Cita] = []


class Baremo(BaseModel):
    criterios: list[Criterio] = []
    formula_precio: str = NC
    variables_formula: Optional[str] = None
    anormalidad: str = NC
    cruce_feed: Optional[str] = Field(None, description="Comparación con AwardingCriteria del feed")
    citas: list[Cita] = []


class Cierre(BaseModel):
    fecha: Optional[str] = None  # AAAA-MM-DD
    hora: Optional[str] = None  # HH:MM
    lugar: str = NC
    cruce_feed: Optional[str] = None
    citas: list[Cita] = []


class Encaje(BaseModel):
    """Fase 2: requisitos de acceso y encaje con Impulsax (agencia pequeña de desarrollo web y digitalización)."""
    solvencia_economica: str = Field(NC, description="Volumen de negocio u otro medio exigido, con importe")
    solvencia_tecnica: str = Field(NC, description="Trabajos similares, importes, certificados, habilitaciones")
    clasificacion: str = Field(NC, description="Si se exige o admite clasificación empresarial")
    equipo_requerido: str = Field(NC, description="Perfiles mínimos, titulación y años de experiencia")
    subcontratacion_lotes: str = Field(NC, description="Límites de subcontratación y división en lotes")
    encaje_impulsax: Literal["Alto", "Medio", "Bajo"]
    motivo_encaje: str
    citas: list[Cita] = []


class Extraccion(BaseModel):
    expediente: str
    estado_extraccion: Literal["completa", "parcial", "pendiente de extracción"] = "completa"
    que_piden: QuePiden
    cuanto_pagan: CuantoPagan
    baremo: Baremo
    cierre: Cierre
    encaje: Optional[Encaje] = None
    notas: Optional[str] = None


# ----------------------------------------------------------------------------- texto
def _pdf_text(path: Path) -> tuple[str, bool]:
    import pymupdf

    doc = pymupdf.open(path)
    parts, chars = [], 0
    for i, page in enumerate(doc, 1):
        t = page.get_text()
        chars += len(t.strip())
        parts.append(f"\n\n=== [{path.name} | página {i}] ===\n{t}")
    escaneado = doc.page_count > 0 and chars / doc.page_count < 80
    return "".join(parts), escaneado


def extraer_texto(d: dict, base: Path) -> list[dict]:
    """Extrae el texto de cada PDF (y de PDFs dentro de ZIP) a <fichero>.txt. Marca escaneados."""
    out_dir = base / slug(d["expediente"])
    info = []
    for p in sorted(out_dir.glob("*")):
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.lower().endswith(".pdf"):
                        target = out_dir / f"{p.stem}__{slug(Path(n).name)}"
                        if not target.exists():
                            target.write_bytes(z.read(n))
    for p in sorted(out_dir.glob("*.pdf")):
        txt = p.with_suffix(".txt")
        if not txt.exists():
            try:
                t, esc = _pdf_text(p)
            except Exception as e:  # noqa: BLE001
                t, esc = f"ERROR extrayendo texto: {e}", False
            if esc:
                t = "[ESCANEADO: texto insuficiente, requiere OCR]\n" + t
            txt.write_text(t, encoding="utf-8")
        head = txt.read_text(encoding="utf-8")[:60]
        info.append({"pdf": p.name, "txt": txt.name, "escaneado": head.startswith("[ESCANEADO")})
    d["textos"] = info
    return info


# ----------------------------------------------------------------------------- 4 bloques
PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "extraccion_pliego.md"
_KEYS = re.compile(r"objeto|presupuesto|valor estimado|duraci|plazo de ejecuci|pr[oó]rroga|forma de pago|abono|factura|"
                   r"criterio|puntuaci|f[oó]rmula|anormal|desproporcionad|temeraria|149|presentaci[oó]n de (las )?ofertas|"
                   r"plazo de presentaci", re.I)


def _contexto(d: dict, base: Path, max_chars: int = 180_000) -> str:
    out_dir = base / slug(d["expediente"])
    txts = sorted(out_dir.glob("*.txt"), key=lambda p: ("PCAP" not in p.name, "PPT" not in p.name, p.name))
    s = "".join(p.read_text(encoding="utf-8") for p in txts)
    return s[:max_chars]


def _desde_feed(d: dict, estado: str) -> Extraccion:
    crit = [Criterio(criterio=c["descripcion"] or "(sin descripción)", puntos=c["peso"],
                     como_se_calcula="Según feed (detalle pendiente de extracción del pliego)",
                     tipo="automático" if c["tipo"] == "OBJ" else "juicio de valor") for c in d.get("criterios", [])]
    return Extraccion(
        expediente=d["expediente"], estado_extraccion=estado,
        que_piden=QuePiden(resumen=d.get("descripcion") or d.get("titulo") or NC),
        cuanto_pagan=CuantoPagan(importe_sin_iva=d.get("importe_sin_iva"), importe_con_iva=d.get("importe_con_iva"),
                                 valor_estimado=d.get("valor_estimado"), duracion=d.get("duracion") or NC,
                                 prorrogas=d.get("prorroga_feed") or NC),
        baremo=Baremo(criterios=crit),
        cierre=Cierre(fecha=d.get("cierre_fecha"), hora=(d.get("cierre_hora") or "")[:5] or None,
                      lugar=d.get("lugar_presentacion_feed") or NC),
        notas="Datos del feed CODICE; pendiente de leer los pliegos.",
    )


def _llm(d: dict, base: Path) -> Extraccion | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic
    except ImportError:
        log.warning("anthropic no instalado")
        return None
    feed = {k: d.get(k) for k in ("expediente", "titulo", "organo", "importe_sin_iva", "importe_con_iva", "valor_estimado",
                                  "duracion", "prorroga_feed", "criterios", "cierre_fecha", "cierre_hora", "lotes")}
    msg = PROMPT.read_text(encoding="utf-8").replace("{{FEED_JSON}}", json.dumps(feed, ensure_ascii=False)) \
        .replace("{{TEXTO_PLIEGOS}}", _contexto(d, base)).replace("{{SCHEMA}}", json.dumps(Extraccion.model_json_schema()))
    client = anthropic.Anthropic(api_key=key)
    r = client.messages.create(model=os.environ.get("LLM_MODEL") or "claude-sonnet-5-5", max_tokens=8000,
                               messages=[{"role": "user", "content": msg}])
    txt = r.content[0].text
    m = re.search(r"\{.*\}", txt, re.S)
    return Extraccion.model_validate_json(m.group(0)) if m else None


def cargar_o_extraer(d: dict, out: Path, base_pliegos: Path | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{slug(d['expediente'])}.json"
    meta = out / f"{slug(d['expediente'])}.meta.json"  # id/updated de la versión del feed ya extraída
    if p.exists():
        previa = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
        cambio = previa is not None and previa.get("updated") != d.get("updated")
        if not (cambio and os.environ.get("ANTHROPIC_API_KEY")):
            return Extraccion.model_validate_json(p.read_text(encoding="utf-8")).model_dump()
        log.info("%s cambió en el feed (%s -> %s): se vuelve a extraer", d["expediente"], previa.get("updated"),
                 d.get("updated"))
    ex = None
    if base_pliegos is not None and d.get("textos"):
        try:
            ex = _llm(d, base_pliegos)
        except Exception as e:  # noqa: BLE001
            log.error("LLM falló para %s: %s", d["expediente"], e)
    if ex is None:
        ex = _desde_feed(d, "pendiente de extracción")
    else:
        p.write_text(ex.model_dump_json(indent=1), encoding="utf-8")
        meta.write_text(json.dumps({"id": d.get("id"), "updated": d.get("updated")}), encoding="utf-8")
    return ex.model_dump()


def pasajes(path_txt: Path, ventana: int = 700) -> str:
    """Ayuda para la lectura: devuelve pasajes alrededor de palabras clave con su marca de página."""
    t = path_txt.read_text(encoding="utf-8")
    out, last = [], -1
    for m in _KEYS.finditer(t):
        if m.start() < last:
            continue
        a, b = max(0, m.start() - 200), min(len(t), m.start() + ventana)
        pg = t.rfind("=== [", 0, a)
        out.append(t[pg:t.find("]", pg) + 1] + " …" + t[a:b])
        last = b
    return "\n---\n".join(out)
