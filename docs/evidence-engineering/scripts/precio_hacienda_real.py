"""Precio de la hacienda en pesos corrientes y constantes: la cadena USD -> pesos -> real.

Los datos entran como el snapshot del 2026-12-19 recogido vía MCP (precio_hacienda,
cotizacion_mensual y pesos_constantes). El paso final de deflación lo hace la herramienta
`pesos_constantes`; acá se muestra el paso intermedio (USD -> pesos) y el contraste
nominal vs. real.
"""

from __future__ import annotations

EN_PIE = {
    "2025-12": 2.905,
    "2026-01": 2.948,
    "2026-02": 3.079,
    "2026-03": 3.092,
    "2026-04": 3.068,
    "2026-05": 3.112,
    "2026-06": 3.166,
    "2026-07": 3.25,
    "2026-08": 3.355,
    "2026-09": 3.399,
    "2026-10": 3.428,
    "2026-11": 3.428,
}
USD = {
    "2025-12": 39.148524,
    "2026-01": 38.43915,
    "2026-02": 38.567,
    "2026-03": 40.258091,
    "2026-04": 40.0085,
    "2026-05": 40.004737,
    "2026-06": 40.26619,
    "2026-07": 40.20313,
    "2026-08": 40.25455,
    "2026-09": 40.207455,
    "2026-10": 40.172762,
    "2026-11": 40.5621,
}
# Pesos de dic-2025 devueltos por pesos_constantes(base="2025-12", indice="IPC"):
REALES = {"2025-12": 113.73, "2026-11": 132.25}


def main() -> int:
    pesos = {m: round(EN_PIE[m] * USD[m], 2) for m in EN_PIE}
    nominal_usd = (EN_PIE["2026-11"] / EN_PIE["2025-12"] - 1) * 100
    corriente = (pesos["2026-11"] / pesos["2025-12"] - 1) * 100
    real = (REALES["2026-11"] / REALES["2025-12"] - 1) * 100
    print(f"nominal USD:        +{nominal_usd:.1f}%")
    print(f"pesos corrientes:   +{corriente:.1f}%")
    print(f"pesos constantes:   +{real:.1f}%  (IPC, base dic-2025)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
