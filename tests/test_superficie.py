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

    14/12/2026: **30.203** (+615) por `numeros` en `validar_documento` (núcleo) y `razon_social` en
    `debida_diligencia`: validar 397 RUT costaba 397 llamadas, y la respuesta de sanciones mandaba a buscar
    por razón social sin dar cómo (auditoría con una lista de leads de intendencias). Medido en 3.13; en
    3.10, 3.11 y 3.12 son **30.235**, y el tope es ese: el CI corre en todas.

    17/12/2026: al fusionar la línea de compras (`senales`, `avisos` y el ranking `por_organismo` en
    `compras_estado`, que está en el núcleo) el tope pasa a **35.390** por `organismos_total` y
    `por_organismo_total`; en 3.10 a 3.12 son 35.422, y el tope es ese. El detalle de cada delta está en
    «Sin publicar» del CHANGELOG.

    18/12/2026: **35.727** (+305, en 3.10; 35.695 en 3.13) con `criterios` en el esquema de salida de las
    herramientas del núcleo que tienen alguno (`cotizacion`, `validar_documento`, `feriados`...).

    18/12/2026: **35.993** (+266, en 3.10; 35.961 en 3.13) con `contrato_datos` en el esquema de salida de
    las herramientas del núcleo que están en el remoto (contrato de datos v1.0, `CONTRATO.md`).

    21/12/2026: **38.314** (+38, en 3.10; 38.282 en 3.13) con el kit del contador en el remoto: las del
    núcleo que pasan al remoto declaran `contrato_datos` en su salida.

    22/12/2026: **38.966** en 3.10 (38.934 en 3.13) con `posibles_duplicados` en `compras_estado`, que está en
    el núcleo: la lista de copias, su conteo y su importe. Sumaba dos veces lo que la ARCE publicó dos veces.

    22/12/2026: **39.069** en 3.10 (+103) con el criterio nuevo de `total_depurado` en la descripción de
    `compras_estado`: saca registros imposibles y no cualquier ítem que pase el 20 %.

    22/12/2026: **39.120** en 3.10 (+51) con `proveedores` en `mayores_items`: un ítem repartido entre
    proveedores ahora es uno solo.

    23/12/2026: **39.158** en 3.10 al juntar main con origin: el kit del contador (+38) y la depuración de
    compras (+844).

    30/12/2026: **41.380** en 3.12 (+2.222) con `que_puedo_consultar` en el núcleo (1.735: la puerta de
    entrada que ahora se publica por defecto) y las notas «para X usá Y» en las descripciones de las familias
    que Glama marcó solapadas (+487 entre `cotizacion`, `pesos_constantes`, `variacion_real`, `nivel_rio` y
    `nivel_rio_comparado`). En 3.13 son 32 menos, como siempre.
    """
    completa, nucleo = await _tamano(construir_servidor("completa")), await _tamano(construir_servidor("nucleo"))
    assert nucleo <= 41_380, nucleo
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


def test_sin_variables_es_la_superficie_nucleo_sin_filtro():
    assert sup.superficie_del_entorno({}) == ("nucleo", None)


def test_la_superficie_completa_se_pide_explicita():
    assert sup.superficie_del_entorno({"MCP_URUGUAY_SUPERFICIE": "completa"}) == ("completa", None)


def test_el_nucleo_es_la_puerta_que_trae_por_defecto():
    assert "que_puedo_consultar" in sup.NUCLEO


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
