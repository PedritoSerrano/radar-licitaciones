"""Fechas que debe procesar la ejecución diaria (cron de lunes a viernes a las 06:00 UTC).

- Siempre los 3 días anteriores (ayer, anteayer y el día previo). Así:
  * los lunes se cubren viernes, sábado y domingo (el cron no corre en fin de semana);
  * si un feed llega con retraso (se ha visto el feed 643 de PLACSP parado más de 3 días), el día se
    reprocesa en las ejecuciones siguientes. Con la caché y la salida determinista, reprocesar un día
    completo no genera cambios ni commit.
- Con una fecha manual (workflow_dispatch), solo esa.

    python src/fechas_diario.py [AAAA-MM-DD] [--hoy AAAA-MM-DD]   -> imprime las fechas separadas por espacios
"""
from __future__ import annotations

import sys
from datetime import date, timedelta


def fechas(manual: str | None = None, hoy: date | None = None) -> list[str]:
    if manual:
        date.fromisoformat(manual)  # valida el formato
        return [manual]
    hoy = hoy or date.today()
    atras = (3, 2, 1)
    return [(hoy - timedelta(days=n)).isoformat() for n in atras]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    hoy = None
    if "--hoy" in args:
        i = args.index("--hoy")
        hoy = date.fromisoformat(args[i + 1])
        del args[i:i + 2]
    print(" ".join(fechas(args[0] if args else None, hoy)))
