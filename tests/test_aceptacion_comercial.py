"""Aceptación sin red: lectores reales, formatos reales y los dos transportes comerciales.

OSE/INIA/INUMET usan bytes sintéticos; grilla y DIEA usan fixtures públicos versionados.
La evidencia JSON queda en el directorio temporal de cada caso, nunca en la caché del usuario.
"""

import json
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from test_balance_hidrico import grilla  # noqa: F401 -- fixture de transporte, lector real
from test_inumet import temperatura  # noqa: F401 -- CSV sintético con formato de INUMET
from test_ose_ina import OseFalso
from test_precio_tierra import diea  # noqa: F401 -- fixture de transporte, lector XLSX real
from uydatos import inia

from mcp_uruguay import comercial
from mcp_uruguay.estado_comercial import RegistroEstado
from mcp_uruguay.remoto import construir_app
from mcp_uruguay.servidor import servidor_comercial, servidor_piloto

pytestmark = pytest.mark.usefixtures("grilla", "diea", "temperatura")

CASOS = [
    (
        "calidad_agua",
        {"localidad": "Salto", "desde": "2024-T1", "hasta": "2024-T1"},
        "2024-T1",
        "2024-T1",
        "trimestre",
        1,
    ),
    ("clima", {"desde": "2025-03-01", "hasta": "2025-03-02"}, "2025-03-01", "2025-03-02", "dia", 2),
    (
        "observaciones_inumet",
        {
            "variable": "temperatura",
            "estacion": "Salto",
            "desde": "2026-01-01",
            "hasta": "2026-01-02",
            "agregacion": "max",
        },
        "2026-01-01",
        "2026-01-02",
        "dia",
        2,
    ),
    (
        "balance_hidrico",
        {"lat": -31.39, "lon": -57.96, "variable": "ibh", "anio": 2025},
        "2025-01",
        "2025-12",
        "mes",
        12,
    ),
    ("precio_tierra", {"tipo": "arrendamientos", "desde": 2025, "hasta": 2025}, "2025", "2025", "anio", 1),
]


@pytest.fixture
def cliente(monkeypatch, cache_temporal):
    OseFalso(monkeypatch)
    carpeta = cache_temporal / "inia"
    carpeta.mkdir(parents=True)
    (carpeta / "ppt_tmax_tmin_sg_2025.csv").write_text(
        "fecha,temperaturaMaxima,temperaturaMinima,pluviometro\n2025-03-01,25,15,0\n2025-03-02,,16,2\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(inia, "descargar", lambda *args: pytest.fail("La aceptación offline salió a INIA"))
    monkeypatch.setattr(servidor_comercial, "estado_datos", RegistroEstado())
    monkeypatch.setenv("MCP_URUGUAY_HTTP_PAQUETE", "comercial")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as c:
        yield c


@pytest.mark.parametrize("nombre,args,desde,hasta,precision,registros", CASOS, ids=[c[0] for c in CASOS])
def test_cada_funcion_con_lector_real_y_evidencia(cliente, tmp_path, nombre, args, desde, hasta, precision, registros):
    # Un esquema vacío o una función nueva no pueden desaparecer del manifiesto de aceptación.
    assert {c[0] for c in CASOS} == comercial.HERRAMIENTAS
    mcp = cliente.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": nombre, "arguments": args}},
        headers={"Accept": "application/json, text/event-stream"},
    )
    assert mcp.status_code == 200
    resultado = mcp.json()["result"]
    assert not resultado.get("isError"), resultado
    respuesta = cliente.get(f"/v1/{nombre}", params=args)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos == resultado["structuredContent"]
    assert datos["fuente"] and datos["bajado"] and datos["procedencia"]
    assert all(p["licencia"] and p["descargado"] for p in datos["procedencia"])
    archivos = [a for p in datos["procedencia"] for a in p.get("archivos", [p])]
    assert any(a.get("sha256") and a.get("bytes", 0) > 0 for a in archivos)
    esperado = {"desde": desde, "hasta": hasta, "precision": precision}
    estado = cliente.get("/v1/estado-datos.json").json()
    ficha = next(f for f in estado["funciones"] if f["funcion"] == nombre)
    resumen = ficha["ultima_respuesta"]
    assert ficha["estado"] == "respuesta_observada"
    assert resumen["periodo_respuesta"] == esperado
    assert resumen["cobertura"]["registros"] == registros
    assert datos["bajado"] in resumen["descargas_declaradas"]
    assert resumen["ultimo_dato_fuente"] is None
    if nombre == "calidad_agua":
        t = datos["trimestres"][0]
        turbidez = next(p for p in t["numericos"] if p["parametro"] == "TURBIDEZ")
        assert (turbidez["exactos"], turbidez["menor_que"], turbidez["min_exacto"]) == (1, 1, 0.4)
        assert resumen["cobertura"]["valores_nulos"] is None  # censurado no significa muestra ausente
    elif nombre == "clima":
        assert datos["dias"][0]["lluvia_mm"] == 0
        assert datos["dias"][1]["tmax"] is None
        assert resumen["cobertura"]["valores_nulos"] == 1
    elif nombre == "observaciones_inumet":
        assert [d["valor"] for d in datos["series"][0]["dias"]] == [33.0, None]
        assert resumen["cobertura"]["valores_nulos"] == 1
        assert "incompleto" in datos["nota"]
    elif nombre == "balance_hidrico":
        assert datos["meses"][0]["promedio"] == 31.8
        assert [d["decada"] for d in datos["meses"][0]["decadas"]] == [1, 2, 3]
        assert all(d["valor"] == round(d["valor"], 1) for d in datos["meses"][0]["decadas"])
        assert datos["procedencia"][0]["licencia"] == "Licencia de DAG de Uruguay (odc-uy)"
    else:
        assert datos["anios"][0]["contratos"] == 2831
        assert round(datos["anios"][0]["precio_usd_ha"]) == 133
    assert Path(tmp_path).is_dir()
    (tmp_path / f"{nombre}.json").write_text(
        json.dumps(
            {
                "modo": "offline, no es comprobación de disponibilidad externa",
                "funcion": nombre,
                "esperado": {"periodo": esperado, "registros": registros},
                "respuesta": datos,
                "estado": ficha,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
