"""`mcp-uruguay --precalentar`: una fuente que falla no frena a las demás, y lo ya caído no es un error."""

from __future__ import annotations

import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from mcp_uruguay import guias, precalentar, superficie
from mcp_uruguay import herramientas as h


def _correr(tareas):
    lineas: list[str] = []
    codigo = precalentar.precalentar(tareas, salida=lineas.append)
    return codigo, lineas


def test_todo_anda_y_termina_en_cero():
    codigo, lineas = _correr([("a", lambda: 1), ("b", lambda: 2)])
    assert codigo == 0
    assert "[1/2] a: listo" in lineas[1] and "[2/2] b: listo" in lineas[2]
    assert lineas[-1].startswith("2 listas")


@pytest.mark.parametrize("opcion", ["--precalentar", "--precalentar-piloto"])
def test_la_cli_muestra_el_progreso_antes_de_terminar_con_stdout_redirigido(tmp_path, monkeypatch, opcion):
    monkeypatch.delenv("PYTHONUNBUFFERED", raising=False)
    monkeypatch.delenv("MCP_URUGUAY_SNAPSHOT_URL", raising=False)
    ruta = tmp_path / "progreso.log"
    codigo = """
import sys
from pathlib import Path
from mcp_uruguay import precalentar, servidor

ruta = Path(sys.argv.pop(1))

def siguiente():
    progreso = ruta.read_text(encoding=sys.stdout.encoding)
    if '[1/2] primera: listo' not in progreso:
        raise RuntimeError('la primera tarea no llegó al log antes de la segunda')

tareas = lambda: [('primera', lambda: None), ('siguiente', siguiente)]
precalentar._tareas = precalentar.tareas_piloto = tareas
servidor.main()
"""
    with ruta.open("wb") as log:
        resultado = subprocess.run(
            [sys.executable, "-c", codigo, str(ruta), opcion], stdout=log, stderr=subprocess.PIPE, timeout=30
        )
    assert resultado.returncode == 0, resultado.stderr.decode(errors="replace")
    assert b"[2/2] siguiente: listo" in ruta.read_bytes()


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


def test_un_error_que_no_es_de_fuente_no_se_traga():
    """Un bug de este servidor (no un error de red ni un valor rechazado) tiene que verse, no resumirse."""

    def bug():
        raise KeyError("x")

    with pytest.raises(KeyError):
        _correr([("a", bug)])


def test_cada_tarea_apunta_a_una_herramienta_que_existe():
    """Si se renombra una herramienta, el precalentado no puede quedar llamando a la vieja."""
    for plan in (precalentar._tareas(), precalentar.tareas_piloto()):
        for nombre, _ in plan:
            assert nombre in superficie.CATALOGO
            assert callable(getattr(h, nombre)), nombre


def test_la_matriz_documenta_una_decision_por_herramienta_y_coincide_con_los_planes():
    ruta = Path(__file__).resolve().parents[1] / "docs" / "cobertura-precalentar.md"
    assert ruta.is_file(), "falta la matriz de cobertura de --precalentar"
    decisiones = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.startswith("| `"):
            continue
        nombre, decision, local, piloto, motivo = (campo.strip() for campo in linea.strip("|").split("|"))
        nombre = nombre.strip("`")
        assert nombre not in decisiones, nombre
        assert motivo, nombre
        assert decision in ({"Mantener", "Sumar"} if int(local) else {"No"}), nombre
        decisiones[nombre] = (int(local), int(piloto))

    assert decisiones.keys() == superficie.CATALOGO.keys()
    local = Counter(nombre for nombre, _ in precalentar._tareas())
    piloto = Counter(nombre for nombre, _ in precalentar.tareas_piloto())
    assert decisiones == {nombre: (local[nombre], piloto[nombre]) for nombre in superficie.CATALOGO}


def test_precalienta_la_ventana_historica_por_defecto_de_salto(monkeypatch):
    llamadas = []
    monkeypatch.setattr(h, "nivel_rio_comparado", lambda: llamadas.append("Salto"))
    tareas = [(n, tarea) for n, tarea in precalentar._tareas() if n == "nivel_rio_comparado"]
    assert len(tareas) == 1
    assert _correr(tareas)[0] == 0
    assert llamadas == ["Salto"]


def test_main_con_precalentar_corre_y_termina_sin_levantar_el_servidor(monkeypatch):
    from mcp_uruguay import servidor

    monkeypatch.setattr(sys, "argv", ["mcp-uruguay", "--precalentar"])
    monkeypatch.setattr(precalentar, "precalentar", lambda tareas=None: 0)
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


def test_precalentar_piloto_ejecuta_sus_tareas_sin_salir_a_la_red(monkeypatch):
    """El piloto: las tres de Salto y el kit del contador. Se parchean todas: si una se escapa, el
    test sale a la red y el rojo depende de que la fuente conteste. Las del BCU no están en el
    piloto (#134): `test_ninguna_herramienta...` lo exige."""
    from mcp_uruguay import servidor

    monkeypatch.setattr(sys, "argv", ["mcp-uruguay", "--precalentar-piloto"])
    llamadas = []
    for nombre in superficie.CATALOGO:
        if callable(getattr(h, nombre, None)):
            monkeypatch.setattr(
                h, nombre, lambda *args, nombre=nombre, **kwargs: llamadas.append((nombre, args, kwargs))
            )
    with pytest.raises(SystemExit) as salida:
        servidor.main()
    assert salida.value.code == 0
    assert llamadas == [
        ("clima", (), {}),
        ("calidad_agua", ("Salto",), {}),
        ("nivel_rio", ("Salto",), {}),
        ("vencimientos_dgi", (), {}),
        ("tasas_dgi", ("mora",), {}),
        ("tasas_dgi", ("facilidades",), {}),
        ("tasas_dgi", ("reducida",), {}),
    ]
