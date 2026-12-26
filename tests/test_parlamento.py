"""Las herramientas del Parlamento, sin red: CSV sintéticos con la forma de los reales en la caché."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
from uydatos import impo_normas
from uydatos import parlamento as lector

from mcp_uruguay import herramientas as h

ASISTENCIAS = (
    "Nombre,Citaciones,Asistencias,Porcentaje de asistencias,Faltas c/Aviso\t,Porcentaje de faltas,"
    "Cantidad de faltas sin aviso,Porcentaje de faltas s/ aviso,No citado por Licencia,"
    "Pasajes a Presidente de la República"
)
PROYECTOS = "Fecha,Asunto,Carpetas,Titulo"
LEYES = "Fecha,Numero_de_Ley,Texto_Original,Texto_Actualizado,Titulo,Asunto,Leyes_Referenciadas,Leyes_que_referencia"


def _escribir(carpeta, nombre, encabezado, filas):
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / nombre).write_text("\ufeff" + "\n".join([encabezado, *filas]) + "\n", encoding="utf-8")


@pytest.fixture
def parlamento(cache_temporal):
    c = cache_temporal / "parlamento"
    _escribir(
        c,
        "asistencias-senado-50.csv",
        ASISTENCIAS,
        [
            '"Uno, Titular",100,80,80,10,10,10,10,0,0',
            '"Dos, Titular",100,99,99,1,1,0,0,0,0',
            '"Suplente, Tres",2,0,0,2,100,0,0,0,0',
            '"Pérez, Julio",1,1,100,0,0,0,0,0,0',
            '"Pérez, Julio",45,44,98,1,2,0,0,0,0',
            '"Diez, Titular",10,10,100,0,0,0,0,0,0',
            '"Cincuenta, Titular",50,50,100,0,0,0,0,0,0',
            '"Cien, Titular",100,100,100,0,0,0,0,0,0',
        ],
    )
    _escribir(
        c,
        "proyectos-49.csv",
        PROYECTOS,
        [
            '2024-05-02,10,"CSS : 1 / 2024","RIEGO. Se regula (PROYECTO DE LEY)"',
            '2024-06-01,11,,"OTRA COSA (PROYECTO DE RESOLUCION)"',
        ],
    )
    _escribir(
        c,
        "proyectos-50.csv",
        PROYECTOS,
        [
            '2025-03-02,10,"CSS : 1 / 2024","RIEGO. Se regula (PROYECTO DE LEY)"',
            '2025-04-02,12,,"Riego en el litoral (PROYECTO DE LEY)"',
        ],
    )
    for leg in (42, 43, 44, 45, 46, 47, 48):
        _escribir(c, f"proyectos-{leg}.csv", PROYECTOS, [f'19{leg + 43}-05-02,{leg},,"VIEJO (PROYECTO DE LEY)"'])
    _escribir(
        c,
        "leyes.csv",
        LEYES,
        [
            "2026-10-01,20531,https://p/20531,https://www.impo.com.uy/bases/leyes/20531-2026,"
            "RENDICIÓN DE CUENTAS. EJERCICIO 2025.,173797,2,0",
            "2025-12-01,20500,https://p/20500,https://www.impo.com.uy/bases/leyes/20500-2025,"
            "RIEGO CON DESTINO AGRARIO.,1,0,3",
            "2009-09-11,18547,u,v,CONVENIO.,36961,0,0",
            "2009-09-11,18547,u,v,CONVENIO.,36961,0,0",
            "2026-11-25,20553,u,v,PROTECCION AL CONSUMIDOR.,1,0,0",
            "2026-11-26,20552,u,v,LOPEZ BLANQUET.,1,0,0",
        ],
    )
    return c


class TestAsistencia:
    def test_ranking_con_minimo_y_avisos(self, parlamento):
        r = h.asistencia_parlamentaria("senado", 50, minimo_citaciones=10)
        assert [f["nombre"] for f in r["menor_asistencia"]][:2] == ["Uno, Titular", "Pérez, Julio"]
        assert r["fuera_por_pocas_citaciones"] == 2
        assert r["nombres_repetidos"] == ["Pérez, Julio"]
        assert "suplentes" in r["nota"] and "homónimos" in r["nota"]

    def test_buscar_por_nombre(self, parlamento):
        r = h.asistencia_parlamentaria("senado", 50, nombre="perez")
        assert [f["citaciones"] for f in r["encontrados"]] == [1, 45]

    def test_entre_igual_porcentaje_va_primero_el_de_mas_citaciones(self, parlamento):
        """Informe v0.19: el desempate quedaba invertido y el corte descartaba al de más citaciones."""
        r = h.asistencia_parlamentaria("senado", 50, minimo_citaciones=10, cantidad=2)
        assert [f["nombre"] for f in r["mayor_asistencia"]] == ["Cien, Titular", "Cincuenta, Titular"]

    def test_legislatura_fuera_de_rango(self, parlamento):
        with pytest.raises(ValueError, match="46"):
            h.asistencia_parlamentaria("senado", 40)


@pytest.fixture
def con_conflicto(monkeypatch):
    """La forma que devuelve `uydatos` desde 0.22.20 cuando una ley viene dos veces y distinta."""
    leer = lector.leer_leyes
    versiones = [
        {"numero": 20559, "fecha": date(2026, 12, dia), "texto_parlamento": "https://parlamento.gub.uy/ley/20559"}
        for dia in (10, 16)
    ]
    monkeypatch.setattr(lector, "leer_leyes", lambda ruta: {**leer(ruta), "en_conflicto": versiones})


class TestLeyes:
    def test_buscar_por_texto_sin_tildes(self, parlamento):
        r = h.leyes(buscar="rendicion")
        assert [x["numero"] for x in r["leyes"]] == [20531]
        assert r["leyes"][0]["texto_impo"].startswith("https://www.impo.com.uy")

    def test_orden_por_fecha_y_no_por_numero(self, parlamento):
        """Informe v0.19: la 20.553 (25/11) salía antes que la 20.552 (26/11)."""
        r = h.leyes(desde="2026-11-01", hasta="2026-11-30")
        assert [x["numero"] for x in r["leyes"]] == [20552, 20553]

    def test_un_numero_que_no_existe_dice_el_rango(self, parlamento):
        with pytest.raises(ValueError, match="20553"):
            h.leyes(numero=99999)

    def test_un_numero_que_existe_pero_no_coincide_lo_dice(self, parlamento):
        """El número existe: el error no puede decir que no está entre las publicadas."""
        with pytest.raises(ValueError, match="existe.*no coincide"):
            h.leyes(numero=20531, buscar="riego")

    def test_por_numero_y_por_fechas(self, parlamento):
        assert h.leyes(numero=20500)["leyes"][0]["titulo"] == "RIEGO CON DESTINO AGRARIO."
        assert [x["numero"] for x in h.leyes(desde="2025-01-01", hasta="2025-12-31")["leyes"]] == [20500]

    def test_declara_lo_que_dejo_afuera(self, parlamento):
        r = h.leyes()
        assert r["total"] == 5 and r["duplicadas_descartadas"] == 1
        assert r["en_conflicto"] == []

    def test_una_ley_en_conflicto_no_tumba_la_herramienta(self, parlamento, con_conflicto):
        r = h.leyes()
        assert r["total"] == 5 and r["en_conflicto"] == [20559]

    def test_pedir_la_ley_en_conflicto_dice_por_que_no_esta(self, parlamento, con_conflicto):
        with pytest.raises(ValueError, match="20559.*2026-12-10 y 2026-12-16.*ley/20559"):
            h.leyes(numero=20559)


class TestProyectos:
    def test_un_asunto_en_dos_legislaturas_cuenta_una_vez(self, parlamento):
        r = h.proyectos_parlamento(buscar="riego")
        assert r["total"] == 2
        diez = next(p for p in r["proyectos"] if p["asunto"] == 10)
        assert diez["legislaturas"] == [49, 50]

    def test_por_legislatura_y_tipo(self, parlamento):
        r = h.proyectos_parlamento(legislatura=49, tipo="resolucion")
        assert [p["asunto"] for p in r["proyectos"]] == [11]


# --- normas de IMPO en texto oficial -------------------------------------------------------------------


@pytest.fixture
def norma(monkeypatch):
    bajadas: list[tuple[str, int, str]] = []

    def bajar(destino, tipo: str, anio: int, nro: str):
        bajadas.append((tipo, anio, nro))
        shutil.copy(Path(__file__).parent / "fixtures" / "impo_ley_19850_2019.json", destino)
        return destino

    monkeypatch.setattr(impo_normas, "descargar", bajar)
    return bajadas


@pytest.fixture
def norma_ausente(monkeypatch):
    """IMPO contesta por una norma que no publica con su página de ingreso (200, no JSON).

    La página es la medida el 13/12/2026: `/bases/leyes/19999-2020?json=true` devolvió 4.450 bytes
    idénticos a los de `/bases/leyes/19999-2980?json=true`, con sha256 `3fb221a8…`.
    """
    bajadas: list[tuple[str, int, str]] = []

    def bajar(destino, tipo: str, anio: int, nro: str):
        bajadas.append((tipo, anio, nro))
        shutil.copy(Path(__file__).parent / "fixtures" / "impo_pagina_ingreso.html", destino)
        return destino

    monkeypatch.setattr(impo_normas, "descargar", bajar)
    return bajadas


class TestNormaImpo:
    def test_la_ley_trae_su_articulado_oficial(self, norma):
        r = h.norma_impo(2019, "19850")
        assert (r["tipo"], r["numero"], r["anio"]) == ("Ley", "19850", 2019)
        assert "APROBACION DE LA ENMIENDA" in r["nombre"]
        assert r["publicacion"] == "09/01/2020"
        articulo = r["articulos"][0]
        assert articulo["numero"] == "1"
        assert articulo["texto"].startswith("Apruébase la Enmienda")
        assert articulo["url"] == "https://www.impo.com.uy/bases/leyes/19850-2019/1"
        assert "No resuelve vigencia" in r["nota"]

    def test_el_tipo_por_defecto_es_leyes(self, norma):
        h.norma_impo(2019, "19850")
        assert norma == [("leyes", 2019, "19850")]

    @pytest.mark.parametrize(
        "argumentos, motivo",
        [
            ({"anio": 1700, "numero": "1"}, "1830"),
            ({"anio": 2019, "numero": "19.850"}, "dígitos"),
        ],
    )
    def test_los_pedidos_incoherentes_se_rechazan(self, norma, argumentos, motivo):
        with pytest.raises(ValueError, match=motivo):
            h.norma_impo(**argumentos)

    def test_la_norma_se_sirve_de_la_copia_dentro_del_ttl(self, norma):
        h.norma_impo(2019, "19850")
        h.norma_impo(2019, "19850")
        assert norma == [("leyes", 2019, "19850")]

    def test_impo_no_publica_la_norma_y_lo_dice_con_el_motivo(self, norma_ausente):
        """No es una caída de la fuente: la respuesta prueba que esa norma no está publicada."""
        with pytest.raises(ValueError, match="IMPO no publica leyes 19999/2020"):
            h.norma_impo(2020, "19999")
        assert norma_ausente == [("leyes", 2020, "19999")]

    def test_la_ausencia_no_se_vuelve_a_pedir_dentro_del_ttl(self, norma_ausente):
        for _ in range(2):
            with pytest.raises(ValueError, match="no publica"):
                h.norma_impo(2020, "19999")
        assert norma_ausente == [("leyes", 2020, "19999")]

    def test_una_pagina_parecida_no_es_la_pagina_medida(self, monkeypatch):
        """El título solo no alcanza: la ausencia se reconoce por los bytes exactos medidos."""

        def bajar(destino, tipo: str, anio: int, nro: str):
            destino.write_bytes(b"<!DOCTYPE html><html><title>Ingreso - IMPO</title></html>")
            return destino

        monkeypatch.setattr(impo_normas, "descargar", bajar)
        with pytest.raises(ValueError, match="llegó HTML"):
            h.norma_impo(2020, "19999")

    def test_otra_pagina_html_no_prueba_que_la_norma_falte(self, monkeypatch):
        """Un corte o un mantenimiento devuelven HTML, pero no dicen que la norma no exista."""

        def bajar(destino, tipo: str, anio: int, nro: str):
            destino.write_bytes(b"<!DOCTYPE html><html><title>502 Bad Gateway</title></html>")
            return destino

        monkeypatch.setattr(impo_normas, "descargar", bajar)
        with pytest.raises(ValueError, match="llegó HTML"):
            h.norma_impo(2020, "19999")
