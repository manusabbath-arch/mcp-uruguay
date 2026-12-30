from mcp_uruguay import contrato


def test_el_periodo_historico_no_avanza_con_la_descarga(monkeypatch):
    sello = "2026-12-30T00:15-03:00"
    historica = contrato.Cita("ose", periodo="2024-T1", publicado="2025-02-10", bajado=sello)
    otra = contrato.Cita("inia")
    monkeypatch.setitem(contrato.ESPECIFICACIONES, "prueba", lambda *_: [historica, otra])
    a, b = contrato.completar("prueba", {"bajado": sello}, {}, [])
    assert (a["periodo"], a["publicado"], a["bajado"]) == ("2024-T1", "2025-02-10", sello)
    assert a["descargado"] == sello
    assert b["bajado"] is None and b["faltantes"]["bajado"]


def test_sin_sello_no_se_infiere_de_la_publicacion():
    (bloque,) = contrato.completar("cotizacion", {"fecha_cotizacion": "2020-02-03"}, {}, [])
    assert bloque["bajado"] is None and bloque["faltantes"]["bajado"]
