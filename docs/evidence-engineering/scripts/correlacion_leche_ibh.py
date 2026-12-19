"""Correlación (ingenua y desestacionalizada) entre remisión de leche e IBH de INIA-GRAS.

Los dos vectores son el snapshot del 2026-12-19 recogido vía MCP:
- `litros`: remisión mensual a planta, millones de litros (INALE).
- `ibh`: balance hídrico mensual (%), celda más cercana a (-34.3, -56.5), Florida (INIA-GRAS).

Muestra que la correlación cruda es engañosa (las series son estacionales y están
desfasadas) y que la desestacionalización por diferencias interanuales cambia el número.
"""

from __future__ import annotations

LITROS = [
    161.07,
    129.49,
    136.50,
    142.19,
    150.62,
    154.09,
    175.46,
    192.23,
    203.55,
    216.39,
    190.44,
    188.45,
    163.11,
    131.29,
    138.57,
    150.12,
    170.67,
    175.22,
    190.70,
    213.66,
    227.19,
    235.38,
    217.28,
    201.65,
]
IBH = [
    57.47,
    55.24,
    86.29,
    97.17,
    98.31,
    98.75,
    92.02,
    93.38,
    86.64,
    72.71,
    63.24,
    65.63,
    36.40,
    50.40,
    78.21,
    80.10,
    96.48,
    96.56,
    94.87,
    91.55,
    89.57,
    83.56,
    69.34,
    40.40,
]


def pearson(a: list[float], b: list[float]) -> float:
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    return cov / (va**0.5 * vb**0.5) if va and vb else float("nan")


def main() -> int:
    r_cruda = pearson(LITROS, IBH)
    d_litros = [LITROS[i + 12] - LITROS[i] for i in range(12)]
    d_ibh = [IBH[i + 12] - IBH[i] for i in range(12)]
    r_yoy = pearson(d_litros, d_ibh)
    print(f"correlación cruda litros~ibh (24 meses):      r = {r_cruda:.3f}")
    print(f"correlación dif. interanual (12 meses):       r = {r_yoy:.3f}")
    print("(12 puntos no alcanzan para significancia: la conclusión honesta es 'no se puede afirmar')")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
