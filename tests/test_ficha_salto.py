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
    """El fixture no guarda `procedencia`; acá se agrega la forma que devuelve el servidor.

    `clima` lee un archivo por año desde 1970 y los agrupa en `archivos`; el resto lee uno solo.
    """
    for i, respuesta in enumerate(respuestas.values()):
        respuesta["procedencia"] = [
            {
                "url": f"https://catalogodatos.gub.uy/dataset/x/download/archivo-{i}.csv",
                "periodo": f"período {i}",
                "descargado": respuesta["bajado"],
                "sha256": f"{i:064x}",
                "archivo": "copia/local.csv",
            }
        ]
    bloque = respuestas["clima"]["procedencia"][0]
    del bloque["archivo"], bloque["sha256"]
    bloque["url"] = "https://catalogodatos.gub.uy/api/3/action/package_show?id=x"
    bloque["periodo"] = None
    bloque["archivos"] = [
        {"archivo": f"inia/ppt_tmax_tmin_sg_{anio}.csv", "sha256": f"{anio:064d}"} for anio in range(1970, 2027)
    ]
    return respuestas


def test_la_ficha_conserva_las_cifras_de_la_demo(respuestas):
    d = ficha.datos(respuestas, VERSION)
    assert d["caso"]["tierra"][-1]["precio_usd_ha"] == 85.45
    assert d["caso"]["lluvia_inia"][-1]["lluvia_mm"] == 1444.3
    assert d["caso"]["lluvia_inumet"][-1]["total_mm"] is None


def test_sin_procedencia_la_huella_queda_vacia_y_no_inventada(respuestas):
    assert all(f["archivos"] == [] for f in ficha.datos(respuestas, VERSION)["fuentes"])


def test_la_procedencia_pasa_completa_y_sin_la_ruta_local(con_procedencia):
    d = ficha.datos(con_procedencia, VERSION)
    por_clave = {f["clave"]: f for f in d["fuentes"]}
    esperado = con_procedencia["tierra"]["procedencia"][0]["sha256"]
    assert por_clave["tierra"]["archivos"] == [{"nombre": "local.csv", "sha256": esperado}]
    assert "/download/" in por_clave["tierra"]["archivo_url"]
    assert "copia/local.csv" not in json.dumps(d)


def test_clima_lleva_la_huella_de_los_anios_de_la_ficha_y_no_la_de_1970(con_procedencia):
    con_procedencia["clima"]["cita"] = "INIA, descargado hoy, sha256 ed7d319f…"
    d = ficha.datos(con_procedencia, VERSION)
    clima = next(f for f in d["fuentes"] if f["clave"] == "clima")
    assert [a["nombre"][-8:-4] for a in clima["archivos"]] == ["2023", "2024", "2025"]
    assert clima["cita"] == "INIA, descargado hoy" and clima["periodo"] == "2023/2025"


def test_la_ficha_del_catalogo_no_se_presenta_como_archivo(con_procedencia):
    clima = next(f for f in ficha.datos(con_procedencia, VERSION)["fuentes"] if f["clave"] == "clima")
    assert clima["archivo_url"] is None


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
        for campo in ("proveedor", "conjunto_url", "periodo", "descargado", "cita"):
            assert fuente[campo] in html, campo
        assert fuente["archivo_url"] is None or fuente["archivo_url"] in html
        assert fuente["archivos"] and all(a["nombre"] in html and a["sha256"] in html for a in fuente["archivos"])
        assert fuente["licencia"]["url"] in html and fuente["cambios"] in html
    assert d["avisos"] and all(aviso in html for aviso in d["avisos"])


def test_dice_la_version_y_como_citarla(respuestas):
    s = _seccion(_pagina(respuestas), "citar")
    assert VERSION in s and "datos.json" in s


def test_la_vista_de_prueba_se_marca(respuestas):
    assert "Vista de prueba: no citar" in ficha.pagina(ficha.datos(respuestas, VERSION, citable=False))
    assert "Vista de prueba" not in _pagina(respuestas)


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


def test_un_solo_archivo_sin_huella_tambien_frena_la_version(con_procedencia, tmp_path):
    con_procedencia["clima"]["procedencia"][0]["archivos"][-2]["sha256"] = None  # 2025
    with pytest.raises(ValueError, match="sha256.*clima"):
        ficha.escribir(con_procedencia, tmp_path, VERSION, publicable=True)


def test_si_falta_el_archivo_de_un_anio_no_hay_version(con_procedencia, tmp_path):
    archivos = con_procedencia["clima"]["procedencia"][0]["archivos"]
    con_procedencia["clima"]["procedencia"][0]["archivos"] = [a for a in archivos if "2024" not in a["archivo"]]
    with pytest.raises(ValueError, match="sha256.*clima"):
        ficha.escribir(con_procedencia, tmp_path, VERSION, publicable=True)


def test_inumet_habla_de_dias_incompletos_y_no_de_dias_sin_medir(respuestas):
    """A esos días les faltan horas: la estación midió, y el día entero queda fuera de la suma."""
    html = _pagina(respuestas)
    s = _seccion(html, "lluvia-inumet")
    assert "Días completos" in s and "Días con dato" not in s
    assert "le falta alguna hora" in s and "queda fuera de la suma" in s
    assert "ningún año tiene todos sus días completos" in html


def test_con_todos_los_dias_completos_el_resumen_no_promete_un_piso(respuestas):
    for anio in ficha.demo_salto.ANIOS:
        for dia in respuestas[f"inumet_{anio}"]["series"][0]["dias"]:
            dia["valor"] = 1.0
    resumen = _pagina(respuestas).split("<nav", 1)[0]
    assert "los 3 años tienen todos sus días completos" in resumen and "piso" not in resumen


def test_con_meses_faltantes_el_minimo_dice_cuantos_meses_mira(respuestas):
    respuestas["pad_2023"]["meses"] = [m for m in respuestas["pad_2023"]["meses"] if m["mes"] != "2023-01"]
    assert "febrero de 2023 (21,2\N{NO-BREAK SPACE}%, entre 11 meses con dato)" in _pagina(respuestas)


def test_datos_json_dice_si_es_citable_y_define_cada_serie(respuestas):
    assert ficha.datos(respuestas, VERSION)["citable"] is True
    d = ficha.datos(respuestas, VERSION, citable=False)
    assert d["citable"] is False
    series = d["definiciones"]
    assert set(series) == {"tierra", "lluvia_inia", "lluvia_inumet", "pad"} <= set(d["caso"])
    assert series["tierra"]["unidad"] == "USD corrientes por hectárea y por año"
    assert "10 o más hectáreas" in series["tierra"]["alcance"]
    assert series["pad"]["unidad"].startswith("%") and "modelo" in series["pad"]["alcance"]


def test_la_vista_de_prueba_no_entra_en_la_carpeta_citable(capsys):
    with pytest.raises(SystemExit):
        ficha.main(["--version", VERSION, "--respuestas", str(FIXTURE), "--destino", str(ficha.DESTINO)])
    assert "citables" in capsys.readouterr().err


@pytest.mark.parametrize("version", ["1999-01-01", "2026-12-24", "2099-01-01"])
def test_una_version_citable_no_es_anterior_a_su_descarga_ni_futura(con_procedencia, tmp_path, version):
    with pytest.raises(ValueError, match="versión"):
        ficha.escribir(con_procedencia, tmp_path, version, publicable=True)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("clave", "campo", "herramienta"),
    [
        ("clima", "estacion", "clima"),
        ("inumet_2023", "estacion", "observaciones_inumet"),
        ("pad_2024", "celda", "balance_hidrico"),
    ],
)
def test_sin_estacion_o_celda_se_rechaza(respuestas, clave, campo, herramienta):
    respuestas[clave][campo] = None
    with pytest.raises(ValueError, match=herramienta):
        ficha.datos(respuestas, VERSION)


def test_un_anio_de_otra_estacion_o_celda_se_rechaza(respuestas):
    respuestas["inumet_2023"]["estacion"] = "Otra"
    with pytest.raises(ValueError, match="observaciones_inumet"):
        ficha.datos(respuestas, VERSION)


def test_una_fuente_sin_series_se_rechaza_nombrandola(respuestas):
    respuestas["inumet_2024"]["series"] = []
    with pytest.raises(ValueError, match="observaciones_inumet.*inumet_2024"):
        ficha.datos(respuestas, VERSION)


def test_el_cierre_no_cuenta_mal_las_series(respuestas):
    html = _pagina(respuestas)
    assert "Las tres series" not in html and "Las series se muestran juntas y no se relacionan entre sí" in html
