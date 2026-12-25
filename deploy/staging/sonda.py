"""Comprueba el catálogo general en el staging local, sin consultar fuentes por defecto."""

from __future__ import annotations

import argparse
import json
import sys
import time

import anyio
from mcp import Client

URL = "http://127.0.0.1:8080/mcp"
ESPERADAS = {
    "calidad_agua",
    "rios_del_pais",
    "nivel_rio",
    "nivel_rio_comparado",
    "nivel_rio_ina",
    "estaciones_cercanas",
    "clima",
    "observaciones_inumet",
    "avisos_inumet",
    "balance_hidrico",
    "precio_tierra",
    "remision_leche",
    "stock_ganadero",
    "poder_compra_leche",
    "precio_industria_lactea",
    "buscar_datasets_catalogo",
    "recursos_catalogo",
    "validar_documento",
    "feriados",
    "semana",
    "cotizacion",
    "cotizacion_mensual",
    "pesos_constantes",
    "ajuste_alquiler",
    "que_puedo_consultar",
    "vencimientos_dgi",
    "tasas_dgi",
    "variacion_real",
}


class FalloSonda(RuntimeError):
    def __init__(self, codigo: str, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


async def medir(fixture: bool) -> dict:
    inicio = time.monotonic()
    fallo = None
    resultado = {"estado": "ok"}
    with anyio.fail_after(45):
        async with Client(URL) as cliente:
            nombres = [t.name for t in (await cliente.list_tools()).tools]
            if len(nombres) != len(ESPERADAS) or set(nombres) != ESPERADAS:
                fallo = FalloSonda("catalog_mismatch", "catálogo general inesperado")
            else:
                resultado["herramientas"] = len(nombres)
                if fixture:
                    respuesta = await cliente.call_tool(
                        "nivel_rio", {"estacion": "Salto", "desde": "2026-09-01", "hasta": "2026-09-03"}
                    )
                    datos = respuesta.structured_content or {}
                    if respuesta.is_error or datos.get("cobertura", {}).get("con_H") != 288:
                        fallo = FalloSonda("fixture_coverage_mismatch", "cobertura del fixture inesperada")
                    else:
                        resultado["con_H"] = 288
    # Raise outside the SDK context, so its task group cannot replace our stable diagnostic.
    if fallo is not None:
        raise fallo
    resultado["segundos"] = time.monotonic() - inicio
    return resultado


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Consulta solo con el histórico sintético sembrado")
    try:
        print(json.dumps(anyio.run(medir, parser.parse_args().fixture)))
    except FalloSonda as error:
        print(json.dumps({"estado": "error", "tipo": "RuntimeError", "codigo": error.codigo}))
        return 1
    except Exception as error:
        print(json.dumps({"estado": "error", "tipo": type(error).__name__}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
