"""Contra las fuentes reales. **Salen a internet**: `pytest -m red`.

Dos reglas para los números de acá:

- **Un período cerrado lleva el valor exacto.** Un mes ya terminado del BCU, un trimestre
  viejo de la OSE o el día de una estación que ya pasó no se revisan: si el número cambia,
  cambió la fuente y hay que mirarla antes de cambiar el esperado (el mismo criterio que
  los canarios del censo).
- **Una fuente que crece se cuenta contra el archivo.** Las series de INIA y de INA, las
  asistencias del Parlamento en curso y el archivo de la ARCE se releen: lo que se verifica
  es que el lector vea todas las filas del archivo que bajó, no una cantidad fija que el
  próximo mes desmentiría.
"""

from __future__ import annotations

import csv
import json
import math
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h

pytestmark = pytest.mark.red


# --- Los archivos que el servidor bajó, contados sin el lector -------------------------------


def _copias_de(lectura: list[dict], prefijo: str = "", sufijo: str = "") -> list[Path]:
    """Los archivos que el servidor leyó en esa llamada cuyo nombre calza, como rutas absolutas."""
    return [
        cache.directorio() / c["archivo"]
        for c in lectura
        if c["archivo"].startswith(prefijo) and c["archivo"].endswith(sufijo)
    ]


def _filas_de_inia(archivos: list[Path]) -> int:
    """Filas de datos de los CSV de INIA (el encabezado va aparte)."""
    total = 0
    for ruta in archivos:
        with ruta.open(encoding="utf-8", newline="") as f:
            lector = csv.reader(f)
            next(lector, None)
            total += sum(1 for fila in lector if any(c.strip() for c in fila))
    return total


def _filas_de_ose(archivos: list[Path], localidad: str) -> dict[str, int]:
    """Filas por trimestre de una localidad en los CSV de la OSE."""
    conteo: dict[str, int] = {}
    for ruta in archivos:
        with ruta.open(encoding="utf-8", newline="") as f:
            lector = csv.reader(f, delimiter=";")
            encabezado = next(lector)
            i_anio = encabezado.index("ANIO")
            i_trim = encabezado.index("TRIMESTRE")
            i_loc = encabezado.index("LOCALIDAD")
            for fila in lector:
                if not any(c.strip() for c in fila) or fila[i_loc].strip() != localidad:
                    continue
                clave = f"{fila[i_anio].strip()}-T{fila[i_trim].strip().split()[-1]}"
                conteo[clave] = conteo.get(clave, 0) + 1
    return conteo


def _filas_de_asistencias(ruta: Path) -> list[tuple[str | None, int]]:
    """(nombre, citaciones) de cada fila del archivo de asistencias del Parlamento."""
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        lector = csv.reader(f)
        encabezado = next(lector)
        i_nombre = encabezado.index("Nombre")
        i_cit = encabezado.index("Citaciones")
        filas = []
        for fila in lector:
            if not any(c.strip() for c in fila):
                continue
            nombre = fila[i_nombre].strip()
            citaciones = fila[i_cit].strip()
            filas.append((nombre if nombre.strip(" ,") else None, int(citaciones) if citaciones else 0))
        return filas


def _lecturas_de_la_serie(ruta: Path) -> tuple[int, int, int, str, date]:
    """(filas, días locales, meses locales, última lectura, día local de la última) del CSV de INA."""
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        lector = csv.reader(f)
        encabezado = next(lector)
        i_inst = encabezado.index("timestart")
        instantes = [fila[i_inst] for fila in lector if any(c.strip() for c in fila)]
    lecturas = [datetime.strptime(t, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc) for t in instantes]
    ultima = max(lecturas)
    locales = [(i + timedelta(hours=-3)).date() for i in lecturas]
    return (
        len(lecturas),
        len(set(locales)),
        len({(d.year, d.month) for d in locales}),
        ultima.strftime("%Y-%m-%d %H:%MZ"),
        max(locales),
    )


def _adjudicaciones_del_zip(ruta: Path) -> tuple[int, int, dict]:
    """(activas con ítems, ítems de las activas, adjudicaciones por estado) contadas en el ZIP.

    Es lo mismo que cuenta `uydatos.compras`, leído del ZIP aparte: una adjudicación sin
    ítems no es una compra y no se cuenta, como en el resumen.
    """
    activas = items = 0
    por_estado: dict = {}
    with zipfile.ZipFile(ruta) as z:
        for nombre in sorted(n for n in z.namelist() if n.rsplit("/", 1)[-1].startswith("a-")):
            datos = json.loads(z.read(nombre).decode("utf-8"))
            for release in datos.get("releases") or []:
                if "award" not in (release.get("tag") or []):
                    continue
                for award in release.get("awards") or []:
                    if not award.get("items"):
                        continue
                    if award.get("status") != "active":
                        estado = award.get("status")
                        por_estado[estado] = por_estado.get(estado, 0) + 1
                        continue
                    activas += 1
                    items += len(award["items"])
    return activas, items, por_estado


def _publicaciones_de_ancap(ruta: Path) -> dict[str, set[tuple[int, int]]]:
    """Cada producto del archivo de ANCAP con los (año, mes) en los que tiene publicación."""
    con_meses: dict[str, set[tuple[int, int]]] = {}
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        lector = csv.reader(f, delimiter=";")
        next(lector, None)
        for fila in lector:
            if not any(c.strip() for c in fila):
                continue
            anio, mes, producto = fila[0].strip(), fila[1].strip(), fila[2].strip()
            con_meses.setdefault(producto, set()).add((int(anio), int(mes)))
    return con_meses


def _lecturas_del_xml(ruta: Path, desde: str, hasta: str) -> tuple[dict[str, tuple], int, int]:
    """(agregados por día, lecturas recibidas, lecturas con altura) del XML de la CTM.

    El archivo viene por mes, así que las lecturas de fuera de la ventana se descartan acá.
    `-999` es «sin dato»: no es una altura y no cuenta como lectura con dato.
    """
    raiz = ET.parse(ruta).getroot()
    ret = next(e for e in raiz.iter() if e.tag.rsplit("}", 1)[-1] == "return")
    por_dia: dict[str, list[float]] = {}
    recibidas = con_h = 0
    for item in ret:
        if item.tag.rsplit("}", 1)[-1] != "item":
            continue
        fecha = (item.findtext("Fecha") or "")[:10]
        if not (desde <= fecha <= hasta):
            continue
        recibidas += 1
        altura = item.findtext("H")
        if altura is None or float(altura) == -999:
            continue
        con_h += 1
        por_dia.setdefault(fecha, []).append(float(altura))
    return (
        {dia: (min(v), round(sum(v) / len(v), 3), max(v), len(v)) for dia, v in sorted(por_dia.items())},
        recibidas,
        con_h,
    )


def _estaciones_del_xml(ruta: Path) -> list[tuple[str, str, float, float]]:
    """(id, nombre, lat, lon) de cada estación con coordenada del XML de CTM."""
    raiz = ET.parse(ruta).getroot()
    ret = next(e for e in raiz.iter() if e.tag.rsplit("}", 1)[-1] == "return")
    estaciones = []
    for item in ret:
        if item.tag.rsplit("}", 1)[-1] != "item":
            continue
        lat, lon = item.findtext("Latitud"), item.findtext("Longitud")
        if not lat or not lon:
            continue
        estaciones.append((item.findtext("Id") or "", item.findtext("Nombre") or "", float(lat), float(lon)))
    return estaciones


def _distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine con el radio de la Tierra en kilómetros."""
    radio, p = 6371.0, math.radians
    dlat, dlon = p(lat2 - lat1), p(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(p(lat1)) * math.cos(p(lat2)) * math.sin(dlon / 2) ** 2
    return 2 * radio * math.asin(math.sqrt(h))


# --- Las pruebas -------------------------------------------------------------------------------


def test_cotizacion_del_dolar_de_un_viernes():
    """Septiembre de 2026 está cerrado: el BCU no cambia un mes ya publicado."""
    r = h.cotizacion("USD", "2026-09-04")
    assert r["valor_en_pesos"] == 40.243
    assert r["fecha_cotizacion"] == "2026-09-04"


@pytest.mark.parametrize(
    "serie,nombre,valor",
    [
        ("billete", "DLS. USA BILLETE", 24.537),
        ("cable", "DLS. USA CABLE", 24.522),
        ("promedio_fondo", "DLS.PROMED.FONDO", 24.522),
    ],
)
def test_series_del_dolar_en_un_dia_en_que_difieren(serie, nombre, valor):
    """2015-03-02 está cerrado y ese día el billete no coincidía con las otras dos series."""
    r = h.cotizacion("USD", "2015-03-02", serie_dolar=serie)
    assert (r["nombre_bcu"], r["valor_en_pesos"]) == (nombre, valor)


def test_pesos_constantes():
    """La UI promedio de un mes cerrado no se revisa: los dos promedios y el monto son fijos."""
    r = h.pesos_constantes({"2025-09": 100.0}, "2026-09")
    assert r["indice_usado"] == {"2025-09": 6.364777, "2026-09": 6.643503}
    assert r["indice"] == "UI"
    assert r["montos_en_pesos_de_la_base"] == {"2025-09": 104.38}


def test_ipc_argentina_base_100():
    assert h.ipc_argentina("2016-12", "2016-12")["puntos"][0]["valor"] == pytest.approx(100.0)


def test_ipca_brasil():
    assert h.ipca_brasil("1993-12", "1993-12")["puntos"][0]["valor"] == 100


def test_combustibles_contra_el_archivo():
    """El archivo de ANCAP crece cada mes: lo que se verifica es que la lista de productos y
    los meses de cada producto sean los del archivo que bajó el servidor."""
    with cache.vigilar_procedencia() as leidas:
        r = h.combustible_ancap()
        precios = h.combustible_ancap("GASOL.AV.100 OCTANOS")["precios"]
    con_meses = _publicaciones_de_ancap(_copias_de(leidas, sufijo="ancap.csv")[0])
    assert r["productos"] == sorted(con_meses)
    assert {(int(p["mes"][:4]), int(p["mes"][5:])) for p in precios} == con_meses["GASOL.AV.100 OCTANOS"]


def test_estacion_cercana_a_salto():
    """La estación de CTM más cercana al centro de Salto sale de las coordenadas del XML."""
    with cache.vigilar_procedencia() as leidas:
        r = h.estaciones_cercanas(-31.383, -57.960, 1)
    estaciones = _estaciones_del_xml(_copias_de(leidas, sufijo="salto_grande.xml")[0])
    cercana = min(estaciones, key=lambda e: _distancia_km(-31.383, -57.960, e[2], e[3]))
    e = r["estaciones"][0]
    assert (e["id"], e["nombre"]) == (cercana[0], cercana[1])
    assert e["distancia_km"] == round(_distancia_km(-31.383, -57.960, cercana[2], cercana[3]), 1)


def test_clima_y_tendencia():
    """Enero de 2025 está cerrado: sus 31 días y sus valores no se revisan. La serie completa
    sí crece (el año en curso y los que vengan), así que el total se cuenta contra el archivo."""
    r = h.clima_salto("2025-01-01", "2025-01-31")
    assert len(r["dias"]) == 31
    assert r["dias"][0]["fecha"] == "2025-01-01"
    assert (r["dias"][0]["tmax"], r["dias"][0]["tmin"], r["dias"][0]["lluvia_mm"]) == (31.4, 21.2, 0.0)
    assert r["dias"][-1]["fecha"] == "2025-01-31"
    assert (r["dias"][-1]["tmax"], r["dias"][-1]["tmin"], r["dias"][-1]["lluvia_mm"]) == (34.2, 18.6, 0.0)
    with cache.vigilar_procedencia() as leidas:
        tendencia = h.clima_tendencia()
    assert tendencia["dias"] == _filas_de_inia(_copias_de(leidas, prefijo="inia/", sufijo=".csv"))


def test_geocodificar_un_edificio_publico():
    r = h.geocodificar_direccion("Avenida 18 de Julio 1360", "Montevideo", "Montevideo")
    assert r["calidad"] == "puerta_exacta"


def test_nivel_rio_en_salto():
    """Septiembre de 2026 está cerrado: los tres días de la CTM con su altura y su cobertura.
    Si la CTM corrige ese mes, este canario suena: hay que mirar el archivo antes de cambiar
    el esperado."""
    with cache.vigilar_procedencia() as leidas:
        r = h.nivel_rio("Salto", "2026-09-01", "2026-09-03")
    assert [(d["dia"], d["min"], d["media"], d["max"], d["lecturas"]) for d in r["dias"]] == [
        ("2026-09-01", 6.14, 6.47, 6.68, 96),
        ("2026-09-02", 5.57, 6.095, 6.42, 96),
        ("2026-09-03", 5.08, 5.922, 6.59, 96),
    ]
    assert r["cobertura"] == {"esperadas": 288, "recibidas": 288, "con_H": 288}
    assert r["ultima_lectura"] == {"fecha": "2026-09-03 23:45", "H": 6.59}
    xml = _copias_de(leidas, prefijo="salto_grande/", sufijo=".xml")[0]
    diario, recibidas, con_h = _lecturas_del_xml(xml, "2026-09-01", "2026-09-03")
    assert len(diario) == len(r["dias"])
    for d in r["dias"]:
        assert (d["min"], d["media"], d["max"], d["lecturas"]) == diario[d["dia"]]
    assert (recibidas, con_h) == (r["cobertura"]["recibidas"], r["cobertura"]["con_H"])


def test_variacion_real_con_la_ui():
    """Con la UI de meses cerrados los tres porcentajes son fijos."""
    r = h.variacion_real(100.0, "2025-09", 130.0, "2026-09")
    assert r["variacion_nominal_pct"] == 30.0
    assert r["inflacion_del_periodo_pct"] == 4.3792
    assert r["variacion_real_pct"] == 24.5459
    assert r["monto_inicial_en_moneda_final"] == 104.38
    assert r["indice"]["2025-09"] == 6.364777
    assert r["indice"]["2026-09"] == 6.643503


def test_ubicar_un_punto_en_el_centro_de_salto():
    """El punto cae dentro de la localidad de Salto, con la población del censo de 2023."""
    r = h.ubicar_punto(-31.3833, -57.9606)
    assert r["departamento"]["nombre"] == "Salto" and r["localidad"]["nombre"] == "Salto"
    local = r["localidad"]
    assert local["adentro"] and local["distancia_km"] == 0.0
    assert local["poblacion_2023"] == 114043
    assert local["poblacion_oficial_2023"] == 112527
    assert local["viviendas_2023"] == 41536


def test_localidad_con_nombre_repetido():
    """«San Antonio» es una localidad en tres departamentos: el nombre no las distingue."""
    r = h.localidad("San Antonio")
    assert [(x["nombre"], x["departamento"], x["codigo"], x["poblacion_2023"]) for x in r["localidades"]] == [
        ("San Antonio", "Canelones", 3730, 2039),
        ("San Antonio", "Salto", 15722, 996),
        ("San Antonio", "Rocha", 14969, 21),
    ]


@pytest.mark.parametrize("departamento,esperado", [("Salto", 136195), ("Paysandu", 121838), ("Montevideo", 1302721)])
def test_poblacion_oficial_del_censo_no_es_la_suma_de_localidades(departamento, esperado):
    """Canarios de los tabulados del INE; si se corrigen, revisar la fuente antes del esperado."""
    r = h.localidad(departamento=departamento, cantidad=1)
    assert r["departamentos"][0]["poblacion_oficial_2023"] == esperado
    assert "tabulados" in r["fuente"]
    if departamento == "Salto":
        assert r["localidades"][0]["poblacion_oficial_2023"] == 112527
        assert r["localidades"][0]["poblacion_2023"] == 114043


def test_resultados_del_balotaje_en_salto():
    """El balotaje de 2024 está cerrado: el escrutinio definitivo de la Corte no se revisa."""
    r = h.resultados_electorales("balotaje-2024", "Salto")
    assert r["mesas"] == {"comunes": 283, "de_observados": 6}
    assert r["habilitados"] == 104873
    assert r["emitidos"] == 94335
    assert r["participacion_pct"] == 89.95
    assert r["anulados"] == 1668
    assert r["en_blanco"] == 1475
    assert r["observados_escrutados"] == 1906
    assert [(o["opcion"], o["columna"], o["votos"], o["pct_sobre_emitidos"]) for o in r["opciones"]] == [
        ("Orsi – Cosse (Frente Amplio)", "TotalOrsiCosse", 45991, 48.75),
        ("Delgado – Ripoll (Partido Nacional)", "TotalDelgadoRipoll", 45185, 47.9),
    ]


def test_compras_2025_con_aviso_de_concentracion():
    """La ARCE republica el archivo de un año, así que los números no se fijan: se cuentan
    contra el ZIP que el servidor leyó. Lo que no cambia es la forma del aviso: un solo ítem
    encima del umbral, con su porcentaje repetido en el texto."""
    with cache.vigilar_procedencia() as leidas:
        r = h.compras_estado(2025)
    activas, items, por_estado = _adjudicaciones_del_zip(_copias_de(leidas, sufijo="2025.zip")[0])
    assert r["adjudicaciones"] == activas
    assert r["items"] == items
    assert r["excluidas_por_estado"] == por_estado
    assert r["sin_modalidad"] + sum(r["por_modalidad"].values()) == r["adjudicaciones"]
    assert r["total_pesos"] >= r["importes_por_moneda"]["UYU"]
    top = r["mayores_items"][0]
    if top["moneda"] == "UYU":
        assert top["importe_pesos"] == round(top["cantidad"] * top["precio_unitario"], 2)
    assert top["pct_del_total"] == round(100 * top["importe_pesos"] / r["total_pesos"], 2)
    assert top["pct_del_total"] > h.UMBRAL_AVISO_PCT
    assert r["aviso"].startswith(
        f"Atención: un solo ítem pasa del 20 % del total, y el mayor es el {top['pct_del_total']}%"
    )


def test_asistencia_parlamentaria_del_senado():
    """El 403 del Parlamento lo resolvió el `User-Agent` de uydatos 0.19.1: este archivo se lee
    entero. La legislatura en curso crece con cada sesión, así que los conteos se comparan
    contra las filas del archivo y no contra un número.

    El 405 depende del origen (issue #2): los runners de GitHub lo reciben y una conexión en
    Uruguay no. Solo ese código se tolera; cualquier otro fallo sigue en rojo."""
    with cache.vigilar_procedencia() as leidas:
        try:
            r = h.asistencia_parlamentaria("senado", 50)
        except OSError as e:
            if "respondio 405" not in str(e):
                raise
            pytest.xfail("el Parlamento responde 405 a este origen (issue #2)")
    filas = _filas_de_asistencias(_copias_de(leidas, sufijo="asistencias-senado-50.csv")[0])
    con_nombre = [f for f in filas if f[0]]
    assert r["personas"] == len(filas)
    assert r["filas_sin_nombre"] == len(filas) - len(con_nombre)
    assert r["con_el_minimo"] == sum(1 for f in con_nombre if f[1] >= r["minimo_citaciones"])
    repetidos = Counter(nombre for nombre, _ in con_nombre)
    assert r["nombres_repetidos"] == sorted(nombre for nombre, c in repetidos.items() if c > 1)
    assert r["personas"] == r["con_el_minimo"] + r["fuera_por_pocas_citaciones"] + r["filas_sin_nombre"]


@pytest.mark.xfail(
    raises=OSError,
    strict=False,
    reason=(
        "parlamento.gub.uy tarda unos 65 s en generar el CSV de leyes y su CDN corta cerca de ese "
        "límite: la respuesta vacía se rechaza y el error sube (issue #2). La caída es conocida y "
        "está en guias.CAIDAS; no estricto porque la fuente responde a ratos y un rojo por eso "
        "sería ruido"
    ),
)
def test_leyes_del_parlamento():
    assert h.leyes(numero=20531)["total"] == 1


def test_calidad_agua_de_salto_trae_los_36_trimestres():
    """La ventana 2017-T1 a 2025-T4 está cerrada: 36 trimestres sin un hueco, con sus análisis
    contados contra las filas del archivo. Los conteos de «COLOR VERDADERO» son canarios: si la
    OSE corrige el archivo, hay que revisar la fuente antes del esperado."""
    with cache.vigilar_procedencia() as leidas:
        r = h.calidad_agua("Salto", desde="2017-T1", hasta="2025-T4")
    assert [t["trimestre"] for t in r["trimestres"]] == [
        f"{anio}-T{trimestre}" for anio in range(2017, 2026) for trimestre in range(1, 5)
    ]
    conteo = _filas_de_ose(_copias_de(leidas, prefijo="ose/", sufijo=".csv"), r["localidad"])
    for t in r["trimestres"]:
        leido = sum(p["analisis"] for p in t["numericos"]) + sum(p["analisis"] for p in t["categoricos"])
        assert leido == conteo[t["trimestre"]]
    color = [p for t in r["trimestres"] for p in t["numericos"] if p["parametro"] == "COLOR VERDADERO"]
    assert sum(p["exactos"] for p in color) == 17
    assert sum(p["menor_que"] for p in color) == 4273


def test_nivel_rio_ina_concordia_altura_y_niveles():
    """La altura de Concordia llega hasta hoy, así que se cuenta contra el archivo; los niveles
    de alerta son los de la escala y los declara su metadata."""
    with cache.vigilar_procedencia() as leidas:
        r = h.nivel_rio_ina("Concordia", "H")
    filas, dias, _, ultima, _ = _lecturas_de_la_serie(_copias_de(leidas, prefijo="ina/serie_79_")[0])
    assert sum(p["lecturas"] for p in r["puntos"]) == filas
    assert len(r["puntos"]) == dias
    assert r["ultima_lectura"] == ultima
    meta = json.loads(_copias_de(leidas, sufijo="meta_79.json")[0].read_text(encoding="utf-8"))
    assert r["niveles"] == {
        "alerta": {"valor": meta["nivel_alerta"], "unidad": "m"},
        "evacuacion": {"valor": meta["nivel_evacuacion"], "unidad": "m"},
        "aguas_bajas": {"valor": meta["nivel_aguas_bajas"], "unidad": "m"},
    }
    assert [r["niveles"][k]["valor"] for k in ("alerta", "evacuacion", "aguas_bajas")] == [11, 12.5, 0.88]


def test_nivel_rio_ina_caudal_de_concordia_avisa_el_atraso():
    """El caudal de Concordia (serie 928) viene con meses de atraso. La serie crece, así que lo
    que se verifica es que el lector vea todas las filas del archivo, que la última lectura
    sea la del archivo, y que el aviso vaya exactamente con el atraso."""
    hoy = date.today()
    with cache.vigilar_procedencia() as leidas:
        r = h.nivel_rio_ina("Concordia", "Q", desde="2026-01-01", hoy=hoy)
    filas, dias, meses, ultima, dia_local = _lecturas_de_la_serie(_copias_de(leidas, prefijo="ina/serie_928_")[0])
    assert sum(p["lecturas"] for p in r["puntos"]) == filas
    assert len(r["puntos"]) == (meses if r["agregacion"] == "mensual" else dias)
    assert r["ultima_lectura"] == ultima
    assert r["dias_de_atraso"] == (hoy - dia_local).days
    assert ("ATENCIÓN" in r["nota"]) == (r["dias_de_atraso"] > h.ATRASO_AVISO_INA)
    assert (f"hace {r['dias_de_atraso']} días" in r["nota"]) == (r["dias_de_atraso"] > h.ATRASO_AVISO_INA)


def test_compras_2025_las_senales_cierran_con_el_total():
    """Los invariantes de `senales`, sobre el archivo de verdad y no sobre un ZIP sintético.

    Costó encontrarlo una vez: un proveedor real apareció en 151 organismos y la lista decía 10 sin
    decir cuántos había. Un fixture de dos organismos no lo ve; el archivo de 27 MB, sí.
    """
    with cache.vigilar_procedencia():
        r = h.compras_estado(2025, cantidad=50)
    concentracion = r["senales"]["concentracion"]
    # Sin filtro de modalidad, la base de las señales es la del total.
    assert concentracion["importe_pesos"] == r["total_pesos"]
    # Las listas se recortan con `cantidad`: el total dice cuántos hay de verdad.
    assert r["organismos_total"] >= len(r["organismos"])
    assert r["senales"]["por_organismo_total"] >= len(r["senales"]["por_organismo"])
    # El ranking no puede sumar más que el importe del que sale.
    suma = sum(fila["importe_pesos"] for fila in r["senales"]["por_organismo"])
    assert suma <= concentracion["importe_pesos"] + 0.01
    # La fila de un organismo es la misma base que pedirlo solo.
    fila = r["senales"]["por_organismo"][0]
    sola = h.compras_estado(2025, organismo=fila["nombre"])
    if sola["organismos_total"] == 1:
        assert fila["pct_top_5"] == sola["senales"]["concentracion"]["pct_top_5"]
        assert fila["procesos"] == sola["senales"]["modalidad"]["procesos"]
        assert fila["sin_modalidad"] == sola["senales"]["modalidad"]["sin_modalidad"]
