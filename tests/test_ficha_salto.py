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


def _pagina(respuestas: dict) -> str:
    return ficha.pagina(ficha.datos(respuestas, VERSION))


def _seccion(html: str, ancla: str) -> str:
    return html.split(f'<section id="{ancla}"', 1)[1].split("</section>", 1)[0]


def test_la_pagina_muestra_cifras_unidad_y_alcance(respuestas):
    html = _pagina(respuestas)
    for texto in ("85,45", "USD corrientes por hectárea y por año", "1.444,3", "Salto G3", "celda 54", "modelo"):
        assert texto in html


def test_el_piso_de_inumet_no_se_llama_total(respuestas):
    s = _seccion(_pagina(respuestas), "lluvia-inumet")
    assert "sin dato" in s and "1.080,2" in s and "piso" in s and "<svg" not in s


def test_un_anio_sin_precio_no_dibuja_barra(respuestas):
    assert _seccion(_pagina(respuestas), "arrendamiento").count('class="barra"') == 3
    respuestas["tierra"]["anios"] = [a for a in respuestas["tierra"]["anios"] if a["anio"] != 2024]
    s = _seccion(_pagina(respuestas), "arrendamiento")
    assert s.count('class="barra"') == 2
    assert "sin dato" in s.split("<svg", 1)[1].split("</svg>", 1)[0]


def test_una_serie_entera_sin_dato_no_rompe_el_grafico(respuestas):
    respuestas["clima"]["periodos"] = []
    s = _seccion(_pagina(respuestas), "lluvia-inia")
    assert 'class="barra"' not in s and "sin dato" in s


def test_el_texto_de_la_fuente_sale_escapado(respuestas):
    respuestas["clima"]["estacion"] = "<script>x</script>"
    respuestas["clima"]["cita"] = 'cita "&" <b>'
    html = _pagina(respuestas)
    assert "<script>x" not in html and "<b>" not in html


def test_es_autonoma_y_no_afirma_causas(respuestas):
    html = _pagina(respuestas)
    assert "<script" not in html and 'src="http' not in html and "@import" not in html
    assert "correlaci" not in html.lower() and "no se relacionan" in html


def test_cada_fuente_lleva_su_atribucion(con_procedencia):
    con_procedencia["tierra"]["copia_vencida"] = True
    d = ficha.datos(con_procedencia, VERSION)
    html = ficha.pagina(d)
    for fuente in d["fuentes"]:
        for campo in ("proveedor", "conjunto_url", "archivo_url", "periodo", "descargado", "sha256", "cita"):
            assert fuente[campo] in html, campo
        assert fuente["licencia"]["url"] in html and fuente["cambios"] in html
    assert d["avisos"] and all(aviso in html for aviso in d["avisos"])


def test_dice_la_version_y_como_citarla(respuestas):
    s = _seccion(_pagina(respuestas), "citar")
    assert VERSION in s and "datos.json" in s


def test_la_vista_de_prueba_se_marca(respuestas):
    d = ficha.datos(respuestas, VERSION)
    assert "Vista de prueba: no citar" in ficha.pagina(d, prueba=True)
    assert "Vista de prueba" not in ficha.pagina(d)


@pytest.mark.parametrize("ancla", ["arrendamiento", "lluvia-inia", "lluvia-inumet", "agua-suelo"])
def test_cada_serie_dice_su_fuente_y_su_descarga_sin_abrir_nada(respuestas, ancla):
    s = _seccion(_pagina(respuestas), ancla)
    assert "Fuente:" in s and "Descarga: 2026-12-2" in s and "catalogodatos.gub.uy/dataset/" in s


def test_escribir_deja_la_pagina_y_los_datos(con_procedencia, tmp_path):
    carpeta = ficha.escribir(con_procedencia, tmp_path / "fichas", VERSION, publicable=True)
    assert carpeta == tmp_path / "fichas" / VERSION
    assert json.loads((carpeta / "datos.json").read_text(encoding="utf-8")) == ficha.datos(con_procedencia, VERSION)
    assert "Vista de prueba" not in (carpeta / "index.html").read_text(encoding="utf-8")


def test_la_misma_entrada_da_los_mismos_bytes(con_procedencia, tmp_path):
    a, b = (ficha.escribir(con_procedencia, tmp_path / x, VERSION, publicable=True) for x in ("a", "b"))
    for nombre in ("index.html", "datos.json"):
        assert (a / nombre).read_bytes() == (b / nombre).read_bytes()


def test_una_version_escrita_no_se_pisa(con_procedencia, tmp_path):
    carpeta = ficha.escribir(con_procedencia, tmp_path, VERSION, publicable=True)
    antes = (carpeta / "datos.json").read_bytes()
    con_procedencia["tierra"]["anios"][0]["precio_usd_ha"] = 1.0
    with pytest.raises(FileExistsError, match=VERSION):
        ficha.escribir(con_procedencia, tmp_path, VERSION, publicable=True)
    assert (carpeta / "datos.json").read_bytes() == antes


def test_sin_huella_no_hay_version_publicable_pero_si_vista_de_prueba(respuestas, tmp_path):
    with pytest.raises(ValueError, match="sha256"):
        ficha.escribir(respuestas, tmp_path, VERSION, publicable=True)
    assert list(tmp_path.iterdir()) == []
    carpeta = ficha.escribir(respuestas, tmp_path, VERSION, publicable=False)
    assert "Vista de prueba" in (carpeta / "index.html").read_text(encoding="utf-8")


def test_un_fallo_al_escribir_no_deja_una_version_a_medias(con_procedencia, tmp_path, monkeypatch):
    def falla(*_, **__):
        raise OSError("disco lleno")

    monkeypatch.setattr(ficha.os, "rename", falla)
    with pytest.raises(OSError, match="disco lleno"):
        ficha.escribir(con_procedencia, tmp_path, VERSION, publicable=True)
    assert list(tmp_path.iterdir()) == []


def test_las_respuestas_guardadas_exigen_un_destino(capsys):
    with pytest.raises(SystemExit):
        ficha.main(["--version", VERSION, "--respuestas", str(FIXTURE)])
    assert "--destino" in capsys.readouterr().err


def test_la_linea_de_comandos_escribe_una_vista_de_prueba(tmp_path):
    ficha.main(["--version", VERSION, "--respuestas", str(FIXTURE), "--destino", str(tmp_path)])
    assert "Vista de prueba" in (tmp_path / VERSION / "index.html").read_text(encoding="utf-8")


def test_el_agua_en_el_suelo_va_un_mes_por_fila_para_que_entre_en_un_telefono(respuestas):
    s = _seccion(_pagina(respuestas), "agua-suelo")
    assert s.count('<th scope="row">') == 12 and s.count('<th scope="col">') == 4
    assert '<th scope="row">enero</th><td>17,8</td><td>66,8</td><td>19,4</td>' in s


def test_el_resumen_nombra_el_mes_mas_bajo(respuestas):
    html = _pagina(respuestas)
    assert "enero de 2023 (17,8\N{NO-BREAK SPACE}%), febrero de 2024 (39,5\N{NO-BREAK SPACE}%)" in html
    for r in ("pad_2023", "pad_2024", "pad_2025"):
        respuestas[r]["meses"] = []
    assert "2023 (sin dato)" in _pagina(respuestas)
