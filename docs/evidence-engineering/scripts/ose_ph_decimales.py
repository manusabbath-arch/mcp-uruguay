"""Reproduce la trampa del separador decimal de OSE (pH) sobre el CSV fisicoquímico real.

Uso:
    python scripts/ose_ph_decimales.py /ruta/a/fisicoquimico.csv

Demuestra que un lector que asume un solo separador decimal pierde lecturas de pH
sin dar error, y expone el valor imposible que deja a pH sin rango.
"""

from __future__ import annotations

import sys
from pathlib import Path

from uydatos import ose


def main() -> int:
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("fisicoquimico.csv")
    filas = ose.leer(ruta)  # valida el archivo entero y lo tipa
    ph = [f for f in filas if f["parametro"] == "PH"]
    con_punto = sum(1 for f in ph if f["punto_decimal"])
    con_coma = sum(1 for f in ph if not f["punto_decimal"])
    total = len(ph)
    exactos = sorted(f["valor"] for f in ph if f["condicion"] == "exacto")
    sin_imposible = [v for v in exactos if v <= 14]  # escala de pH 0-14

    perdida = 100 * con_punto / total
    print(f"pH: {total} lecturas")
    print(f"  con coma decimal:  {con_coma}")
    print(f"  con punto decimal: {con_punto}")
    print(f"  pierde un lector de un solo separador: {con_punto}/{total} = {perdida:.2f}%")
    print(f"  min exacto: {min(exactos)} · max exacto: {max(exactos)}")
    print(f"  max sin la fila imposible: {max(sin_imposible)}")
    print(f"  filas fuera de la escala 0-14: {sum(1 for v in exactos if not 0 <= v <= 14)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
