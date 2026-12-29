"""La ficha web de Salto: se arma con respuestas guardadas, sin red, y no inventa lo que falta."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import ficha_salto as ficha  # noqa: E402

FIXTURE = RAIZ / "tests" / "fixtures" / "demo_salto_respuestas.json"
VERSION = "2026-12-29"


@pytest.fixture
def respuestas() -> dict:
    return copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))


@pytest.fixture
def con_procedencia(respuestas) -> dict:
    """El fixture no guarda `procedencia`; acá se agrega la forma que devuelve el servidor."""
    for i, respuesta in enumerate(respuestas.values()):
        respuesta["procedencia"] = [
            {
                "url": f"https://catalogodatos.gub.uy/archivo-{i}.csv",
                "periodo": f"período {i}",
                "descargado": respuesta["bajado"],
                "sha256": f"{i:064x}",
                "archivo": "copia/local.csv",
            }
        ]
    return respuestas


def test_la_ficha_conserva_las_cifras_de_la_demo(respuestas):
    d = ficha.datos(respuestas, VERSION)
    assert d["caso"]["tierra"][-1]["precio_usd_ha"] == 85.45
    assert d["caso"]["lluvia_inia"][-1]["lluvia_mm"] == 1444.3
    assert d["caso"]["lluvia_inumet"][-1]["total_mm"] is None


def test_sin_procedencia_la_huella_queda_vacia_y_no_inventada(respuestas):
    assert all(f["sha256"] is None for f in ficha.datos(respuestas, VERSION)["fuentes"])


def test_la_procedencia_pasa_completa_y_sin_la_ruta_local(con_procedencia):
    d = ficha.datos(con_procedencia, VERSION)
    assert [f["sha256"] for f in d["fuentes"]] == [r["procedencia"][0]["sha256"] for r in _en_orden(con_procedencia)]
    assert d["fuentes"][0]["archivo_url"].startswith("https://")
    assert "copia/local.csv" not in json.dumps(d)


def _en_orden(respuestas: dict) -> list[dict]:
    return [respuestas[clave] for clave, _, _ in ficha.demo_salto.llamadas()]


def test_cada_fuente_enlaza_solo_el_conjunto_que_uso(respuestas):
    conjuntos = {f["conjunto_url"].rsplit("/", 1)[1] for f in ficha.datos(respuestas, VERSION)["fuentes"]}
    assert conjuntos == {
        "mgap-serie-precio-de-la-tierra-arrendamientos",
        "inia-precipitacion-temps-extremas-sg",
        "inia-pad-por-grilla",
        "inumet-observaciones-meteorologicas-precipitacion-puntual-en-el-uruguay",
    }


def test_una_copia_vencida_genera_aviso(respuestas):
    assert ficha.datos(respuestas, VERSION)["avisos"] == []
    respuestas["clima"]["desactualizado"] = True
    assert any("clima" in a for a in ficha.datos(respuestas, VERSION)["avisos"])


def test_una_fuente_caida_se_rechaza(respuestas):
    respuestas["tierra"] = {"codigo": "FUENTE_CAIDA", "mensaje": "simulado"}
    with pytest.raises(ValueError, match="precio_tierra"):
        ficha.datos(respuestas, VERSION)


@pytest.mark.parametrize("version", ["", "ayer", "2026-13-01", "20261229", "../2026-12-29"])
def test_una_version_que_no_es_fecha_se_rechaza(respuestas, version):
    with pytest.raises(ValueError, match="AAAA-MM-DD"):
        ficha.datos(respuestas, version)
