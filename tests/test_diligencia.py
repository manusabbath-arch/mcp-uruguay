"""`llamados_abiertos` and `debida_diligencia`, offline. ID numbers are computed here: the repo
versions none that passes the check digit."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest
from uydatos import arce_llamados, rupe, rut, sanciones, senaclaft_pep

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

CI = "1234567" + str(rut.dv_ci("1234567"))
BASE = next(f"21{n:06d}001"[:11] for n in range(1, 99) if rut.dv_rut(f"21{n:06d}001"[:11]) < 10)
RUT = BASE + str(rut.dv_rut(BASE))


def _item(n: int, cierre: str, objeto: str, organismo: str = "Ministerio de Ejemplo") -> str:
    return (
        f"<item><title>Compra Directa {n}/2026 - {organismo} | Unidad</title>"
        f"<description>{objeto}&lt;br/&gt; Recepción de ofertas hasta: {cierre}hs</description>"
        f"<link>https://www.comprasestatales.gub.uy/consultas/detalle/id/{n}</link></item>"
    )


@pytest.fixture
def arce(monkeypatch):
    pedidos: list = []
    items = [
        _item(1, "20/12/2026 10:00", "Reparación de cañerías"),
        _item(2, "15/12/2026 10:00", "Compra de papel"),
        _item(3, "01/12/2026 10:00", "Ya cerrado"),
    ]

    def falso(destino: Path, inciso=None) -> Path:
        pedidos.append(inciso)
        destino.write_text(f'<rss version="2.0"><channel>{"".join(items)}</channel></rss>', encoding="utf-8")
        return destino

    monkeypatch.setattr(arce_llamados, "descargar", falso)
    monkeypatch.setattr(cache, "ahora", lambda: datetime(2026, 12, 13, 12, 0, tzinfo=cache._zona()))
    return pedidos


def test_solo_lo_que_todavia_se_puede_ofertar_y_primero_lo_que_cierra_antes(arce):
    r = h.llamados_abiertos()
    assert [x["cierra"] for x in r["llamados"]] == ["2026-12-15T10:00", "2026-12-20T10:00"]
    assert r["total"] == 2


def test_filtra_por_texto_sin_tildes_y_por_fecha_de_cierre(arce):
    assert [x["objeto"] for x in h.llamados_abiertos(texto="canerias")["llamados"]] == ["Reparación de cañerías"]
    assert h.llamados_abiertos(cierra_antes="2026-12-15")["total"] == 1


def test_el_inciso_va_a_la_fuente_y_la_cantidad_recorta(arce):
    r = h.llamados_abiertos(inciso=3, cantidad=1)
    assert arce == [3]
    assert len(r["llamados"]) == 1 and r["total"] == 2


@pytest.fixture
def arce_organismos(monkeypatch):
    """Medido el 14/12/2026: `texto="Intendencia de Artigas"` traía dos llamados de Maldonado, porque el
    objeto nombraba la «Avenida Artigas». El filtro por organismo compara el organismo, no el texto.

    La copia se escribe con el mtime del instante burlado: el lector usa el mtime para saber de cuándo es la
    copia, y sin esto el test cambia de resultado con solo que pase el tiempo (pasó: verde el 18/12, rojo el
    21/12, porque el mtime real ya era posterior al `ahora` que burla el test de paginación).
    """
    ahora = datetime(2026, 12, 13, 12, 0, tzinfo=cache._zona())
    items = [
        _item(1, "20/12/2026 10:00", "Bacheo en Avenida Artigas", "Intendencia de Maldonado"),
        _item(2, "21/12/2026 10:00", "Compra de cemento", "Intendencia de Paysandú"),
        _item(3, "22/12/2026 10:00", "Compra de arena", "Intendencia de Paysandú"),
        _item(4, "23/12/2026 10:00", "Obra en calle Paysandú", "Intendencia de Montevideo"),
    ]

    def falso(destino: Path, inciso=None) -> Path:
        cuerpo = "".join(items) if inciso in (None, 3) else ""
        destino.write_text(f'<rss version="2.0"><channel>{cuerpo}</channel></rss>', encoding="utf-8")
        os.utime(destino, (ahora.timestamp(), ahora.timestamp()))
        return destino

    monkeypatch.setattr(arce_llamados, "descargar", falso)
    monkeypatch.setattr(cache, "ahora", lambda: datetime(2026, 12, 13, 12, 0, tzinfo=cache._zona()))


def test_el_organismo_se_compara_entero_y_sin_tildes(arce_organismos):
    r = h.llamados_abiertos(organismo="intendencia de paysandu")
    assert [x["id"] for x in r["llamados"]] == ["2", "3"]
    assert r["total"] == 2
    assert "Artigas" not in str(h.llamados_abiertos(organismo="Intendencia de Maldonado")["llamados"][0]["organismo"])


def test_un_organismo_sin_llamados_devuelve_cero_y_lo_avisa_con_parecidos(arce_organismos):
    r = h.llamados_abiertos(organismo="Intendencia de Artigas")
    assert r["total"] == 0 and r["llamados"] == []
    assert "Intendencia de Artigas" in r["aviso"] and "Intendencia de Maldonado" in r["aviso"]


def test_cada_llamado_trae_id_y_procedimiento(arce_organismos):
    x = h.llamados_abiertos(organismo="Intendencia de Paysandú")["llamados"][0]
    assert x["id"] == "2"
    assert x["procedimiento"] == "Compra Directa 2/2026"


def test_desde_pagina_y_siguiente_dice_donde_sigue(arce_organismos):
    primera = h.llamados_abiertos(cantidad=3)
    assert primera["siguiente"] == 3 and primera["total"] == 4
    resto = h.llamados_abiertos(cantidad=3, desde=primera["siguiente"])
    assert [x["id"] for x in resto["llamados"]] == ["4"] and resto["siguiente"] is None


def test_un_inciso_sin_llamados_lo_avisa(arce_organismos):
    r = h.llamados_abiertos(inciso=99999)
    assert r["total"] == 0 and "99999" in r["aviso"]
    assert "aviso" not in h.llamados_abiertos(inciso=3)


@pytest.mark.parametrize(
    "argumentos",
    [
        {"cantidad": 0},
        {"cantidad": 51},
        {"inciso": -1},
        # «15/12/2026» era el caso de origen, que solo aceptaba AAAA-MM-DD. En esta línea `_fecha` acepta
        # también DD/MM/AAAA («es como se escribe una fecha en Uruguay»), así que el valor inválido es un día
        # que no existe. El caso siguiente cubre la fecha ya pasada.
        {"cierra_antes": "32/12/2026"},
        {"cierra_antes": "2026-12-12"},
        {"desde": -1},
    ],
)
def test_un_argumento_fuera_de_rango_se_rechaza(arce, argumentos):
    with pytest.raises(ValueError):
        h.llamados_abiertos(**argumentos)


@pytest.fixture
def fuentes(monkeypatch):
    llamadas: list[str] = []

    def pep(documento):
        llamadas.append("pep")
        return {"figura": True, "cargos": [{"nombre": "N", "cargo": "C", "organismo": "O"}], "modificado": "2026-12-10"}

    def proveedor(documento, anio=None):
        llamadas.append("rupe")
        return {"figura": False, "proveedores": [], "mes": "2026-11"}

    def bajar(destino: Path, url=None) -> Path:
        llamadas.append("sanciones")
        destino.write_text("x", encoding="utf-8")
        return destino

    fila = {"razon_social": "EMPRESA", "rut": RUT, "fecha": datetime(2025, 3, 1).date(), "motivo": "M", "tipo": "T"}
    filas = [{**fila, "monto_ur": 5}, {**fila, "rut": None, "monto_ur": None}]
    monkeypatch.setattr(senaclaft_pep, "buscar", pep)
    monkeypatch.setattr(rupe, "buscar", proveedor)
    monkeypatch.setattr(sanciones, "descargar", bajar)
    monkeypatch.setattr(sanciones, "leer", lambda ruta: filas)
    return llamadas


def test_una_cedula_consulta_pep_y_rupe_y_no_sanciones(fuentes):
    r = h.debida_diligencia(CI)
    assert fuentes == ["pep", "rupe"]
    assert r["tipo_documento"] == "ci"
    assert r["pep"]["figura"] is True and r["pep"]["copia_del"] == "2026-12-10"
    assert r["proveedor_estado"]["figura"] is False and r["proveedor_estado"]["copia_del"] == "2026-11"
    assert r["sanciones_consumidor"]["aplica"] is False and r["sanciones_consumidor"]["figura"] is None


def test_un_rut_consulta_rupe_y_sanciones_y_dice_cuantas_no_se_pudieron_cruzar(fuentes):
    r = h.debida_diligencia(RUT)
    assert fuentes == ["rupe", "sanciones"]
    assert r["pep"]["aplica"] is False and r["pep"]["figura"] is None
    s = r["sanciones_consumidor"]
    assert s["figura"] is True and s["resoluciones_sin_rut_legible"] == 1
    assert s["detalle"] == [
        {"razon_social": "EMPRESA", "fecha": "2025-03-01", "motivo": "M", "tipo": "T", "monto_ur": 5}
    ]
    assert "última resolución" in r["nota"]


def test_una_fuente_caida_queda_sin_respuesta_y_no_como_limpia(fuentes, monkeypatch):
    def cae(documento):
        raise OSError(f"https://x/?q={documento}")

    monkeypatch.setattr(senaclaft_pep, "buscar", cae)
    r = h.debida_diligencia(CI)
    assert r["pep"]["consultado"] is False and r["pep"]["figura"] is None
    assert CI not in r["pep"]["motivo"]


def test_si_fallan_todas_es_un_error_y_no_lleva_el_documento(fuentes, monkeypatch):
    def cae(*a, **kw):
        raise OSError(f"https://x/?q={CI}")

    monkeypatch.setattr(senaclaft_pep, "buscar", cae)
    monkeypatch.setattr(rupe, "buscar", cae)
    with pytest.raises(OSError) as e:
        h.debida_diligencia(CI)
    assert CI not in str(e.value)


@pytest.mark.parametrize("malo", ["", "abc", "123", CI[:-1] + str((int(CI[-1]) + 1) % 10)])
def test_un_documento_invalido_no_llega_a_ninguna_fuente(fuentes, malo):
    with pytest.raises(ValueError):
        h.debida_diligencia(malo)
    assert fuentes == []


def test_ni_el_documento_ni_sus_datos_quedan_en_el_disco(fuentes, cache_temporal):
    h.debida_diligencia(CI)
    escritos = [p for p in cache_temporal.rglob("*") if p.is_file()]
    assert not any(CI in p.read_bytes().decode("utf-8", "replace") or CI in p.name for p in escritos)


def test_sin_coincidencia_y_con_rut_ilegibles_no_es_un_no(fuentes, monkeypatch):
    """1.738 of 1.835 rows carry an unreadable RUT (2026-12-13): an empty match proves nothing."""
    fila = {"razon_social": "OTRA", "rut": None, "fecha": datetime(2025, 3, 1).date(), "motivo": "M", "tipo": "T"}
    monkeypatch.setattr(sanciones, "leer", lambda ruta: [{**fila, "monto_ur": None}])
    s = h.debida_diligencia(RUT)["sanciones_consumidor"]
    assert s["consultado"] is True and s["figura"] is None and s["detalle"] == []
    assert "no concluyente" in s["motivo"] and "1 de 1" in s["motivo"]


def test_la_razon_social_encuentra_las_resoluciones_con_rut_ilegible(fuentes, monkeypatch):
    """La respuesta decía «buscá por razón social» y ninguna herramienta lo permitía (auditoría, 14/12/2026).
    Una coincidencia por nombre no es prueba: `figura` sigue en null y las filas van aparte."""
    fila = {"rut": None, "fecha": datetime(2025, 3, 1).date(), "motivo": "M", "tipo": "Multa", "monto_ur": 10}
    filas = [{**fila, "razon_social": "CONSTRUCTORA SUR S.A."}, {**fila, "razon_social": "OTRA SRL"}]
    monkeypatch.setattr(sanciones, "leer", lambda ruta: filas)
    s = h.debida_diligencia(RUT, razon_social="constructora sur")["sanciones_consumidor"]
    assert s["figura"] is None
    assert [c["razon_social"] for c in s["coincidencias_por_razon_social"]] == ["CONSTRUCTORA SUR S.A."]
    assert "razón social" in s["motivo"]


def test_sin_razon_social_no_hay_coincidencias_por_nombre(fuentes):
    assert "coincidencias_por_razon_social" not in h.debida_diligencia(RUT)["sanciones_consumidor"]


def test_la_razon_social_con_cedula_se_rechaza(fuentes):
    with pytest.raises(ValueError, match="RUT"):
        h.debida_diligencia(CI, razon_social="X")


@pytest.mark.parametrize("largo", [9, 10, 11, 13])
def test_un_largo_que_no_es_ni_rut_ni_cedula_lo_dice(fuentes, largo):
    """Con 11 dígitos (un RUT al que le falta uno) el error hablaba solo de cédulas."""
    with pytest.raises(ValueError) as e:
        h.debida_diligencia("2" * largo)
    assert "12" in str(e.value) and "7 u 8" in str(e.value) and str(largo) in str(e.value)
    assert fuentes == []


def test_la_pagina_siguiente_no_pierde_un_llamado_si_otro_vence_en_el_medio(arce_organismos, monkeypatch):
    """Revisión del PR #70: con A, B y C y cantidad=2, si A vencía antes de pedir la segunda página, las
    posiciones se corrían y C se perdía. Las posiciones son las de la copia; lo vencido se saca de la página."""
    # La consulta y el TTL deben compartir reloj con el mtime de la copia simulada.
    # Las dos páginas se piden dentro de la vigencia de esa misma copia.
    reloj = [datetime(2026, 12, 20, 9, 50, tzinfo=cache._zona())]
    monkeypatch.setattr(cache, "ahora", lambda: reloj[0])
    monkeypatch.setattr(cache.time, "time", lambda: reloj[0].timestamp())
    descargar = arce_llamados.descargar
    bajadas = []

    def copia_fechada(destino, inciso=None):
        ruta = descargar(destino, inciso)
        instante = reloj[0].timestamp()
        os.utime(ruta, (instante, instante))
        bajadas.append(instante)
        return ruta

    monkeypatch.setattr(arce_llamados, "descargar", copia_fechada)
    primera = h.llamados_abiertos(cantidad=2)
    assert [x["id"] for x in primera["llamados"]] == ["1", "2"] and primera["siguiente"] == 2
    # Vence el 1 (cierra a las 10:00) antes de pedir la segunda página de la misma copia.
    reloj[0] = datetime(2026, 12, 20, 10, 5, tzinfo=cache._zona())
    segunda = h.llamados_abiertos(cantidad=2, desde=primera["siguiente"])
    assert [x["id"] for x in segunda["llamados"]] == ["3", "4"]
    assert segunda["total"] == 3 and segunda["siguiente"] is None
    assert len(bajadas) == 1
