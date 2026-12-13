"""`agenda_comisiones` y `comision_parlamentaria`, sin red: se reemplaza `uydatos.red` y corren los lectores."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from uydatos import red

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h


def _cat(codigo, nombre, cese=""):
    return {"Codigo": str(codigo), "Comision": nombre, "Tipo": "Permanente", "Creacion": "1985-01-01", "Cese": cese}


def _cit(codigo, nombre, fecha, anulada="0"):
    return {
        "Cms_Codigo": str(codigo),
        "Cms_Nombre": nombre,
        "FechaHora": f"{fecha}:00-0300",
        "CC_Anulada": anulada,
        "Sala": "SALA 8",
        "link_citacion": f"http://parlamento.gub.uy/camarasycomisiones/representantes/comisiones/{codigo}/comision-citaciones/9",
    }


ACTAS = """<div class="comision-actuacion-wrapper">
<div class="actuacion-item"><span class="fw-bold">Martes, Diciembre 8, 2026 - 09:00 - 10:00</span>
<span class="badge">Acta N° 2</span><div><span class="text-uppercase fw-semibold">Asuntos entrados:</span>
<ul><li><span class="fw-semibold">NOTA |</span><a href="/documentosyleyes/ficha-asunto/5">Una gremial pide audiencia por
los perros.</a></li></ul></div></div>
<div class="actuacion-item"><span class="fw-bold">Martes, Diciembre 1, 2026 - 09:00 - 10:00</span>
<span class="badge">Acta N° 1</span><div><span class="text-uppercase fw-semibold">Temas tratados:</span>
<p>Se trató el presupuesto.</p></div></div>
<div>Mostrando <strong>2</strong> de <strong>2</strong> resultados</div></div>"""


@pytest.fixture
def parlamento(monkeypatch):
    pedidos: list[str] = []

    def pedir(url, **kw):
        pedidos.append(url)
        if "general/json" in url:
            filas = (
                [
                    _cat(212, "GANADERIA, AGRICULTURA Y PESCA"),
                    _cat(73, "ASUNTOS INTERNACIONALES"),
                    _cat(9, "GANADOS VIEJA", "1991-01-01"),
                ]
                if "=D" in url
                else [_cat(354, "AMBIENTE")]
            )
            return json.dumps(filas).encode()
        if "datos-abiertos/actividad/json" in url:
            filas = (
                [
                    _cit(212, "GANADERIA, AGRICULTURA Y PESCA", "2026-12-15T10:00"),
                    _cit(73, "ASUNTOS INTERNACIONALES", "2026-12-14T09:00", "1"),
                ]
                if "Cpo_Codigo=D" in url
                else []
            )
            return json.dumps(filas).encode()
        if "comision-citaciones" in url:
            return b'<div class="views-field-OrdenDelDia"><p class="field-content">1.- PERROS. (C/1/2026).</p></div>'
        if url.endswith("/ficha"):
            ficha = "<div>Tipo de Comisión</div><div>PERMANENTE</div>"
            return (ficha + "<div>Correo Electrónico:</div><div>prueba@example.invalid</div>").encode()
        if url.endswith("/actividad/export/json"):
            base = {"Tipo": "PROYECTO DE LEY", "Iniciantes": "", "Destinado": "", "Última actuación": ""}
            return json.dumps(
                [
                    {**base, "Código asunto": 1, "Título": "Perros potencialmente peligrosos", "Carpeta": "1/2026"},
                    {**base, "Código asunto": 2, "Título": "Riego", "Carpeta": "2/2026"},
                ]
            ).encode()
        if url.endswith("/actuacion"):
            return ACTAS.encode()
        return b'<div data-comision-tab-url="/comisiones/ajax/777/ficha"></div>'

    monkeypatch.setattr(red, "pedir", pedir)
    monkeypatch.setattr(cache, "ahora", lambda: datetime(2026, 12, 13, 12, 0, tzinfo=cache._zona()))
    monkeypatch.setattr(cache, "hoy", lambda: datetime(2026, 12, 13).date())
    return pedidos


def test_la_agenda_por_defecto_son_los_proximos_catorce_dias_de_las_dos_camaras(parlamento):
    r = h.agenda_comisiones()
    assert (r["desde"], r["hasta"]) == ("2026-12-13", "2026-12-27")
    assert [(c["fecha_hora"], c["camara"], c["anulada"]) for c in r["citaciones"]] == [
        ("2026-12-14T09:00", "diputados", True),
        ("2026-12-15T10:00", "diputados", False),
    ]


def test_la_agenda_filtra_por_comision_sin_tildes(parlamento):
    r = h.agenda_comisiones(camara="diputados", texto="ganadería")
    assert [c["comision_codigo"] for c in r["citaciones"]] == [212]


@pytest.mark.parametrize(
    "argumentos",
    [
        {"camara": "asamblea"},
        {"desde": "2026-12-01", "hasta": "2027-12-01"},
        {"desde": "2026-12-02", "hasta": "2026-12-01"},
    ],
)
def test_la_agenda_rechaza_lo_que_no_puede_responder(parlamento, argumentos):
    with pytest.raises(ValueError):
        h.agenda_comisiones(**argumentos)


def test_una_comision_trae_como_participar_y_que_se_trata(parlamento):
    r = h.comision_parlamentaria("ganaderia", "diputados")
    assert r["codigo"] == 212 and r["correo"] == "prueba@example.invalid"
    assert r["proximas_citaciones"] == [
        {
            "fecha_hora": "2026-12-15T10:00",
            "sala": "SALA 8",
            "orden_del_dia": "1.- PERROS. (C/1/2026).",
            "url": "https://parlamento.gub.uy/camarasycomisiones/representantes/comisiones/212/comision-citaciones/9",
        }
    ]
    assert r["asuntos_total"] == 2 and len(r["actas"]) == 2


def test_con_texto_quedan_solo_los_asuntos_y_actas_que_lo_nombran(parlamento):
    r = h.comision_parlamentaria("212", "diputados", texto="perros")
    assert [a["asunto"] for a in r["asuntos_en_estudio"]] == [1] and r["asuntos_total"] == 1
    assert [a["acta"] for a in r["actas"]] == [2]


def test_solo_entran_las_comisiones_vigentes_y_un_nombre_ambiguo_las_lista(parlamento):
    with pytest.raises(ValueError, match="ASUNTOS INTERNACIONALES"):
        h.comision_parlamentaria("a", "diputados")
    with pytest.raises(ValueError, match="ninguna"):
        h.comision_parlamentaria("ganados vieja", "diputados")
