"""Parser de entradas ATOM/CODICE de PLACSP a diccionarios planos."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Iterable, Iterator

from lxml import etree

NS = {
    "a": "http://www.w3.org/2005/Atom",
    "cbc": "urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:dgpe:names:draft:codice:schema:xsd:CommonAggregateComponents-2",
    "cac-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonAggregateComponents-2",
    "cbc-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonBasicComponents-2",
}

TIPO_CONTRATO = {"1": "Suministros", "2": "Servicios", "3": "Obras", "21": "Gestión de servicios públicos",
                 "22": "Concesión de servicios", "31": "Concesión de obras públicas", "32": "Concesión de obras",
                 "40": "Colaboración público-privada", "7": "Administrativo especial", "8": "Privado", "50": "Patrimonial",
                 "999": "Otros"}
PROCEDIMIENTO = {"1": "Abierto", "2": "Restringido", "3": "Negociado sin publicidad", "4": "Negociado con publicidad",
                 "5": "Diálogo competitivo", "6": "Contrato menor", "7": "Derivado de acuerdo marco",
                 "8": "Concurso de proyectos", "9": "Abierto simplificado", "10": "Asociación para la innovación",
                 "11": "Derivado de asociación para la innovación", "12": "Basado en sistema dinámico de adquisición",
                 "13": "Licitación con negociación", "100": "Normas internas", "999": "Otros"}


def _t(node, path: str) -> str | None:
    if node is None:
        return None
    r = node.find(path, NS)
    if r is None or r.text is None:
        return None
    return r.text.strip()


def _f(node, path: str) -> float | None:
    v = _t(node, path)
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def _docs(cfs, tag: str) -> list[dict]:
    out = []
    for d in cfs.findall(f"cac:{tag}", NS):
        uri = _t(d, "cac:Attachment/cac:ExternalReference/cbc:URI")
        out.append({
            "tipo": tag.replace("DocumentReference", ""),
            "nombre": _t(d, "cbc:ID") or _t(d, "cac:Attachment/cac:ExternalReference/cbc:FileName"),
            "uri": html.unescape(uri) if uri else None,
        })
    return out


def _criterios(node) -> list[dict]:
    out = []
    if node is None:
        return out
    for c in node.findall("cac:TenderingTerms/cac:AwardingTerms/cac:AwardingCriteria", NS):
        out.append({
            "descripcion": _t(c, "cbc:Description"),
            "tipo": _t(c, "cbc:AwardingCriteriaTypeCode"),  # OBJ / SUBJ
            "subtipo": _t(c, "cbc:AwardingCriteriaSubTypeCode"),
            "peso": _f(c, "cbc:WeightNumeric"),
            "nota": _t(c, "cbc:Note"),
        })
    return out


def _budget(pp) -> dict:
    return {
        "importe_sin_iva": _f(pp, "cac:BudgetAmount/cbc:TaxExclusiveAmount"),
        "importe_con_iva": _f(pp, "cac:BudgetAmount/cbc:TotalAmount"),
        "valor_estimado": _f(pp, "cac:BudgetAmount/cbc:EstimatedOverallContractAmount"),
    }


def _duracion(pp) -> str | None:
    if pp is None:
        return None
    d = pp.find("cac:PlannedPeriod/cbc:DurationMeasure", NS)
    if d is not None and d.text:
        u = {"ANN": "años", "MON": "meses", "DAY": "días", "WEE": "semanas"}.get(d.get("unitCode"), d.get("unitCode"))
        return f"{d.text.strip()} {u}"
    s, e = _t(pp, "cac:PlannedPeriod/cbc:StartDate"), _t(pp, "cac:PlannedPeriod/cbc:EndDate")
    if s or e:
        return f"{s or '?'} a {e or '?'}"
    return None


def parse_entry(e, fuente: str = "") -> dict:
    cfs = e.find("cac-place-ext:ContractFolderStatus", NS)
    lcp = cfs.find("cac-place-ext:LocatedContractingParty", NS) if cfs is not None else None
    pp = cfs.find("cac:ProcurementProject", NS) if cfs is not None else None
    tp = cfs.find("cac:TenderingProcess", NS) if cfs is not None else None
    link = e.find("a:link", NS)

    jer = []
    p = lcp.find("cac-place-ext:ParentLocatedParty", NS) if lcp is not None else None
    while p is not None:
        n = _t(p, "cac:PartyName/cbc:Name")
        if n:
            jer.append(n)
        p = p.find("cac-place-ext:ParentLocatedParty", NS)

    cpvs = [c.text.strip() for c in (pp.findall("cac:RequiredCommodityClassification/cbc:ItemClassificationCode", NS)
                                      if pp is not None else []) if c.text]
    lotes = []
    for lot in (cfs.findall("cac:ProcurementProjectLot", NS) if cfs is not None else []):
        lpp = lot.find("cac:ProcurementProject", NS)
        lotes.append({
            "id": _t(lot, "cbc:ID"),
            "titulo": _t(lpp, "cbc:Name"),
            "cpv": [c.text.strip() for c in lpp.findall("cac:RequiredCommodityClassification/cbc:ItemClassificationCode", NS)
                    if c.text] if lpp is not None else [],
            **(_budget(lpp) if lpp is not None else {}),
            "criterios": _criterios(lot),
        })
        if lpp is not None:
            cpvs += [c for c in lotes[-1]["cpv"] if c not in cpvs]

    avisos = []
    for v in (cfs.findall("cac-place-ext:ValidNoticeInfo", NS) if cfs is not None else []):
        tipo = _t(v, "cbc-place-ext:NoticeTypeCode")
        for st in v.findall("cac-place-ext:AdditionalPublicationStatus", NS):
            medio = _t(st, "cbc-place-ext:PublicationMediaName")
            for dr in st.findall("cac-place-ext:AdditionalPublicationDocumentReference", NS):
                avisos.append({"tipo": tipo, "medio": medio, "fecha": _t(dr, "cbc:IssueDate")})

    docs = []
    if cfs is not None:
        for tag in ("LegalDocumentReference", "TechnicalDocumentReference", "AdditionalDocumentReference"):
            docs += _docs(cfs, tag)
        for g in cfs.findall("cac-place-ext:GeneralDocument/cac-place-ext:GeneralDocumentDocumentReference", NS):
            uri = _t(g, "cac:Attachment/cac:ExternalReference/cbc:URI")
            docs.append({"tipo": "General", "nombre": _t(g, "cbc:ID") or _t(g, "cac:Attachment/cac:ExternalReference/cbc:FileName"),
                         "uri": html.unescape(uri) if uri else None})

    prorroga = _t(pp, "cac:ContractExtension/cac:OptionValidityPeriod/cbc:Description") if pp is not None else None
    opciones = _t(pp, "cac:ContractExtension/cbc:OptionsDescription") if pp is not None else None
    tipo = _t(pp, "cbc:TypeCode")
    proc = _t(tp, "cbc:ProcedureCode")
    lugar = None
    if cfs is not None:
        trp = cfs.find("cac:TenderingTerms/cac:TenderRecipientParty", NS)
        lugar = _t(trp, "cbc:EndpointID") if trp is not None else None
    d = {
        "fuente": fuente,
        "id": _t(e, "a:id"),
        "updated": _t(e, "a:updated"),
        "link": html.unescape(link.get("href")) if link is not None else None,
        "summary": _t(e, "a:summary"),
        "expediente": _t(cfs, "cbc:ContractFolderID"),
        "estado": _t(cfs, "cbc-place-ext:ContractFolderStatusCode"),
        "organo": _t(lcp, "cac:Party/cac:PartyName/cbc:Name"),
        "organo_jerarquia": " > ".join(jer),
        "nif_organo": next((i.text for i in (lcp.findall("cac:Party/cac:PartyIdentification/cbc:ID", NS) if lcp is not None else [])
                            if i.get("schemeName") == "NIF"), None),
        "perfil": _t(lcp, "cbc:BuyerProfileURIID"),
        "web_organo": _t(lcp, "cac:Party/cbc:WebsiteURI"),
        "titulo": _t(pp, "cbc:Name") or _t(e, "a:title"),
        "descripcion": _t(pp, "cbc:Description"),
        "tipo_contrato_cod": tipo,
        "tipo_contrato": TIPO_CONTRATO.get(tipo or "", tipo),
        "cpv": cpvs,
        "provincia": _t(pp, "cac:RealizedLocation/cbc:CountrySubentity"),
        "nuts": _t(pp, "cac:RealizedLocation/cbc:CountrySubentityCode"),
        **(_budget(pp) if pp is not None else {"importe_sin_iva": None, "importe_con_iva": None, "valor_estimado": None}),
        "duracion": _duracion(pp),
        "prorroga_feed": prorroga,
        "opciones_feed": opciones,
        "procedimiento_cod": proc,
        "procedimiento": PROCEDIMIENTO.get(proc or "", proc),
        "tramitacion": _t(tp, "cbc:UrgencyCode"),
        "cierre_fecha": _t(tp, "cac:TenderSubmissionDeadlinePeriod/cbc:EndDate"),
        "cierre_hora": _t(tp, "cac:TenderSubmissionDeadlinePeriod/cbc:EndTime"),
        "cierre_desc": _t(tp, "cac:TenderSubmissionDeadlinePeriod/cbc:Description"),
        "presentacion_cod": _t(tp, "cbc:SubmissionMethodCode"),
        "lugar_presentacion_feed": lugar,
        "criterios": _criterios(cfs),
        "lotes": lotes,
        "avisos": avisos,
        "documentos": docs,
    }
    cn = sorted(a["fecha"] for a in avisos if a["tipo"] == "DOC_CN" and a["fecha"])
    # Fecha de publicación = primer DOC_CN en el perfil del contratante (la plataforma). En las
    # plataformas agregadas cada actualización añade otro DOC_CN y el DOUE/BOE/boletines pueden
    # llevar otra fecha: por eso no basta con "cualquier DOC_CN".
    cn_perfil = sorted(a["fecha"] for a in avisos if a["tipo"] == "DOC_CN" and a["fecha"]
                       and "perfil" in (a["medio"] or "").lower())
    d["fecha_cn"] = cn_perfil[0] if cn_perfil else (cn[0] if cn else None)
    d["fechas_cn"] = cn
    d["fechas_aviso"] = sorted({f"{a['tipo']}:{a['fecha']}" for a in avisos})
    return d


def iter_entries(xml: bytes, fuente: str = "") -> Iterator[dict]:
    root = etree.fromstring(xml, parser=etree.XMLParser(huge_tree=True, recover=True))
    for e in root.findall("a:entry", NS):
        yield parse_entry(e, fuente)


def iter_files(files: Iterable[Path], fuente: str) -> Iterator[dict]:
    for f in files:
        for d in iter_entries(Path(f).read_bytes(), fuente):
            d["fichero"] = Path(f).name
            yield d


def dedup(entries: Iterable[dict]) -> tuple[dict[str, dict], dict[str, dict], int]:
    """Devuelve (más reciente por id, más antigua por id, total)."""
    last, first, n = {}, {}, 0
    for d in entries:
        n += 1
        k = d["id"]
        if k not in last or (d["updated"] or "") > (last[k]["updated"] or ""):
            last[k] = d
        if k not in first or (d["updated"] or "") < (first[k]["updated"] or ""):
            first[k] = d
    return last, first, n
