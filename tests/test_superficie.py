"""La superficie del servidor: completa, núcleo con búsqueda, y módulos.

El núcleo existe para el cliente que no difiere las definiciones solo: publica las herramientas de uso más
frecuente y deja el resto detrás de `buscar_herramientas` y `usar_herramienta`. Lo que no puede pasar es que
llamar por el camino largo dé otra cosa que llamar por el corto.
"""

from __future__ import annotations

import json

import pytest
from mcp import Client

from mcp_uruguay import guias
from mcp_uruguay import superficie as sup
from mcp_uruguay.servidor import _ENTRADAS, _ficha, construir_servidor, servidor

pytestmark = pytest.mark.anyio

META = {"buscar_herramientas", "usar_herramienta"}


async def _nombres(s) -> set[str]:
    async with Client(s) as c:
        return {t.name for t in (await c.list_tools()).tools}


async def _tamano(s) -> int:
    async with Client(s) as c:
        tools = (await c.list_tools()).tools
    return sum(len(json.dumps(t.model_dump(exclude_none=True), ensure_ascii=False)) for t in tools)


def test_cada_herramienta_tiene_su_modulo_y_ninguna_sobra():
    assert set(sup.CATALOGO) == set(_ENTRADAS)


def test_el_nucleo_son_herramientas_que_existen_y_sin_repetir():
    assert set(sup.NUCLEO) <= set(_ENTRADAS)
    assert len(set(sup.NUCLEO)) == len(sup.NUCLEO)


async def test_la_superficie_completa_es_la_de_siempre():
    assert await _nombres(construir_servidor("completa")) == await _nombres(servidor) == set(_ENTRADAS)


async def test_el_nucleo_publica_sus_herramientas_y_las_dos_de_busqueda():
    assert await _nombres(construir_servidor("nucleo")) == set(sup.NUCLEO) | META


async def test_el_nucleo_pesa_mucho_menos_que_la_superficie_completa():
    """Medido el 09/12/2026: 80.212 la completa, 29.957 el núcleo. Si el núcleo crece, que sea a propósito.

    10/12/2026: 101.782 la completa y 31.806 el núcleo. Los 806 de más son de `clima`, que está en el núcleo:
    la agregación por mes y por año suma un enum y el tipo de una fila por período. Lo demás que creció
    (IPC, elecciones, diagnóstico) es de herramientas que el núcleo no publica.

    10/12/2026: 102.120 la completa y 32.112 el núcleo: otros 306 de `compras_estado`, que también está en el
    núcleo, por `rubro` y el `catalogo` de cada ítem. El núcleo creció 1.115 caracteres en el día; si sigue
    así, la poda pasa a ser la herramienta que sale del núcleo, no el tope.

    El tope es el del peor caso entre versiones: el núcleo es 32 caracteres más grande en 3.10 a 3.12 que en
    3.13 (el docstring viejo conserva sangría). Medir con `uv run --python 3.10 ...` o mirar el CI, no solo el
    intérprete de la máquina: con el número de 3.13 tres de los cinco trabajos de CI fallaron una vez.

    11/12/2026: 102.512 la completa y **32.536** el núcleo en 3.10, por `ultimo` en dos herramientas,
    `consultar_version` y el `catalogo` de compras: las cuatro están en el núcleo. En un día creció 1.507
    caracteres.

    11/12/2026: **29.588** el núcleo, tras sacar `diagnostico` de la superficie chica (sigue en el servidor:
    se llama con `usar_herramienta`). Su propia guía la describe como herramienta de depuración, y pesaba
    2.948 de los 32.536. No se tocó ninguna de las que cubren una pregunta diaria.

    14/12/2026: **30.042** el núcleo (+454): `total_depurado`, `items_depurados` y la referencia de precio
    de `mayores_items` en `compras_estado`, que está en el núcleo. Es la prioridad 1 del informe v0.19:
    sin ese campo, los totales anuales de la ARCE no sirven para comparar.

    14/12/2026: **30.166** el núcleo (+124): la cotización del día en `cotizacion` y la esquina ambigua en
    `geocodificar_direccion`, las dos en el núcleo. Mismo informe, prioridades altas.

    14/12/2026: **30.195** el núcleo (+29): la descripción de `clima` dice tmax y tmin, que es lo que
    devuelve. Mismo informe, hallazgos bajos.

    14/12/2026: **30.256** el núcleo (+61): `parcial` en el día y `hasta` en la cobertura de `nivel_rio`.
    El día en curso ya no espera las lecturas que no ocurrieron.

    14/12/2026: **33.219** el núcleo (+2.963) por `senales` y `avisos` de `compras_estado`: concentración de
    proveedores, modalidad por proceso y por adjudicación, el aviso estructurado y su descripción. Prioridad
    1 del plan de compras; los tipos nuevos llevan el detalle en comentarios y una sola línea de docstring,
    que es lo que viaja al esquema (en la clase costaban 3.800 caracteres más).

    14/12/2026: **34.192** el núcleo (+973) por `senales.por_organismo`: el ranking de concentración y falta
    de modalidad por organismo. Es la pregunta de la auditoría —dónde mirar primero— sin pedir organismo por
    organismo, y va por importe, no por concentración.

    14/12/2026: **34.615** el núcleo (+423) por `senales.umbrales`: los dos porcentajes de aviso y el mínimo
    de procesos viajan en la respuesta. El consumidor clasifica cada fila del ranking con el mismo criterio
    que el servidor, sin leer la documentación.
    """
    completa, nucleo = await _tamano(construir_servidor("completa")), await _tamano(construir_servidor("nucleo"))
    assert nucleo <= 34_615, nucleo
    assert nucleo < completa * 0.45, (nucleo, completa)


async def test_las_herramientas_de_busqueda_son_de_solo_lectura():
    async with Client(construir_servidor("nucleo")) as c:
        meta = {t.name: t for t in (await c.list_tools()).tools if t.name in META}
    assert all(t.annotations.read_only_hint and not t.annotations.destructive_hint for t in meta.values())
    assert all(t.input_schema.get("additionalProperties") is False for t in meta.values())


async def test_las_instrucciones_del_nucleo_dicen_como_llegar_al_resto():
    async with Client(construir_servidor("nucleo")) as c:
        texto = c.instructions or ""
    assert "buscar_herramientas" in texto and "usar_herramienta" in texto
    async with Client(construir_servidor("completa")) as c:
        assert "usar_herramienta" not in (c.instructions or "")


async def test_las_guias_se_publican_igual_en_el_nucleo():
    async with Client(construir_servidor("nucleo")) as c:
        prompts = {p.name for p in (await c.list_prompts()).prompts}
        recursos = {str(r.uri) for r in (await c.list_resources()).resources}
    assert prompts == set(guias.PROMPTS) and recursos == set(guias.RECURSOS)


# --- el buscador --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("pregunta, esperada", [(p, h) for p, (h, _) in guias.ELEGIR.items()])
def test_el_buscador_pone_la_herramienta_de_uru_elegir_entre_las_tres_primeras(pregunta, esperada):
    """`uru://elegir` es la tabla de qué herramienta responde cada pregunta: el buscador tiene que coincidir."""
    fichas = {n: _ficha(n) for n in _ENTRADAS}
    assert esperada in [n for n, _ in sup.buscar(pregunta, fichas, limite=3)]


def test_el_buscador_acierta_en_primer_lugar_casi_siempre():
    fichas = {n: _ficha(n) for n in _ENTRADAS}
    primeras = [sup.buscar(p, fichas, limite=1)[0][0] == h for p, (h, _) in guias.ELEGIR.items()]
    assert sum(primeras) >= len(primeras) - 1, primeras


@pytest.mark.parametrize("consulta", ["cotización del dólar", "COTIZACION DEL DOLAR", "cotizacion dolares"])
def test_la_busqueda_no_depende_de_tildes_mayusculas_ni_plural(consulta):
    fichas = {n: _ficha(n) for n in _ENTRADAS}
    assert sup.buscar(consulta, fichas, limite=1)[0][0] == "cotizacion"


def test_una_palabra_corta_no_coincide_con_el_comienzo_de_otra_distinta():
    """«importar» no es «impo» (el sitio de leyes): con prefijos de 4 letras una pregunta de nafta iba a `leyes`."""
    assert not sup._coinciden("importar", "impo") and not sup._coinciden("impo", "importar")
    assert sup._coinciden("dolar", "dolares") and sup._coinciden("ano", "anos")
    fichas = {n: _ficha(n) for n in _ENTRADAS}
    primeras = [n for n, _ in sup.buscar("cuánto cuesta importar nafta", fichas, limite=2)]
    assert set(primeras) == {"paridad_combustibles", "combustible_ancap"}


def test_una_consulta_sin_palabras_utiles_no_devuelve_nada_en_vez_de_inventar():
    fichas = {n: _ficha(n) for n in _ENTRADAS}
    assert sup.buscar("¿y el de la?", fichas) == [] and sup.buscar("zzzz", fichas) == []


def test_el_empate_se_resuelve_por_nombre_y_el_orden_es_estable():
    fichas = {"b_tool": "mismo texto", "a_tool": "mismo texto"}
    assert [n for n, _ in sup.buscar("texto", fichas)] == ["a_tool", "b_tool"]


async def test_buscar_herramientas_devuelve_nombre_argumentos_y_si_esta_publicada():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("buscar_herramientas", {"consulta": "cuánto cuesta importar nafta"})
    assert not r.is_error
    primera = r.structured_content["encontradas"][0]
    assert primera["nombre"] in {"paridad_combustibles", "combustible_ancap"}
    otra = next(e for e in r.structured_content["encontradas"] if e["nombre"] == "paridad_combustibles")
    assert otra["publicada"] is False and "properties" in otra["argumentos"]
    assert "title" not in json.dumps(otra["argumentos"]["properties"].get("producto", {}))


async def test_buscar_sin_consulta_lista_todo_por_modulo():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("buscar_herramientas", {})
    assert r.structured_content["total"] == len(_ENTRADAS)
    assert "feriados" in r.structured_content["modulos"]["utilidades"]


@pytest.mark.parametrize("argumentos", [{"cantidad": 0}, {"cantidad": 11}, {"modulo": "no_existe"}])
async def test_buscar_rechaza_lo_que_no_tiene_sentido_con_motivo(argumentos):
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("buscar_herramientas", {"consulta": "dolar", **argumentos})
    assert r.is_error and r.content[0].text.strip()


# --- usar_herramienta: el camino largo da lo mismo que el corto ----------------------------------------------


async def test_usar_una_herramienta_da_lo_mismo_que_llamarla_directo():
    """`semana` no sale a la red: se puede comparar byte a byte. `bajado` y `procedencia` no aplican."""
    async with Client(servidor) as c:
        directa = await c.call_tool("semana", {"fecha": "2026-10-09"})
    async with Client(construir_servidor("nucleo")) as c:
        larga = await c.call_tool("usar_herramienta", {"nombre": "semana", "argumentos": {"fecha": "2026-10-09"}})
    assert not larga.is_error
    assert larga.structured_content == directa.structured_content
    assert larga.content[0].text == directa.content[0].text


async def test_usar_herramienta_rechaza_un_argumento_que_la_herramienta_no_declara():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("usar_herramienta", {"nombre": "semana", "argumentos": {"fecha": "2026-10-09", "x": 1}})
    assert r.is_error and "x" in r.content[0].text


async def test_usar_herramienta_conserva_el_motivo_de_un_rechazo_del_lector():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("usar_herramienta", {"nombre": "semana", "argumentos": {"fecha": "2026-13-45"}})
    assert r.is_error and "AAAA-MM-DD" in r.content[0].text


async def test_usar_una_herramienta_que_no_existe_sugiere_parecidas():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("usar_herramienta", {"nombre": "dolar_hoy"})
    assert r.is_error
    assert "no existe" in r.content[0].text and "buscar_herramientas" in r.content[0].text


async def test_usar_una_herramienta_sin_argumentos_funciona_si_no_lleva():
    async with Client(construir_servidor("nucleo")) as c:
        r = await c.call_tool("usar_herramienta", {"nombre": "diagnostico"})
    assert not r.is_error and "version" in r.structured_content


# --- módulos -------------------------------------------------------------------------------------------------


async def test_los_modulos_dejan_solo_esas_herramientas_en_la_superficie_completa():
    nombres = await _nombres(construir_servidor("completa", frozenset({"rio", "clima"})))
    assert nombres == {n for n, (m, _) in sup.CATALOGO.items() if m in {"rio", "clima"}}


async def test_los_modulos_acotan_tambien_lo_que_se_puede_buscar_y_usar():
    s = construir_servidor("nucleo", frozenset({"rio", "clima"}))
    assert await _nombres(s) == {"nivel_rio", "nivel_rio_comparado", "clima"} | META
    async with Client(s) as c:
        buscada = await c.call_tool("buscar_herramientas", {})
        fuera = await c.call_tool("usar_herramienta", {"nombre": "feriados", "argumentos": {"anio": 2026}})
    assert set(buscada.structured_content["modulos"]) == {"rio", "clima"}
    assert fuera.is_error and "no existe en esta instancia" in fuera.content[0].text


def test_el_readme_dice_las_variables_y_cada_modulo_que_existe():
    from pathlib import Path

    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    seccion = readme.split("## Qué herramientas se publican", 1)[1].split("\n## ", 1)[0]
    for pedazo in ("MCP_URUGUAY_SUPERFICIE", "MCP_URUGUAY_MODULOS", "buscar_herramientas", "usar_herramienta"):
        assert pedazo in seccion, pedazo
    faltan = [m for m in sup.MODULOS if f"`{m}`" not in seccion]
    assert not faltan, f"el README no nombra los módulos {faltan}"


def test_una_superficie_inexistente_se_rechaza():
    with pytest.raises(ValueError, match="superficie"):
        construir_servidor("enorme")


# --- el entorno ----------------------------------------------------------------------------------------------


def test_sin_variables_es_la_superficie_completa_sin_filtro():
    assert sup.superficie_del_entorno({}) == ("completa", None)


def test_las_variables_se_leen_sin_importar_mayusculas_ni_espacios():
    entorno = {"MCP_URUGUAY_SUPERFICIE": " Nucleo ", "MCP_URUGUAY_MODULOS": "rio, Clima,,"}
    assert sup.superficie_del_entorno(entorno) == ("nucleo", frozenset({"rio", "clima"}))


def test_una_superficie_mal_escrita_corta_el_arranque_nombrando_la_variable():
    with pytest.raises(SystemExit, match="MCP_URUGUAY_SUPERFICIE.*'nuclo'"):
        sup.superficie_del_entorno({"MCP_URUGUAY_SUPERFICIE": "nuclo"})


def test_un_modulo_que_no_existe_corta_el_arranque_diciendo_cuales_hay():
    with pytest.raises(SystemExit, match="MCP_URUGUAY_MODULOS.*rios.*clima"):
        sup.superficie_del_entorno({"MCP_URUGUAY_MODULOS": "rios"})


async def test_el_nucleo_no_publica_diagnostico_pero_la_puede_llamar():
    """Sacarla del núcleo no es sacarla del servidor: es una herramienta de depuración, y se llega con
    `usar_herramienta`, con la misma procedencia que si estuviera publicada."""
    async with Client(construir_servidor("nucleo")) as c:
        publicadas = {t.name for t in (await c.list_tools()).tools}
        r = await c.call_tool("usar_herramienta", {"nombre": "diagnostico", "argumentos": {}})
    assert "diagnostico" not in publicadas
    assert "diagnostico" in sup.CATALOGO
    assert not r.is_error
    datos = r.structured_content
    assert datos["version"] and "copias" in datos and datos["fuentes"] is not None
