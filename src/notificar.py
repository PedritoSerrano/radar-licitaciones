"""Aviso opcional tras la ejecución diaria (Slack y/o correo). Nunca hace fallar el workflow.

    python src/notificar.py --fecha 2026-11-24 [--url https://usuario.github.io/repo/]

Canales (se activan solo si existen las variables de entorno, p. ej. desde secrets de GitHub):
  - SLACK_WEBHOOK                      -> Incoming Webhook de Slack
  - SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_TO [, SMTP_FROM]  -> correo (STARTTLS)
"""
from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _eur(x) -> str:
    return "—" if x is None else f"{x:,.0f} €".replace(",", ".")


def mensaje(fechas: list[str], url: str | None) -> tuple[str, str] | None:
    lineas, total = [], 0
    for f in fechas:
        p = ROOT / "resultado" / f"licitaciones_{f}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        total += len(d["incluidas"])
        lineas.append(f"*{f}*: {len(d['incluidas'])} licitaciones TIC < 70.000 €")
        for x in d["incluidas"]:
            e = x.get("extraccion") or {}
            enc = (e.get("encaje") or {}).get("encaje_impulsax", "pendiente")
            cierre = (e.get("cierre") or {}).get("fecha") or x.get("cierre_fecha") or "—"
            lineas.append(f"  • [{enc}] {x['expediente']} · {_eur(x.get('importe_sin_iva'))} · cierre {cierre} · "
                          f"{(x.get('titulo') or '')[:90]} {x.get('link') or ''}")
    if not lineas:
        return None
    asunto = f"Radar licitaciones: {total} nuevas ({', '.join(fechas)})"
    cuerpo = "\n".join(lineas) + (f"\n\nWeb: {url}" if url else "")
    return asunto, cuerpo


def slack(asunto: str, cuerpo: str) -> None:
    import requests

    r = requests.post(os.environ["SLACK_WEBHOOK"], json={"text": f"{asunto}\n{cuerpo}"}, timeout=30)
    print("Slack:", r.status_code)


def correo(asunto: str, cuerpo: str) -> None:
    m = EmailMessage()
    m["Subject"], m["To"] = asunto, os.environ["SMTP_TO"]
    m["From"] = os.environ.get("SMTP_FROM") or os.environ["SMTP_USER"]
    m.set_content(cuerpo.replace("*", ""))
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=60) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        s.send_message(m)
    print("Correo enviado")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", action="append", required=True)
    ap.add_argument("--url")
    a = ap.parse_args()
    msg = mensaje(a.fecha, a.url)
    if not msg:
        print("Sin resultados que notificar")
        return 0
    canales = {"Slack": (bool(os.environ.get("SLACK_WEBHOOK")), slack),
               "Correo": (all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_TO")), correo)}
    for nombre, (activo, fn) in canales.items():
        if not activo:
            print(f"{nombre}: no configurado, se omite")
            continue
        try:
            fn(*msg)
        except Exception as e:  # noqa: BLE001  (un aviso fallido no debe tumbar la publicación)
            print(f"{nombre}: error al enviar ({e})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
