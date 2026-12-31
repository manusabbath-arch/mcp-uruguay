"""`mcp-uruguay --precalentar`: una fuente que falla no frena a las demás, y lo ya caído no es un error."""

from __future__ import annotations

import sys

import pytest

from mcp_uruguay import guias, precalentar
from mcp_uruguay import herramientas as h


def _correr(tareas, conjunto=None):
    lineas: list[str] = []
    codigo = precalentar.precalentar(tareas, salida=lineas.append, conjunto=conjunto)
    return codigo, lineas


def test_todo_anda_y_termina_en_cero():
    codigo, lineas = _correr([("a", lambda: 1), ("b", lambda: 2)])
    assert codigo == 0
    assert "[1/2] a: listo" in lineas[1] and "[2/2] b: listo" in lineas[2]
    assert lineas[-1].startswith("2 listas")


def test_una_fuente_que_falla_no_frena_a_las_demas_y_el_codigo_es_uno():
    def rota():
        raise OSError("sin red")

    ejecutadas = []
    codigo, lineas = _correr([("a", rota), ("b", lambda: ejecutadas.append("b"))])
    assert codigo == 1
    assert ejecutadas == ["b"]
    assert "a: FALLÓ" in lineas[1] and "sin red" in lineas[1]
    assert "1 listas, 1 con error" in lineas[-1]


def test_una_fuente_ya_declarada_caida_no_hace_fallar_el_comando(monkeypatch):
    def caida():
        raise ValueError("403")

    monkeypatch.setitem(guias.CAIDAS, "leyes", "bloqueada")
    codigo, lineas = _correr([("leyes", caida), ("b", lambda: 1)])
    assert codigo == 0
    assert "ya estaba declarada caída" in lineas[1]
    assert "1 caídas conocidas" in lineas[-1]


def test_con_conjunto_una_falla_ajena_se_informa_pero_no_bloquea():
    def rota():
        raise OSError("sin red")

    codigo, lineas = _correr([("ipc_argentina", rota), ("clima", lambda: 1)], conjunto="pesados")
    assert codigo == 0
    assert "[1/2] ipc_argentina: FALLÓ" in lineas[1] and "sin red" in lineas[1]
    assert "1 listas, 1 con error" in lineas[-1]


def test_con_conjunto_una_falla_del_snapshot_hace_fallar_el_comando():
    def rota():
        raise OSError("sin red")

    codigo, lineas = _correr([("calidad_agua", rota), ("leyes", lambda: 1)], conjunto="pesados")
    assert codigo == 1
    assert "[1/2] calidad_agua: FALLÓ" in lineas[1] and "sin red" in lineas[1]
    assert "[2/2] leyes: listo" in lineas[2]
    assert "1 listas, 1 con error" in lineas[-1]


def test_con_conjunto_una_caida_conocida_del_snapshot_tampoco_sube_el_snapshot(monkeypatch):
    def rota():
        raise ValueError("403")

    monkeypatch.setitem(guias.CAIDAS, "clima", "caída declarada")
    codigo, lineas = _correr([("clima", rota)], conjunto="pesados")
    assert codigo == 1
    assert "ya estaba declarada caída" in lineas[1]


def test_el_conjunto_usa_la_lista_pesados_de_snapshot(monkeypatch):
    from mcp_uruguay import snapshot

    monkeypatch.setitem(snapshot.CONJUNTOS, "pesados", ("solo_esta/",))
    assert snapshot.es_fuente_del_conjunto("solo_esta", "pesados")
    assert not snapshot.es_fuente_del_conjunto("ose", "pesados")

    def rota():
        raise OSError("sin red")

    codigo, _ = _correr([("calidad_agua", rota)], conjunto="pesados")
    assert codigo == 0


def test_un_error_que_no_es_de_fuente_no_se_traga():
    """Un bug de este servidor (no un error de red ni un valor rechazado) tiene que verse, no resumirse."""

    def bug():
        raise KeyError("x")

    with pytest.raises(KeyError):
        _correr([("a", bug)])


def test_cada_tarea_apunta_a_una_herramienta_que_existe():
    """Si se renombra una herramienta, el precalentado no puede quedar llamando a la vieja."""
    for nombre, _ in precalentar._tareas():
        assert callable(getattr(h, nombre)), nombre


def test_main_con_precalentar_corre_y_termina_sin_levantar_el_servidor(monkeypatch):
    from mcp_uruguay import servidor

    monkeypatch.setattr(sys, "argv", ["mcp-uruguay", "--precalentar"])
    monkeypatch.setattr(precalentar, "precalentar", lambda: 0)
    monkeypatch.setattr(servidor.servidor, "run", lambda: pytest.fail("no debe levantar el servidor"))
    with pytest.raises(SystemExit) as salida:
        servidor.main()
    assert salida.value.code == 0


def test_precalienta_las_elecciones_y_las_capas_que_tardan_mas_de_50_segundos_en_frio():
    """Medido el 2026-11-27 con `scripts/sonda.py`: `resultados_electorales` (53 s, CSV de hasta
    21 MB por elección) y las capas de `ubicar_punto` (dos GeoJSON de 4,7 MB) no estaban en el
    precalentado. Claude Desktop y Cursor cortan a los ~60 s aunque haya avisos de progreso."""
    from uydatos import elecciones

    nombres = [n for n, _ in precalentar._tareas()]
    assert nombres.count("resultados_electorales") == len(elecciones.ELECCIONES)
    assert "ubicar_punto" in nombres


def test_main_con_precalentar_con_conjunto_pasa_el_conjunto(monkeypatch):
    from mcp_uruguay import servidor

    monkeypatch.setattr(sys, "argv", ["mcp-uruguay", "--precalentar", "--conjunto", "pesados"])
    vistos = []
    monkeypatch.setattr(precalentar, "precalentar", lambda **kw: vistos.append(kw) or 0)
    monkeypatch.setattr(servidor.servidor, "run", lambda: pytest.fail("no debe levantar el servidor"))
    with pytest.raises(SystemExit) as salida:
        servidor.main()
    assert salida.value.code == 0
    assert vistos == [{"conjunto": "pesados"}]


def test_precalentar_piloto_ejecuta_sus_tareas_sin_salir_a_la_red(monkeypatch):
    """El piloto: las tres de Salto, tres de cotizaciones y el kit del contador. Se parchean todas:
    si una se escapa, el test sale al BCU y el rojo depende de que la fuente conteste."""
    from mcp_uruguay import servidor

    monkeypatch.setattr(sys, "argv", ["mcp-uruguay", "--precalentar-piloto"])
    llamadas = []
    for nombre in (
        "clima",
        "calidad_agua",
        "nivel_rio",
        "cotizacion",
        "cotizacion_mensual",
        "pesos_constantes",
        "vencimientos_dgi",
        "tasas_dgi",
    ):
        monkeypatch.setattr(h, nombre, lambda *args, nombre=nombre, **kwargs: llamadas.append((nombre, args)))
    with pytest.raises(SystemExit) as salida:
        servidor.main()
    assert salida.value.code == 0
    assert [n for n, _ in llamadas] == [
        "clima",
        "calidad_agua",
        "nivel_rio",
        "cotizacion",
        "cotizacion_mensual",
        "pesos_constantes",
        "vencimientos_dgi",
        *["tasas_dgi"] * 3,
    ]
    assert llamadas[-1] == ("tasas_dgi", ("reducida",))
    assert llamadas[0] == ("clima", ())
    assert llamadas[1] == ("calidad_agua", ("Salto",))
    assert llamadas[2] == ("nivel_rio", ("Salto",))
