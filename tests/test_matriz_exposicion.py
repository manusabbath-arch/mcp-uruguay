import asyncio
import runpy
from pathlib import Path

import pytest

from mcp_uruguay import comercial, servidor, superficie

SCRIPT = Path(__file__).parents[1] / "scripts/matriz_exposicion.py"


@pytest.fixture(scope="module")
def filas():
    assert SCRIPT.is_file(), "Falta el diagnóstico offline"
    return asyncio.run(runpy.run_path(str(SCRIPT))["matriz"]())


def test_inventario_por_canal(filas):
    def nombres(canal):
        return {f["operacion"] for f in filas if f["canal"] == canal}

    assert nombres("mcp") == servidor._HERRAMIENTAS_PILOTO
    assert nombres("json") == superficie.AGUA_AGRO
    assert nombres("mcp_comercial") == comercial.HERRAMIENTAS
    assert nombres("json_comercial") == comercial.HERRAMIENTAS & superficie.AGUA_AGRO


def test_fuentes_por_indice_y_omision(filas):
    def fuentes(nombre):
        return {f["variante"]: f["fuente"] for f in filas if f["operacion"] == nombre}

    deflactores = {"indice=UI": "bcu", "indice=IPC": "ine_ipc", "indice omitido (UI)": "bcu"}
    assert fuentes("pesos_constantes") == deflactores
    assert fuentes("variacion_real") == {**deflactores, "indice=IPC_AR": "indec", "indice=IPCA_BR": "ibge"}
    assert fuentes("ajuste_alquiler") == {
        "indice=cra": "impo_valores",
        "indice omitido (cra)": "impo_valores",
        "indice=ur": "impo_valores",
        "indice=ura": "impo_valores",
        "indice=ipc": "ine_ipc",
    }
    assert {f["operacion"] for f in filas if f["fuente"] == "bcu"} == {
        "cotizacion",
        "cotizacion_mensual",
        "pesos_constantes",
        "variacion_real",
    }


def test_evidencia_no_equivale_a_permiso(filas):
    assert all(f["permiso_redistribucion"] == "pendiente" for f in filas)
    for f in filas:
        if f["fuente"] == "bcu":
            assert f["estado"] == "terminos_restrictivos" and "excepción" in f["motivo"]
        if f["operacion"] in comercial.NOTAS:
            assert f["estado"] == "licencia_registrada"
            assert f["licencia_url"] == comercial.LICENCIA_URL
            assert f["conjunto"] in comercial.NOTAS[f["operacion"]]["conjuntos"]
        if f["operacion"] == "calidad_agua":
            assert f["conjunto"]["url"].startswith("https://datos.ose.com.uy/")
        if f["operacion"] == "balance_hidrico":
            variable = f["variante"].split("=")[-1] if "=" in f["variante"] else "ibh"
            assert f["conjunto"]["nombre"] == f"inia-{variable}-por-grilla"
    assert {f["conjunto"]["nombre"] for f in filas if f["operacion"] == "balance_hidrico"} == {
        "inia-ibh-por-grilla",
        "inia-pad-por-grilla",
        "inia-anr-por-grilla",
    }


def test_privacidad_aunque_se_retire_del_piloto(filas):
    diagnostico = runpy.run_path(str(SCRIPT))["diagnostico"]
    aviso = diagnostico("validar_documento", {"tipo": "ci"})[0]["privacidad"]
    assert "CI/RUT" in aviso and "servidor remoto" in aviso
    assert all(f["privacidad"] == aviso for f in filas if f["operacion"] == "validar_documento")


def test_desconocida_no_bloquea_ni_autoriza():
    fila = runpy.run_path(str(SCRIPT))["diagnostico"]("operacion_nueva", {})[0]
    assert fila["estado"] == "pendiente" and fila["fuente"] is None
    assert fila["permiso_redistribucion"] == "pendiente"
