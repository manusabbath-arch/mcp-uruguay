"""`compras_estado`, sin red: un ZIP sintético con la forma de los de la ARCE en la caché y el BCU falso."""

from __future__ import annotations

import json
import os
import time
import zipfile
from datetime import date

import pytest
from conftest import BcuFalso, xml_bcu
from uydatos import bcu

from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import estado


def _item(descripcion, cantidad, precio, moneda="UYU"):
    valor = {"amount": precio}
    if moneda:
        valor["currency"] = moneda
    return {
        "id": 1,
        "quantity": cantidad,
        "classification": {"id": "1", "description": descripcion, "scheme": "x_catalogo_arce"},
        "unit": {"id": "22", "name": "UNIDAD", "value": valor},
    }


def _adj(
    ocid,
    comprador,
    items,
    estado="active",
    fecha="2025-03-05T10:00:00Z",
    proveedor=("R/210000000019", "PERSONA FISICA"),
    fecha_adjudicacion=None,
):
    award = {
        "id": "R/210000000019",
        "status": estado,
        "items": items,
        "suppliers": [] if proveedor is None else [{"id": proveedor[0], "name": proveedor[1]}],
    }
    if fecha_adjudicacion:
        award["date"] = fecha_adjudicacion
    return {
        "tag": ["award"],
        "ocid": f"ocds-yfs5dr-{ocid}",
        "date": fecha,
        "buyer": {"id": comprador[0], "name": comprador[1]},
        "parties": [],
        "awards": [award],
    }


UTE = ("1", "Administración Nacional de Usinas y Trasmisiones Eléctricas")
IM = ("98-1", "Intendencia de Montevideo")


@pytest.fixture
def compras_2025(cache_temporal, monkeypatch):
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    carpeta = cache_temporal / "compras"
    carpeta.mkdir(parents=True)
    releases = [
        _adj(1, UTE, [_item("ALAMBRADO", 850000, 461611)]),
        _adj(2, IM, [_item("GUANTES DE LATEX", 100, 3), _item("SERVICIO DE LIMPIEZA", 1, 10000)]),
        _adj(3, IM, [_item("AMBULANCIA", 1, 1000, "USD")]),
        _adj(4, IM, [_item("CANCELADA", 1, 999999)], estado="cancelled"),
        _adj(5, IM, [_item("SIN MONEDA", 1, 77, None)]),
    ]
    with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
        z.writestr("2025/a-03-2025.json", json.dumps({"releases": releases}))
    return carpeta


class TestComprasEstado:
    def test_total_en_pesos_con_los_dolares_convertidos(self, compras_2025):
        r = h.compras_estado(2025, organismo="Intendencia de Montevideo", hoy=None)
        assert r["adjudicaciones"] == 3 and r["excluidas_por_estado"] == {"cancelled": 1}
        assert r["total_pesos"] == pytest.approx(300 + 10000 + 1000 * 40.0)
        assert r["sin_moneda"] == 77.0 and r["sin_convertir"] == {}
        assert "publicación" in r["nota"]

    def test_el_registro_imposible_se_ve_y_se_avisa(self, compras_2025, monkeypatch):
        monkeypatch.setattr(estado, "MINIMO_ITEMS_AVISO", 3)  # la constante se lee en el módulo donde vive
        r = h.compras_estado(2025)
        assert r["mayores_items"][0]["descripcion"] == "ALAMBRADO"
        assert r["mayores_items"][0]["pct_del_total"] > 99
        assert "un solo ítem" in r["aviso"]

    def test_sin_registros_dominantes_no_hay_aviso(self, compras_2025):
        r = h.compras_estado(2025, organismo="intendencia de montevideo")
        assert r["mayores_items"][0]["pct_del_total"] < 80
        r2 = h.compras_estado(2025, buscar="guantes")
        assert r2["aviso"] == "" and r2["total_pesos"] == 300.0

    def test_el_item_que_pasa_el_20_solo_avisa(self, compras_2025, monkeypatch):
        """Pesar mucho en la consulta no prueba un error: una obra grande de una intendencia también pesa.
        El 20 % avisa y no depura; UTE tiene un solo ítem en este archivo, sin resto con que compararlo."""
        monkeypatch.setattr(estado, "MINIMO_ITEMS_AVISO", 3)
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(850000 * 461611 + 300 + 10000 + 40000)
        assert r["total_depurado"] == r["total_pesos"]
        assert r["items_depurados"] == 0
        assert "un solo ítem" in r["aviso"] and "no lo descuenta" in r["aviso"]

    def test_con_pocos_items_no_se_depura(self, compras_2025):
        """Con pocos ítems, que uno sea mucho del total es lo esperable: no se toca el total."""
        r = h.compras_estado(2025)
        assert r["total_depurado"] == r["total_pesos"]
        assert r["items_depurados"] == 0

    def test_los_mayores_items_se_comparan_con_la_mediana_de_su_grupo(self, cache_temporal, monkeypatch):
        """Un precio unitario muy lejos de la mediana del mismo catálogo y unidad se marca, no se borra."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        precios = [100, 110, 120, 130, 140, 5000]
        adjs = [_adj(n, IM, [_item("REPUESTO", 1, p)]) for n, p in enumerate(precios, start=1)]
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        primero = h.compras_estado(2025)["mayores_items"][0]
        assert primero["precio_unitario"] == 5000
        assert primero["n_del_grupo"] == 6
        assert primero["mediana_del_grupo"] == pytest.approx(125)
        assert primero["veces_la_mediana"] == pytest.approx(40)
        assert primero["precio_atipico"] is True

    def test_no_devuelve_nombres_de_proveedores(self, compras_2025):
        """Un proveedor puede ser una persona física: el servidor no expone su nombre."""
        assert "PERSONA FISICA" not in json.dumps(h.compras_estado(2025), ensure_ascii=False)

    def test_organismos_ordenados_por_pesos(self, compras_2025):
        r = h.compras_estado(2025)
        assert [o["nombre"] for o in r["organismos"]][:2] == [UTE[1], IM[1]]

    def test_anio_fuera_de_rango(self, compras_2025):
        with pytest.raises(ValueError, match="2002"):
            h.compras_estado(1995)

    def test_el_ano_en_curso_dice_que_la_arce_publica_por_ano_cerrado(self, monkeypatch):
        """Informe v0.19: el año sin archivo devolvía el error crudo del catálogo con los 24 años."""
        from uydatos import compras

        def sin_el_ano(anio, destino):
            raise compras.ComprasInvalido(f"{compras.DATASET}: no hay «Compras {anio}». Hay: ['Compras 2025']")

        monkeypatch.setattr(compras, "descargar", sin_el_ano)
        with pytest.raises(ValueError, match="año cerrado.*OCDS"):
            h.compras_estado(2026, hoy=date(2026, 12, 14))


def _llamado(ocid, modalidad):
    return {
        "tag": ["tender"],
        "ocid": f"ocds-yfs5dr-{ocid}",
        "date": "2025-02-01T10:00:00Z",
        "tender": {"id": str(ocid), "procurementMethodDetails": modalidad},
    }


@pytest.fixture
def compras_con_modalidad(cache_temporal, monkeypatch):
    """Tres compras de la IM: una directa, una licitación y una sin llamado (modalidad desconocida)."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    carpeta = cache_temporal / "compras"
    carpeta.mkdir(parents=True)
    adjs = [
        _adj(1, IM, [_item("PUBLICIDAD", 1, 1000)]),
        _adj(2, IM, [_item("ASFALTO", 1, 50000)]),
        _adj(3, IM, [_item("PUBLICIDAD", 1, 7000)]),
    ]
    llamados = [_llamado(1, "Compra Directa"), _llamado(2, "Licitación Abreviada")]
    with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
        z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        z.writestr("2025/l-02-2025.json", json.dumps({"releases": llamados}))
    return carpeta


class TestModalidad:
    def test_cuenta_por_modalidad_y_las_desconocidas_aparte(self, compras_con_modalidad):
        r = h.compras_estado(2025)
        assert r["por_modalidad"] == {"Compra Directa": 1, "Licitación Abreviada": 1}
        assert r["sin_modalidad"] == 1 and r["modalidad"] is None

    def test_filtra_por_modalidad_y_avisa_que_es_un_piso(self, compras_con_modalidad):
        """La compra 3 no trae llamado: puede haber sido directa. El total filtrado no es «todas»."""
        r = h.compras_estado(2025, modalidad="compra directa")
        assert r["adjudicaciones"] == 1 and r["total_pesos"] == 1000.0
        assert r["sin_modalidad"] == 1
        assert "piso" in r["aviso"] and "1 de 3" in r["aviso"]

    def test_una_modalidad_que_no_existe_se_rechaza_con_las_que_hay(self, compras_con_modalidad):
        with pytest.raises(ValueError, match="Licitación Abreviada"):
            h.compras_estado(2025, modalidad="a dedo")

    def test_sin_filtro_no_hay_aviso_de_modalidad(self, compras_con_modalidad):
        assert "piso" not in h.compras_estado(2025)["aviso"]


def _item_u(descripcion, precio, unidad, catalogo="37021"):
    it = _item(descripcion, 1, precio)
    it["classification"]["id"] = catalogo
    it["unit"]["name"] = unidad
    return it


@pytest.fixture
def compras_guantes(cache_temporal, monkeypatch):
    """Guantes por UNIDAD en dos organismos, una «caja» y un ítem sin moneda."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    carpeta = cache_temporal / "compras"
    carpeta.mkdir(parents=True)
    adjs = [
        _adj(1, IM, [_item_u("GUANTES DE LATEX", 1.0, "UNIDAD")]),
        _adj(2, IM, [_item_u("GUANTES DE LATEX", 1.2, "UNIDAD")]),
        _adj(3, UTE, [_item_u("GUANTES DE LATEX", 1.4, "UNIDAD")]),
        _adj(4, IM, [_item_u("GUANTES DE LATEX", 113.0, "CAJA")]),
        _adj(5, IM, [_item("GUANTES DE LATEX", 1, 5, None)]),
    ]
    with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
        z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
    return carpeta


class TestPreciosDeReferencia:
    def test_con_buscar_da_precios_unitarios_por_unidad_sin_mezclar(self, compras_guantes):
        r = h.compras_estado(2025, buscar="guantes de látex")
        g = r["precios_unitarios"]
        assert [(x["unidad"], x["n"], x["mediana"]) for x in g] == [("UNIDAD", 3, 1.2), ("CAJA", 1, 113.0)]
        assert g[0]["organismos"] == 2
        assert r["precios_excluidos"] == {"sin_moneda": 1}

    def test_avisa_en_cada_grupo_con_unidad_poco_confiable(self, cache_temporal, monkeypatch):
        """Informe v0.19: el aviso salía solo para el primer grupo. Con «ambulancia» hay tres."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        adjs = []
        for n, (catalogo, unidad) in enumerate((("10", "UNIDAD"), ("11", "CAJA")), start=1):
            for k, precio in enumerate((1, 1, 1, 1, 1000, 1000)):
                adjs.append(_adj(f"{n}{k}", IM, [_item_u("REPUESTO", precio, unidad, catalogo)]))
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        r = h.compras_estado(2025, buscar="REPUESTO")
        assert len(r["precios_unitarios"]) == 2
        assert "2 grupos" in r["aviso"]
        assert "por UNIDAD, 2 de 6" in r["aviso"] and "por CAJA, 2 de 6" in r["aviso"]

    def test_sin_buscar_no_hay_precios_unitarios(self, compras_guantes):
        """Un precio de referencia de «todo lo que compró el Estado» no significa nada."""
        r = h.compras_estado(2025)
        assert r["precios_unitarios"] == [] and r["precios_excluidos"] == {}

    def test_los_precios_respetan_el_filtro_de_organismo(self, compras_guantes):
        r = h.compras_estado(2025, buscar="guantes", organismo="Intendencia de Montevideo")
        assert [(x["unidad"], x["n"]) for x in r["precios_unitarios"]] == [("UNIDAD", 2), ("CAJA", 1)]

    def test_no_devuelve_nombres_de_proveedores_en_los_atipicos(self, compras_guantes):
        assert "PERSONA FISICA" not in json.dumps(h.compras_estado(2025, buscar="guantes"), ensure_ascii=False)


class TestOrganismoQueNoFigura:
    def test_un_organismo_sin_compras_en_el_archivo_se_rechaza_con_motivo(self, compras_2025):
        """En 2025 cinco intendencias no figuran como compradoras: devolver 0 se leería como «no compró»."""
        with pytest.raises(ValueError, match="no figura como comprador") as e:
            h.compras_estado(2025, organismo="Intendencia de Maldonado")
        assert "no prueba" in str(e.value)

    def test_sugiere_compradores_parecidos(self, compras_2025):
        with pytest.raises(ValueError, match="Intendencia de Montevideo"):
            h.compras_estado(2025, organismo="Intendencia Montevideo")

    def test_organismo_que_figura_pero_sin_ese_producto_da_cero_sin_error(self, compras_2025):
        r = h.compras_estado(2025, organismo="Intendencia de Montevideo", buscar="submarino")
        assert r["adjudicaciones"] == 0


class TestModalidadPorOrganismo:
    def test_cada_organismo_dice_cuantas_no_traen_modalidad(self, compras_con_modalidad):
        (im,) = h.compras_estado(2025)["organismos"]
        assert im["nombre"] == IM[1] and im["sin_modalidad"] == 1


class TestCoherencia:
    def test_sin_modalidad_se_cuenta_sobre_las_mismas_adjudicaciones_del_organismo(self, cache_temporal, monkeypatch):
        """Un ocid con dos adjudicaciones (dos proveedores) cuenta una vez en las dos cifras."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        doble = _adj(1, IM, [_item("X", 1, 10)])
        doble["awards"].append({**doble["awards"][0], "id": "R/2"})
        adjs = [doble, _adj(2, IM, [_item("Y", 1, 10)])]
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
            z.writestr("2025/l-02-2025.json", json.dumps({"releases": [_llamado(2, "Compra Directa")]}))
        (im,) = h.compras_estado(2025)["organismos"]
        assert (im["adjudicaciones"], im["sin_modalidad"]) == (2, 1)

    def test_la_sugerencia_con_mas_palabras_en_comun_va_primero(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        adjs = [_adj(i, ("29-1", "Centro Departamental de Salto"), [_item("X", 1, 1)]) for i in range(5)]
        adjs.append(_adj(9, ("85-1", "Intendencia de Salto"), [_item("X", 1, 1)]))
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        with pytest.raises(ValueError, match="parecidos: Intendencia de Salto,"):
            h.compras_estado(2025, organismo="Intendencia Salto")


def _item_cat(descripcion, cantidad, precio, catalogo, moneda="UYU"):
    it = _item(descripcion, cantidad, precio, moneda)
    it["classification"]["id"] = catalogo
    return it


@pytest.fixture
def compras_rubro(cache_temporal, monkeypatch):
    """El caso del informe: «neumáticos» trae una retroexcavadora cuyo nombre dice neumático."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    carpeta = cache_temporal / "compras"
    carpeta.mkdir(parents=True)
    releases = [
        _adj(
            1,
            IM,
            [
                _item_cat("NEUMATICOS 195/65 R15", 4, 100000, "7570"),
                _item_cat("ARRENDAMIENTO DE RETROMARTILLO NEUMATICO", 1, 2625000, "15017"),
                _item_cat("NEUMATICO SIN CATALOGO", 2, 50000, "0"),
            ],
        ),
    ]
    with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
        z.writestr("2025/a-03-2025.json", json.dumps({"releases": releases}))
    return carpeta


class TestRubro:
    """Informe de uso 0.24: con `buscar=neumaticos`, una retroexcavadora entraba al total."""

    def test_el_rubro_deja_solo_los_items_de_su_codigo(self, compras_rubro):
        r = h.compras_estado(2025, buscar="neumatic", rubro="7570")
        assert r["rubro"] == "7570"
        assert r["items"] == 1 and r["total_pesos"] == pytest.approx(400000.0)
        assert r["mayores_items"][0]["catalogo"] == "7570"
        assert "ARRENDAMIENTO" not in r["mayores_items"][0]["descripcion"]

    def test_sin_rubro_entra_la_retroexcavadora(self, compras_rubro):
        r = h.compras_estado(2025, buscar="neumatic")
        assert r["items"] == 3
        assert r["total_pesos"] == pytest.approx(400000 + 2625000 + 100000)

    def test_el_codigo_es_un_prefijo(self, compras_rubro):
        """Los catálogos cuelgan de un árbol: 757 es la familia de neumáticos y 7570 un hijo."""
        assert h.compras_estado(2025, buscar="neumatic", rubro="757")["items"] == 1

    def test_los_items_sin_catalogo_quedan_afuera_y_se_dice(self, compras_rubro):
        """Un ítem sin código no se puede afirmar que sea del rubro: se excluye y se cuenta."""
        r = h.compras_estado(2025, buscar="neumatic", rubro="757")
        assert "1 de los ítems" in r["nota"] and "quedaron afuera" in r["nota"]

    def test_un_rubro_que_no_existe_lista_los_que_hay(self, compras_rubro):
        with pytest.raises(ValueError, match=r"7570 .*15017|15017 .*7570"):
            h.compras_estado(2025, buscar="neumatic", rubro="9999")

    def test_el_rubro_va_con_digitos(self, compras_rubro):
        with pytest.raises(ValueError, match="catálogo|digitos|dígitos"):
            h.compras_estado(2025, buscar="neumatic", rubro="neumaticos")


class TestFechaDeAdjudicacionImposible:
    """La ARCE trae `awards[].date` = 1970-01-01 en algunas filas: pedirle al BCU ese mes rompía el año entero."""

    @pytest.mark.parametrize("moneda", ["UYU", "USD"])
    def test_se_convierte_con_la_fecha_del_registro(self, cache_temporal, monkeypatch, moneda):
        falso = BcuFalso(valor=lambda d: 40.0)
        monkeypatch.setattr(bcu, "descargar", falso)
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        rota = _adj(1, IM, [_item("FECHA ROTA", 1, 10, moneda)])
        rota["awards"][0]["date"] = "1970-01-01T00:00:00Z"
        adjs = [rota, _adj(2, IM, [_item("AMBULANCIA", 1, 1000, "USD")])]
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx((10 if moneda == "UYU" else 400) + 40000)
        assert not [m for m in falso.bajadas if m < "2002"]

    def test_solo_se_piden_al_bcu_los_meses_que_usa_un_item_en_otra_moneda(self, cache_temporal, monkeypatch):
        """Una compra en pesos de hace años no puede arrastrar la serie del BCU por todo el intervalo."""
        falso = BcuFalso(valor=lambda d: 40.0)
        monkeypatch.setattr(bcu, "descargar", falso)
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        vieja = _adj(1, IM, [_item("REGULARIZACION", 1, 10)])
        vieja["awards"][0]["date"] = "2014-04-15T00:00:00Z"
        usd = [_adj(2, IM, [_item("A", 1, 1000, "USD")]), _adj(3, IM, [_item("B", 1, 1, "USD")])]
        usd[1]["awards"][0]["date"] = "2021-05-25T00:00:00Z"
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": [vieja, *usd]}))
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(10 + 40000 + 40)
        assert sorted(falso.bajadas) == ["2021-05", "2025-03"]

    @pytest.mark.parametrize(("dia", "meses"), [("05", ["2025-03"]), ("01", ["2025-02", "2025-03"])])
    def test_el_mes_anterior_se_pide_solo_si_hace_falta(self, cache_temporal, monkeypatch, dia, meses):
        """El 01/03/2025 fue sábado: la cotización está en febrero. El 05/03 tiene la suya en marzo."""
        falso = BcuFalso(valor=lambda d: 40.0)
        monkeypatch.setattr(bcu, "descargar", falso)
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        adj = _adj(1, IM, [_item("A", 1, 1000, "USD")], fecha=f"2025-03-{dia}T10:00:00Z")
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": [adj]}))
        assert h.compras_estado(2025)["total_pesos"] == pytest.approx(40000)
        assert sorted(falso.bajadas) == meses


class BcuQueRechaza(BcuFalso):
    """Como `BcuFalso`, pero en los meses de `rechazados` contesta lo que contestó el BCU en el issue #41:
    status 0, codigoerror 100 («No existe cotización para la fecha indicada»)."""

    def __init__(self, rechazados: set[str], **kw):
        super().__init__(**kw)
        self.rechazados = rechazados

    def __call__(self, moneda, desde, hasta, destino):
        if desde not in self.rechazados:
            return super().__call__(moneda, desde, hasta, destino)
        self.bajadas.append(desde)
        p = destino / f"{moneda}_{desde}.xml"
        p.write_text(xml_bcu([], status=0, codigo=100), encoding="utf-8")
        return [p]


class TestMesQueElBcuRechaza:
    """Issue #41: un solo mes que el BCU rechaza no puede tumbar el año entero."""

    def _zip(self, cache_temporal, releases):
        carpeta = cache_temporal / "compras"
        carpeta.mkdir(parents=True)
        with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": releases}))

    def test_los_items_de_ese_mes_quedan_sin_convertir_y_el_resto_se_suma(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuQueRechaza({"2021-05"}))
        francos = _adj(1, IM, [_item("REPUESTO", 2, 50, "CHF")])
        francos["awards"][0]["date"] = "2021-05-25T00:00:00Z"
        self._zip(
            cache_temporal,
            [francos, _adj(2, IM, [_item("AMBULANCIA", 1, 1000, "USD")]), _adj(3, IM, [_item("GUANTES", 1, 10)])],
        )
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(40000 + 10)
        assert r["sin_convertir"] == {"CHF": 100.0}
        assert "CHF" in r["aviso"] and "2021-05" in r["aviso"] and "sin_convertir" in r["aviso"]
        assert [o["adjudicaciones"] for o in r["organismos"]] == [2]  # el ítem en francos no suma al organismo

    def test_tampoco_tumba_el_año_si_el_rechazado_es_el_mes_anterior(self, cache_temporal, monkeypatch):
        """El 01/03/2025 fue sábado: hay que mirar febrero, y si el BCU rechaza febrero el ítem no se convierte."""
        monkeypatch.setattr(bcu, "descargar", BcuQueRechaza({"2025-02"}))
        sabado = _adj(1, IM, [_item("A", 1, 1000, "USD")], fecha="2025-03-01T10:00:00Z")
        self._zip(cache_temporal, [sabado, _adj(2, IM, [_item("B", 1, 5, "USD")], fecha="2025-03-05T10:00:00Z")])
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(5 * 40.0)
        assert r["sin_convertir"] == {"USD": 1000.0}
        assert "2025-02" in r["aviso"]

    def test_un_fallo_de_red_sigue_subiendo(self, cache_temporal, monkeypatch):
        """Sin red no hay año que contar: se avisa con el error, no con un total al que le falta la moneda."""

        def sin_red(*a, **kw):
            raise OSError("sin red")

        monkeypatch.setattr(bcu, "descargar", sin_red)
        self._zip(cache_temporal, [_adj(1, IM, [_item("A", 1, 1000, "USD")])])
        with pytest.raises(OSError, match="sin red"):
            h.compras_estado(2025)


def _zip_de(carpeta, adjs, llamados=()):
    """Escribe el ZIP anual que lee `compras_estado`, con llamados aparte si los hay."""
    carpeta.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(carpeta / "2025.zip", "w") as z:
        z.writestr("2025/a-03-2025.json", json.dumps({"releases": adjs}))
        if llamados:
            z.writestr("2025/l-02-2025.json", json.dumps({"releases": llamados}))
    return carpeta


@pytest.fixture
def compras_concentracion(cache_temporal, monkeypatch):
    """Cuarenta procesos de la IM: cuatro proveedores grandes y veinte chicos de 50 pesos.

    Total 21.000: A 8.000 en 8 procesos, B 6.000 en 6, C 5.000 en 5, D 1.000 en 1 y veinte de 50.
    """
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    adjs, ocid = [], 0
    for nombre, cuantos, importe in (("A", 8, 1000), ("B", 6, 1000), ("C", 5, 1000), ("D", 1, 1000)):
        for _ in range(cuantos):
            ocid += 1
            adjs.append(_adj(ocid, IM, [_item("OBRA", 1, importe)], proveedor=(f"R/{nombre}", f"EMPRESA {nombre}")))
    for n in range(20):
        ocid += 1
        adjs.append(_adj(ocid, IM, [_item("OBRA", 1, 50)], proveedor=(f"R/CHICO{n}", f"EMPRESA CHICA {n}")))
    return _zip_de(cache_temporal / "compras", adjs)


@pytest.fixture
def compras_dispersa(cache_temporal, monkeypatch):
    """Veinticinco procesos, un proveedor distinto en cada uno: no hay concentración que señalar."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    adjs = [_adj(n, IM, [_item("OBRA", 1, 100)], proveedor=(f"R/{n}", f"EMPRESA {n}")) for n in range(1, 26)]
    return _zip_de(cache_temporal / "compras", adjs)


class TestSenalesDeConcentracion:
    def test_reparte_el_importe_entre_proveedores_sin_tocar_los_importes(self, compras_concentracion):
        c = h.compras_estado(2025)["senales"]["concentracion"]
        assert c["proveedores"] == 24
        assert c["importe_pesos"] == 21000.0
        assert c["importe_sin_proveedor_pesos"] == 0.0 and c["cobertura"] == 1.0
        assert c["pct_top_1"] == 38.1
        assert c["pct_top_5"] == 95.48
        assert c["pct_top_10"] == 96.67
        assert [d["procesos"] for d in c["dominantes"]] == [8, 6, 5, 1, 1]

    def test_los_porcentajes_son_monotonos_y_no_pasan_de_cien(self, compras_concentracion):
        c = h.compras_estado(2025)["senales"]["concentracion"]
        assert c["pct_top_1"] <= c["pct_top_5"] <= c["pct_top_10"] <= 100.0

    def test_no_identifica_al_proveedor_y_deja_el_ocid_para_mirarlo(self, compras_concentracion):
        """El archivo trae nombre y RUT; la respuesta no: deja `ocids` para abrir el expediente."""
        r = h.compras_estado(2025)
        texto = json.dumps(r)
        assert "EMPRESA" not in texto
        assert "R/A" not in texto and "CHICO" not in texto
        assert r["senales"]["concentracion"]["dominantes"][0]["ocids"] == [
            "ocds-yfs5dr-1",
            "ocds-yfs5dr-2",
            "ocds-yfs5dr-3",
        ]

    def test_los_porcentajes_no_cambian_con_la_cantidad_pedida(self, compras_concentracion):
        """`cantidad` recorta las listas de salida, no la base de las señales."""
        assert h.compras_estado(2025, cantidad=1)["senales"] == h.compras_estado(2025, cantidad=50)["senales"]

    def test_la_concentracion_alta_se_avisa_en_prosa_y_estructurada(self, compras_concentracion):
        r = h.compras_estado(2025)
        avisos = {a["codigo"]: a for a in r["avisos"]}
        assert "concentracion_alta" in avisos
        assert avisos["concentracion_alta"]["evidencia"]["pct_top_5"] == 95.48
        assert "Los cinco mayores proveedores" in r["aviso"]

    def test_una_base_dispersa_no_dispara_el_aviso(self, compras_dispersa):
        r = h.compras_estado(2025)
        assert "concentracion_alta" not in [a["codigo"] for a in r["avisos"]]
        assert r["senales"]["concentracion"]["pct_top_5"] == 20.0

    def test_el_importe_sin_proveedor_queda_en_el_denominador_y_se_avisa(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [_adj(n, IM, [_item("OBRA", 1, 100)], proveedor=(f"R/{n}", "EMPRESA")) for n in range(1, 26)]
        adjs.append(_adj(99, IM, [_item("OBRA", 1, 2500)], proveedor=None))
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_estado(2025)
        c = r["senales"]["concentracion"]
        assert c["importe_pesos"] == 5000.0
        assert c["importe_sin_proveedor_pesos"] == 2500.0
        assert c["cobertura"] == 0.5
        assert c["pct_top_5"] == 10.0
        assert "importe_sin_proveedor" in [a["codigo"] for a in r["avisos"]]

    def test_con_pocos_procesos_no_se_avisa_concentracion(self, compras_con_modalidad):
        r = h.compras_estado(2025)
        codigos = [a["codigo"] for a in r["avisos"]]
        assert "base_chica_para_senales" in codigos
        assert "concentracion_alta" not in codigos and "sin_modalidad_alta" not in codigos


class TestSenalModalidad:
    def test_cuenta_procesos_y_adjudicaciones_por_separado(self, cache_temporal, monkeypatch):
        """Un proceso con dos proveedores adjudicados es una fila por proveedor, y no dos procesos."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [
            _adj(1, IM, [_item("A", 1, 100)], proveedor=("R/1", "UNO")),
            _adj(1, IM, [_item("A", 1, 200)], proveedor=("R/2", "DOS")),
            _adj(2, IM, [_item("B", 1, 300)]),
        ]
        _zip_de(cache_temporal / "compras", adjs, [_llamado(1, "Licitación Abreviada")])
        m = h.compras_estado(2025)["senales"]["modalidad"]
        assert (m["procesos"], m["con_modalidad"], m["sin_modalidad"]) == (2, 1, 1)
        assert m["adjudicaciones"] == 3
        assert m["pct_sin_modalidad_procesos"] == 50.0
        assert m["pct_sin_modalidad_adjudicaciones"] == 33.33
        assert m["por_modalidad"] == {"Licitación Abreviada": 1}

    def test_el_filtro_de_modalidad_no_vuelve_cero_la_falta_de_modalidad(self, compras_con_modalidad):
        m = h.compras_estado(2025, modalidad="compra directa")["senales"]["modalidad"]
        assert (m["procesos"], m["sin_modalidad"]) == (3, 1)
        assert m["pct_sin_modalidad_procesos"] == 33.33

    def test_la_concentracion_tampoco_cambia_con_el_filtro_de_modalidad(self, compras_con_modalidad):
        todas = h.compras_estado(2025)["senales"]["concentracion"]
        directa = h.compras_estado(2025, modalidad="compra directa")["senales"]["concentracion"]
        assert todas == directa

    def test_lo_que_no_se_convierte_sale_del_importe_pero_no_de_la_modalidad(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuQueRechaza({"2021-05"}))
        francos = _adj(1, IM, [_item("REPUESTO", 2, 50, "CHF")])
        francos["awards"][0]["date"] = "2021-05-25T00:00:00Z"
        _zip_de(cache_temporal / "compras", [francos, _adj(2, IM, [_item("GUANTES", 1, 10)])])
        r = h.compras_estado(2025)
        assert r["senales"]["concentracion"]["importe_pesos"] == 10.0
        assert r["senales"]["modalidad"]["procesos"] == 2

    def test_con_la_base_chica_no_hay_aviso_ni_un_porcentaje_inventado(self, compras_con_modalidad):
        m = h.compras_estado(2025)["senales"]["modalidad"]
        assert m["pct_sin_modalidad_procesos"] == 33.33
        assert m["procesos"] < estado.MINIMO_PROCESOS_SENALES


class TestAvisosEstructurados:
    def test_el_item_dominante_llega_con_su_ocid_y_su_motivo(self, compras_2025, monkeypatch):
        monkeypatch.setattr(estado, "MINIMO_ITEMS_AVISO", 3)
        r = h.compras_estado(2025)
        avisos = {a["codigo"]: a for a in r["avisos"]}
        assert "item_dominante" in avisos
        assert avisos["item_dominante"]["evidencia"]["ocid"] == "ocds-yfs5dr-1"
        assert avisos["item_dominante"]["evidencia"]["descripcion"] == "ALAMBRADO"

    def test_sin_avisos_la_lista_queda_vacia_y_la_prosa_tambien(self, compras_2025):
        r = h.compras_estado(2025, organismo="intendencia de montevideo")
        assert r["aviso"] == ""
        assert [a["codigo"] for a in r["avisos"]] == ["base_chica_para_senales"]

    def test_cada_aviso_es_serializable_y_trae_codigo_alcance_motivo_y_evidencia(self, compras_concentracion):
        r = h.compras_estado(2025)
        for aviso in r["avisos"]:
            assert set(aviso) == {"codigo", "alcance", "motivo", "evidencia"}
            assert isinstance(aviso["motivo"], str) and aviso["motivo"]
            assert json.loads(json.dumps(aviso)) == aviso


class TestClaveDeProveedor:
    def test_la_clave_es_un_hash_y_no_el_rut_del_proveedor(self):
        """El servidor agrupa por proveedor sin retener su documento: en memoria queda un hash de 16 hex."""
        compactas = estado._compactar_adjudicaciones(
            [
                {
                    "ocid": "ocds-1",
                    "fecha": date(2025, 3, 5),
                    "fecha_adjudicacion": None,
                    "comprador": {"id": "1", "nombre": "UNO"},
                    "proveedor": {"id": "R/210000000019", "nombre": "PERSONA FISICA"},
                    "estado": "active",
                    "modalidad": None,
                    "items": [],
                    "importes": {},
                    "sin_moneda": 0.0,
                }
            ]
        )
        clave = compactas[0]["proveedor_clave"]
        assert clave and clave != "R/210000000019" and len(clave) == 16
        assert all(c in "0123456789abcdef" for c in clave)
        assert "210000000019" not in repr(compactas)

    def test_el_mismo_proveedor_da_la_misma_clave_y_otro_proveedor_otra(self, compras_concentracion):
        proveedores = {d["puesto"]: d for d in h.compras_estado(2025)["senales"]["concentracion"]["dominantes"]}
        assert len(proveedores) == 5  # cinco puestos distintos, cinco claves distintas


class TestUnProveedorConVariosItems:
    def test_cuenta_un_proceso_aunque_el_proveedor_tenga_varios_items(self, cache_temporal, monkeypatch):
        """El proceso se cuenta una vez por proveedor; sumar el importe sí es por ítem."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [_adj(n, IM, [_item("OBRA", 1, 100)], proveedor=(f"R/{n}", f"EMPRESA {n}")) for n in range(1, 26)]
        adjs[0] = _adj(1, IM, [_item("OBRA", 2, 500), _item("OBRA CHICA", 1, 1000)], proveedor=("R/1", "EMPRESA 1"))
        _zip_de(cache_temporal / "compras", adjs)
        c = h.compras_estado(2025)["senales"]["concentracion"]
        primero = c["dominantes"][0]
        assert primero["procesos"] == 1
        assert primero["importe_pesos"] == 2000.0


class TestInvariantesDeLasSenales:
    def test_sin_filtro_de_modalidad_el_importe_de_las_senales_es_el_total(self, compras_2025):
        """La base de las señales es la misma que la del total cuando no se filtra por modalidad."""
        r = h.compras_estado(2025, organismo="Intendencia de Montevideo")
        assert r["senales"]["concentracion"]["importe_pesos"] == r["total_pesos"]
        assert r["senales"]["concentracion"]["importe_pesos"] > 0

    def test_lo_que_no_tiene_moneda_no_entra_en_la_concentracion(self, compras_2025):
        """`sin_moneda` no se suma al total ni, por lo tanto, al denominador de los porcentajes."""
        r = h.compras_estado(2025, organismo="Intendencia de Montevideo")
        assert r["sin_moneda"] == 77.0
        assert r["senales"]["concentracion"]["importe_pesos"] == r["total_pesos"]

    def test_la_suma_de_los_dominantes_cierra_con_el_top_cinco(self, compras_concentracion):
        """Cada dominante trae su porcentaje redondeado; la suma puede diferir en centésimas."""
        c = h.compras_estado(2025)["senales"]["concentracion"]
        suma = sum(d["pct_del_importe"] for d in c["dominantes"])
        assert abs(suma - c["pct_top_5"]) <= 0.05

    def test_la_modalidad_por_proceso_nunca_es_menor_que_la_de_filas_en_este_archivo(self, compras_concentracion):
        """Cada proceso aporta al menos una fila: si una fila no trae modalidad, su proceso tampoco."""
        m = h.compras_estado(2025)["senales"]["modalidad"]
        assert m["sin_modalidad"] <= m["adjudicaciones"]
        assert m["con_modalidad"] + m["sin_modalidad"] == m["procesos"]


@pytest.fixture
def compras_dos_organismos(cache_temporal, monkeypatch):
    """UTE con un solo proveedor en 25 procesos y la IM con 25 proveedores distintos en 25 procesos."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    adjs = [_adj(n, UTE, [_item("ENERGIA", 1, 1000)], proveedor=("R/UNICO", "EMPRESA UNICA")) for n in range(1, 26)]
    adjs += [_adj(100 + n, IM, [_item("PAPEL", 1, 100)], proveedor=(f"R/{n}", f"PROVEEDOR {n}")) for n in range(1, 26)]
    return _zip_de(cache_temporal / "compras", adjs)


class TestSenalesPorOrganismo:
    def test_ordena_por_importe_y_da_las_dos_senales_de_cada_uno(self, compras_dos_organismos):
        filas = h.compras_estado(2025)["senales"]["por_organismo"]
        assert [f["nombre"] for f in filas] == [UTE[1], IM[1]]
        ute, im = filas
        assert ute["importe_pesos"] == 25000.0 and im["importe_pesos"] == 2500.0
        assert (ute["proveedores"], ute["pct_top_1"]) == (1, 100.0)
        assert (im["proveedores"], im["pct_top_5"]) == (25, 20.0)
        assert ute["procesos"] == im["procesos"] == 25

    def test_la_fila_coincide_con_la_consulta_de_ese_organismo(self, compras_dos_organismos):
        """La fila del ranking es la misma base que pedir ese organismo solo: si difiere, una de las dos miente."""
        filas = {f["nombre"]: f for f in h.compras_estado(2025)["senales"]["por_organismo"]}
        sola = h.compras_estado(2025, organismo="Intendencia de Montevideo")
        im = filas[IM[1]]
        assert im["importe_pesos"] == sola["senales"]["concentracion"]["importe_pesos"]
        assert im["cobertura"] == sola["senales"]["concentracion"]["cobertura"]
        assert im["pct_top_1"] == sola["senales"]["concentracion"]["pct_top_1"]
        assert im["pct_top_5"] == sola["senales"]["concentracion"]["pct_top_5"]
        assert im["proveedores"] == sola["senales"]["concentracion"]["proveedores"]
        modalidad = sola["senales"]["modalidad"]
        assert (im["procesos"], im["sin_modalidad"]) == (modalidad["procesos"], modalidad["sin_modalidad"])

    def test_la_lista_se_recorta_con_cantidad_sin_tocar_los_porcentajes(self, compras_dos_organismos):
        filas = h.compras_estado(2025, cantidad=1)["senales"]["por_organismo"]
        assert len(filas) == 1 and filas[0]["nombre"] == UTE[1]
        assert filas[0]["pct_top_5"] == 100.0

    def test_la_suma_de_las_filas_cierra_con_el_importe_de_las_senales(self, compras_dos_organismos):
        senales = h.compras_estado(2025)["senales"]
        suma = sum(f["importe_pesos"] for f in senales["por_organismo"])
        assert suma == senales["concentracion"]["importe_pesos"]

    def test_no_identifica_proveedores(self, compras_dos_organismos):
        texto = json.dumps(h.compras_estado(2025)["senales"]["por_organismo"])
        assert "PROVEEDOR" not in texto and "EMPRESA" not in texto and "R/" not in texto

    def test_un_organismo_sin_importe_convertible_no_aparece(self, cache_temporal, monkeypatch):
        """El ranking cubre los organismos con importe en pesos: los demás quedan en `sin_convertir`."""
        monkeypatch.setattr(bcu, "descargar", BcuQueRechaza({f"2021-{m:02d}" for m in range(1, 13)}))
        francos = _adj(1, UTE, [_item("REPUESTO", 2, 50, "CHF")])
        francos["awards"][0]["date"] = "2021-05-25T00:00:00Z"
        _zip_de(cache_temporal / "compras", [francos, _adj(2, IM, [_item("PAPEL", 1, 10)])])
        r = h.compras_estado(2025)
        assert [f["nombre"] for f in r["senales"]["por_organismo"]] == [IM[1]]
        assert r["sin_convertir"] == {"CHF": 100.0}
        assert r["senales"]["concentracion"]["importe_pesos"] == 10.0

    def test_con_buscar_el_ranking_es_del_producto_y_no_del_organismo(self, compras_dos_organismos):
        filas = h.compras_estado(2025, buscar="papel")["senales"]["por_organismo"]
        assert [f["nombre"] for f in filas] == [IM[1]]
        assert filas[0]["importe_pesos"] == 2500.0 and filas[0]["pct_top_5"] == 20.0

    def test_los_umbrales_viajan_en_la_respuesta_y_no_se_despegan_de_las_constantes(self, compras_concentracion):
        """El consumidor tiene que poder aplicar el mismo umbral a cada fila del ranking sin leer el código."""
        u = h.compras_estado(2025)["senales"]["umbrales"]
        assert u == {
            "concentracion_pct": estado.UMBRAL_CONCENTRACION_PCT,
            "sin_modalidad_pct": estado.UMBRAL_SIN_MODALIDAD_PCT,
            "minimo_procesos": estado.MINIMO_PROCESOS_SENALES,
        }

    def test_una_fila_del_ranking_se_puede_clasificar_con_los_umbrales_de_la_respuesta(self, compras_concentracion):
        r = h.compras_estado(2025)
        fila = r["senales"]["por_organismo"][0]
        u = r["senales"]["umbrales"]
        assert fila["procesos"] >= u["minimo_procesos"]
        assert fila["pct_top_5"] >= u["concentracion_pct"]
        assert "concentracion_alta" in [a["codigo"] for a in r["avisos"]]


class TestComprasDeUnProveedor:
    """El documento lo aporta quien pregunta: la respuesta agrega importes y nunca devuelve el nombre."""

    def test_encuentra_al_proveedor_por_el_rut_en_cualquier_forma(self, compras_concentracion):
        for escrito in ("R/A", "R/A".lower()):
            r = h.compras_proveedor(2025, escrito)
            assert r["documento"] == "R/A" and r["importe_pesos"] == 8000.0

    def test_docena_de_digitos_sueltos_se_busca_como_rut(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [_adj(1, IM, [_item("OBRA", 2, 500)], proveedor=("R/210000000019", "EMPRESA UNO"))]
        _zip_de(cache_temporal / "compras", adjs)
        for escrito in ("210000000019", "21.000.000.0019"):
            r = h.compras_proveedor(2025, escrito)
            assert r["documento"] == "R/210000000019" and r["importe_pesos"] == 1000.0

    def test_un_documento_de_ocho_digitos_se_busca_como_cedula(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [_adj(1, IM, [_item("OBRA", 1, 300)], proveedor=("C/12345672", "PERSONA FISICA"))]
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_proveedor(2025, "1.234.567-2")
        assert r["documento"] == "C/12345672" and r["importe_pesos"] == 300.0

    def test_no_devuelve_el_nombre_y_deja_los_ocid(self, compras_concentracion):
        r = h.compras_proveedor(2025, "R/A")
        texto = json.dumps(r)
        assert "EMPRESA" not in texto
        assert r["organismos"][0]["ocids"][0] == "ocds-yfs5dr-1"

    def test_cuenta_procesos_y_adjudicaciones_por_separado(self, compras_concentracion):
        r = h.compras_proveedor(2025, "R/A")
        assert r["procesos"] == 8 and r["adjudicaciones"] == 8

    def test_con_organismo_da_la_parte_que_le_toca(self, compras_concentracion):
        """8.000 de 21.000 en la IM: el 38,1 % del importe del organismo."""
        r = h.compras_proveedor(2025, "R/A", organismo="Intendencia de Montevideo")
        assert r["importe_pesos"] == 8000.0
        assert r["organismos"][0]["pct_del_organismo"] == 38.1

    def test_sin_organismo_no_inventa_la_parte(self, compras_concentracion):
        assert h.compras_proveedor(2025, "R/A")["organismos"][0]["pct_del_organismo"] is None

    def test_un_documento_que_no_figura_se_rechaza_con_motivo(self, compras_concentracion):
        with pytest.raises(ValueError, match="no figura en las adjudicaciones activas de 2025"):
            h.compras_proveedor(2025, "R/999999999999")

    def test_un_documento_que_no_es_una_identificacion_se_rechaza_con_las_formas(self, compras_concentracion):
        with pytest.raises(ValueError, match="R/210000000019"):
            h.compras_proveedor(2025, "una empresa cualquiera")

    def test_siete_digitos_no_se_adivinan(self, compras_concentracion):
        with pytest.raises(ValueError, match="no es una identificación"):
            h.compras_proveedor(2025, "1234567")

    def test_el_total_coincide_con_el_que_da_la_consulta_del_organismo(self, compras_dos_organismos):
        """Si los dos caminos convierten distinto, una de las dos cifras está mal."""
        todo = h.compras_estado(2025, organismo="Intendencia de Montevideo")["total_pesos"]
        repartido = sum(h.compras_proveedor(2025, f"R/{n}")["importe_pesos"] for n in range(1, 26))
        assert repartido == pytest.approx(todo, abs=0.02)

    def test_lo_que_no_se_convierte_se_avisa_y_no_se_suma(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuQueRechaza({f"2021-{m:02d}" for m in range(1, 13)}))
        francos = _adj(1, IM, [_item("REPUESTO", 2, 50, "CHF")], proveedor=("R/1", "EMPRESA"))
        francos["awards"][0]["date"] = "2021-05-25T00:00:00Z"
        _zip_de(cache_temporal / "compras", [francos])
        r = h.compras_proveedor(2025, "R/1")
        assert r["importe_pesos"] == 0.0 and r["sin_convertir"] == {"CHF": 100.0}
        assert "CHF" in r["aviso"]


class TestPivotePorOcid:
    """Entrar por una adjudicación: el mismo proveedor en otros organismos, sin decir quién es."""

    @pytest.fixture
    def compras_mismo_proveedor(self, cache_temporal, monkeypatch):
        """El mismo proveedor en dos organismos, más dos ajenos."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [
            _adj(1, IM, [_item("OBRA", 1, 5000)], proveedor=("R/1", "EMPRESA UNO")),
            _adj(2, IM, [_item("OBRA", 1, 1000)], proveedor=("R/2", "EMPRESA DOS")),
            _adj(3, UTE, [_item("OBRA", 1, 3000)], proveedor=("R/1", "EMPRESA UNO")),
            _adj(4, UTE, [_item("OBRA", 1, 2000)], proveedor=("R/3", "EMPRESA TRES")),
        ]
        return _zip_de(cache_temporal / "compras", adjs)

    def test_por_ocid_encuentra_el_mismo_proveedor_en_los_otros_organismos(self, compras_mismo_proveedor):
        r = h.compras_proveedor(2025, ocid="ocds-yfs5dr-1")
        assert r["ocid"] == "ocds-yfs5dr-1" and r["documento"] is None
        assert r["importe_pesos"] == 8000.0 and r["procesos"] == 2
        assert [o["nombre"] for o in r["organismos"]] == [IM[1], UTE[1]]
        assert sum(o["importe_pesos"] for o in r["organismos"]) == 8000.0

    def test_las_dos_entradas_dan_los_mismos_numeros(self, compras_mismo_proveedor):
        por_ocid = h.compras_proveedor(2025, ocid="ocds-yfs5dr-1")
        por_documento = h.compras_proveedor(2025, "R/1")
        for campo in ("importe_pesos", "procesos", "adjudicaciones", "organismos"):
            assert por_ocid[campo] == por_documento[campo], campo

    def test_por_ocid_no_devuelve_el_documento_ni_el_nombre(self, compras_mismo_proveedor):
        r = h.compras_proveedor(2025, ocid="ocds-yfs5dr-1")
        texto = json.dumps(r)
        assert "R/1" not in texto and "EMPRESA" not in texto

    def test_por_ocid_con_organismo_da_la_parte_de_ese_organismo(self, compras_mismo_proveedor):
        r = h.compras_proveedor(2025, ocid="ocds-yfs5dr-3", organismo="Intendencia de Montevideo")
        assert r["importe_pesos"] == 5000.0
        assert r["organismos"][0]["pct_del_organismo"] == 83.33

    def test_un_ocid_que_no_esta_se_rechaza_sin_inventar(self, compras_mismo_proveedor):
        with pytest.raises(ValueError, match="no está en el archivo de 2025"):
            h.compras_proveedor(2025, ocid="ocds-yfs5dr-9999")

    def test_una_adjudicacion_sin_proveedor_no_tiene_a_quien_seguir(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        _zip_de(cache_temporal / "compras", [_adj(1, IM, [_item("OBRA", 1, 10)], proveedor=None)])
        with pytest.raises(ValueError, match="no trae proveedor"):
            h.compras_proveedor(2025, ocid="ocds-yfs5dr-1")

    def test_hay_que_pasar_una_de_las_dos_entradas_y_solo_una(self, compras_mismo_proveedor):
        with pytest.raises(ValueError, match="uno de los dos"):
            h.compras_proveedor(2025)
        with pytest.raises(ValueError, match="uno de los dos"):
            h.compras_proveedor(2025, "R/1", ocid="ocds-yfs5dr-1")

    def test_la_lista_de_organismos_dice_cuantos_son_en_total(self, compras_mismo_proveedor):
        """Con la lista recortada, `organismos_total` es la respuesta a «¿aparece en muchos?»."""
        r = h.compras_proveedor(2025, ocid="ocds-yfs5dr-1", cantidad=1)
        assert len(r["organismos"]) == 1
        assert r["organismos_total"] == 2


class TestElRechazoDelAnoApuntaALaHerramientaCorrecta:
    """Desde la 0.31.0 el servidor sí sirve el año en curso, con `adjudicaciones_recientes`."""

    def test_el_ano_en_curso_manda_a_la_api_y_no_dice_que_solo_hay_cerrados(self, compras_2025, monkeypatch):
        from uydatos import compras

        monkeypatch.setattr(
            compras,
            "descargar",
            lambda anio, destino: (_ for _ in ()).throw(
                compras.ComprasInvalido(f"{compras.DATASET}: no hay «Compras {anio}»")
            ),
        )
        with pytest.raises(ValueError) as e:
            h.compras_estado(2026)
        texto = str(e.value)
        assert "adjudicaciones_recientes" in texto and "adjudicacion" in texto
        assert "año cerrado" in texto and "OCDS" in texto

    def test_un_ano_futuro_tampoco_promete_una_lista_que_no_da(self, compras_2025):
        with pytest.raises(ValueError) as e:
            h.compras_estado(2027, hoy=date(2026, 12, 17))
        texto = str(e.value)
        assert "es futuro" in texto and "adjudicaciones_recientes" in texto
        assert "lista los que hay" not in texto


class TestListasRecortadas:
    """Cuando una lista se corta con `cantidad`, la respuesta dice cuántos quedaron afuera."""

    def test_organismos_y_el_ranking_dicen_su_total(self, compras_dos_organismos):
        r = h.compras_estado(2025, cantidad=1)
        assert len(r["organismos"]) == 1 and r["organismos_total"] == 2
        assert len(r["senales"]["por_organismo"]) == 1 and r["senales"]["por_organismo_total"] == 2

    def test_con_la_lista_entera_el_total_coincide(self, compras_dos_organismos):
        r = h.compras_estado(2025)
        assert r["organismos_total"] == len(r["organismos"]) == 2
        assert r["senales"]["por_organismo_total"] == len(r["senales"]["por_organismo"]) == 2


class TestLaNotaDiceAQuienLeFalta:
    """Que un organismo no esté en el archivo no es que no haya comprado: la nota lo tiene que decir."""

    def test_la_nota_nombra_las_intendencias_que_no_publican(self, compras_2025):
        nota = h.compras_estado(2025)["nota"]
        for departamento in ("Durazno", "Lavalleja", "Maldonado", "Rocha", "Soriano"):
            assert departamento in nota, f"la nota no nombra {departamento}"
        assert "no es que no haya comprado" in nota
        # La medición va con fecha: una lista sin fecha es un rumor.
        assert "2026-12-17" in nota


def test_dos_cache_con_el_mismo_mtime_no_se_mezclan(tmp_path, monkeypatch):
    """El memo de compras no puede confundir dos ZIP de distinta carpeta con el mismo mtime."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))

    def preparar(carpeta, monto):
        (carpeta / "compras").mkdir(parents=True)
        with zipfile.ZipFile(carpeta / "compras" / "2025.zip", "w") as z:
            z.writestr("2025/a-03-2025.json", json.dumps({"releases": [_adj(1, IM, [_item("X", 1, monto)])]}))
        return carpeta / "compras" / "2025.zip"

    a = preparar(tmp_path / "a", 100)
    b = preparar(tmp_path / "b", 200)
    ahora = time.time()
    os.utime(a, (ahora, ahora))
    os.utime(b, (ahora, ahora))

    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path / "a"))
    assert h.compras_estado(2025)["total_pesos"] == 100.0

    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path / "b"))
    assert h.compras_estado(2025)["total_pesos"] == 200.0


SALTO = ("80-1", "Intendencia de Salto")
CETP = ("25-4", "Consejo de Educación Técnico-Profesional")
EMPRESA = ("R/211111110011", "EMPRESA VIAL")


@pytest.fixture
def compras_duplicadas(cache_temporal, monkeypatch):
    """Salto publica una obra dos veces (10 y 11); el CETP, una compra chica tres veces (20, 21 y 22).

    12 repite los ítems otro día, 13 con otro proveedor y 14 es otra compra: ninguno es copia de nada.
    Total en pesos 4.650; las copias sobrantes son 11 (1.000), 21 y 22 (50 cada una).
    """
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    obra = [_item("OBRA VIAL", 1, 1000)]
    dia = "2025-08-13T00:00:00Z"
    adjs = [
        _adj(10, SALTO, obra, proveedor=EMPRESA, fecha_adjudicacion=dia),
        _adj(11, SALTO, obra, proveedor=EMPRESA, fecha_adjudicacion=dia, fecha="2025-09-01T10:00:00Z"),
        _adj(12, SALTO, obra, proveedor=EMPRESA, fecha_adjudicacion="2025-08-14T00:00:00Z"),
        _adj(13, SALTO, obra, proveedor=("R/219999990019", "OTRA EMPRESA"), fecha_adjudicacion=dia),
        _adj(14, SALTO, [_item("BALASTO", 1, 500)], proveedor=EMPRESA, fecha_adjudicacion=dia),
    ]
    adjs += [
        _adj(n, CETP, [_item("TONER", 1, 50)], proveedor=EMPRESA, fecha_adjudicacion="2024-12-20T00:00:00Z")
        for n in (20, 21, 22)
    ]
    return _zip_de(cache_temporal / "compras", adjs)


class TestPosiblesDuplicados:
    def test_las_copias_sobrantes_salen_del_total_depurado_y_no_del_total(self, compras_duplicadas):
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(4650)
        assert r["total_depurado"] == pytest.approx(4650 - 1000 - 50 - 50)
        assert r["importe_duplicado_pesos"] == pytest.approx(1100)
        assert r["posibles_duplicados_total"] == 3

    def test_cada_copia_dice_de_que_ocid_es_copia_y_cuanto_pesa(self, compras_duplicadas):
        r = h.compras_estado(2025)
        assert r["posibles_duplicados"] == [
            {"ocid": "ocds-yfs5dr-11", "igual_a": "ocds-yfs5dr-10", "organismo": SALTO[1], "importe_pesos": 1000.0},
            {"ocid": "ocds-yfs5dr-21", "igual_a": "ocds-yfs5dr-20", "organismo": CETP[1], "importe_pesos": 50.0},
            {"ocid": "ocds-yfs5dr-22", "igual_a": "ocds-yfs5dr-20", "organismo": CETP[1], "importe_pesos": 50.0},
        ]

    def test_otro_dia_otro_proveedor_u_otros_items_no_son_copia(self, compras_duplicadas):
        ocids = {d["ocid"] for d in h.compras_estado(2025)["posibles_duplicados"]}
        assert not ocids & {"ocds-yfs5dr-12", "ocds-yfs5dr-13", "ocds-yfs5dr-14"}

    def test_se_avisa_con_codigo_y_evidencia(self, compras_duplicadas):
        avisos = [a for a in h.compras_estado(2025)["avisos"] if a["codigo"] == "posibles_duplicados"]
        assert len(avisos) == 1
        assert avisos[0]["alcance"] == "total"
        assert avisos[0]["evidencia"]["copias"] == 3
        assert avisos[0]["evidencia"]["importe_pesos"] == pytest.approx(1100)
        assert avisos[0]["evidencia"]["ocid"] == "ocds-yfs5dr-11"
        assert "mismo comprador, proveedor, fecha e ítems): $1.100 " in avisos[0]["motivo"]

    def test_por_organismo_solo_cuenta_las_copias_de_ese_organismo(self, compras_duplicadas):
        r = h.compras_estado(2025, organismo="Intendencia de Salto")
        assert r["total_pesos"] == pytest.approx(4500)
        assert r["total_depurado"] == pytest.approx(3500)
        assert [d["ocid"] for d in r["posibles_duplicados"]] == ["ocds-yfs5dr-11"]

    def test_con_busqueda_la_copia_resta_solo_lo_que_se_busco(self, compras_duplicadas):
        r = h.compras_estado(2025, buscar="balasto")
        assert r["total_depurado"] == r["total_pesos"] == 500.0
        assert r["posibles_duplicados"] == [] and r["posibles_duplicados_total"] == 0
        assert not [a for a in r["avisos"] if a["codigo"] == "posibles_duplicados"]

    def test_cantidad_recorta_la_lista_y_no_el_conteo(self, compras_duplicadas):
        r = h.compras_estado(2025, cantidad=1)
        assert len(r["posibles_duplicados"]) == 1 and r["posibles_duplicados_total"] == 3
        assert r["importe_duplicado_pesos"] == pytest.approx(1100)


@pytest.fixture
def compras_imposible(cache_temporal, monkeypatch):
    """UTE: 25 compras de 1.000 y un alambrado de 850.000 × 461.611 (15.695 veces el resto de su año).
    IM: 25 de 100 y una obra de 2.000, que pasa el 20 % de la IM pero no es diez veces su resto.
    INAU: dos compras de 10 y una de 1.000: con tres ítems no hay resto que sirva de referencia.
    Cada compra repetida tiene otro proveedor: si no, serían copias para `posibles_duplicados`."""
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    inau = ("70", "Instituto del Niño y Adolescente del Uruguay")
    adjs = [_adj(n, UTE, [_item("ENERGIA", 1, 1000)], proveedor=(f"R/U{n}", "E")) for n in range(1, 26)]
    adjs.append(_adj(100, UTE, [_item("ALAMBRADO", 850000, 461611)]))
    adjs += [_adj(200 + n, IM, [_item("PAPEL", 1, 100)], proveedor=(f"R/M{n}", "E")) for n in range(1, 26)]
    adjs.append(_adj(300, IM, [_item("OBRA", 1, 2000)]))
    adjs += [_adj(400 + n, inau, [_item("TONER", 1, 10)], proveedor=(f"R/I{n}", "E")) for n in (1, 2)]
    adjs.append(_adj(403, inau, [_item("REFORMA", 1, 1000)]))
    return _zip_de(cache_temporal / "compras", adjs)


class TestRegistrosImposibles:
    def test_el_registro_que_supera_diez_veces_el_resto_del_comprador_sale_del_depurado(self, compras_imposible):
        r = h.compras_estado(2025)
        resto = 25 * 1000 + 25 * 100 + 2000 + 20 + 1000
        assert r["total_pesos"] == pytest.approx(850000 * 461611 + resto)
        assert r["total_depurado"] == pytest.approx(resto)
        assert r["items_depurados"] == 1

    def test_se_avisa_con_ocid_y_cuantas_veces_el_resto(self, compras_imposible):
        avisos = [a for a in h.compras_estado(2025)["avisos"] if a["codigo"] == "registro_imposible"]
        assert len(avisos) == 1
        e = avisos[0]["evidencia"]
        assert e["ocid"] == "ocds-yfs5dr-100" and e["descripcion"] == "ALAMBRADO"
        assert e["veces_el_resto"] == pytest.approx(850000 * 461611 / 25000, rel=1e-4)
        assert e["organismo"] == UTE[1]

    def test_una_obra_grande_pero_posible_no_se_descuenta(self, compras_imposible):
        r = h.compras_estado(2025, organismo="Intendencia de Montevideo")
        assert r["total_depurado"] == r["total_pesos"] == pytest.approx(25 * 100 + 2000)
        assert [a["codigo"] for a in r["avisos"]].count("item_dominante") == 1
        assert "registro_imposible" not in [a["codigo"] for a in r["avisos"]]

    def test_con_pocos_items_del_comprador_no_hay_referencia(self, compras_imposible):
        r = h.compras_estado(2025, organismo="Instituto del Niño y Adolescente del Uruguay")
        assert r["total_depurado"] == r["total_pesos"] == pytest.approx(1020)
        assert r["items_depurados"] == 0

    def test_la_marca_no_depende_del_filtro(self, compras_imposible):
        """El resto es el año entero del comprador: buscar el ítem solo no lo vuelve posible."""
        r = h.compras_estado(2025, buscar="alambrado")
        assert r["total_depurado"] == 0.0 and r["items_depurados"] == 1

    def test_un_item_en_dolares_no_se_marca(self, cache_temporal, monkeypatch):
        """Comparado con el resto en dólares, un edificio de US$ 120.000 parecía imposible."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        minas = ("44", "Dirección Nacional de Minería y Geología")
        adjs = [_adj(n, minas, [_item("TONER", 1, 500, "USD")], proveedor=(f"R/D{n}", "E")) for n in range(1, 22)]
        adjs.append(_adj(50, minas, [_item("EDIFICIO PARA DEPOSITO", 1, 120000, "USD")]))
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_estado(2025)
        assert r["total_depurado"] == r["total_pesos"] and r["items_depurados"] == 0


@pytest.fixture
def compras_repartida(cache_temporal, monkeypatch):
    """Salto: 25 compras chicas de 100 y una obra repartida entre dos empresas, 0,5 × 1.400 cada una.

    Cada fila es el 17,9 % de 3.900 y no pasa el 20 %; la obra entera es el 35,9 %. El mismo ítem en otro
    ocid (61) y otro precio en el mismo ocid (62) no se juntan con ella.
    """
    monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
    adjs = [_adj(n, SALTO, [_item("PAPEL", 1, 100)], proveedor=(f"R/S{n}", "E")) for n in range(1, 26)]
    obra = [_item("ACCESO A BELEN", 0.5, 1400)]
    adjs.append(_adj(60, SALTO, obra, proveedor=("R/211111110011", "EMPRESA A")))
    adjs.append(_adj(60, SALTO, obra, proveedor=("R/212222220012", "EMPRESA B")))
    return _zip_de(cache_temporal / "compras", adjs)


class TestItemRepartido:
    def test_la_obra_repartida_es_un_solo_item_con_dos_proveedores(self, compras_repartida):
        mayor = h.compras_estado(2025)["mayores_items"][0]
        assert mayor["ocid"] == "ocds-yfs5dr-60" and mayor["descripcion"] == "ACCESO A BELEN"
        assert mayor["cantidad"] == 1.0 and mayor["importe_pesos"] == 1400.0
        assert mayor["pct_del_total"] == pytest.approx(35.9, abs=0.01)
        assert mayor["proveedores"] == 2

    def test_junta_pasa_el_20_y_avisa(self, compras_repartida):
        r = h.compras_estado(2025)
        avisos = [a for a in r["avisos"] if a["codigo"] == "item_dominante"]
        assert len(avisos) == 1
        assert avisos[0]["evidencia"]["ocid"] == "ocds-yfs5dr-60"
        assert avisos[0]["evidencia"]["proveedores"] == 2
        assert "un solo ítem" in r["aviso"]

    def test_el_total_no_cambia(self, compras_repartida):
        r = h.compras_estado(2025)
        assert r["total_pesos"] == r["total_depurado"] == pytest.approx(3900)
        assert r["items"] == 27

    def test_otro_ocid_u_otro_precio_no_se_juntan(self, cache_temporal, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [
            _adj(60, SALTO, [_item("ACCESO A BELEN", 0.5, 1400)], proveedor=("R/A", "A")),
            _adj(61, SALTO, [_item("ACCESO A BELEN", 0.5, 1400)], proveedor=("R/B", "B")),
            _adj(62, SALTO, [_item("ACCESO A BELEN", 0.5, 1400)], proveedor=("R/C", "C")),
            _adj(62, SALTO, [_item("ACCESO A BELEN", 0.5, 1300)], proveedor=("R/D", "D")),
        ]
        _zip_de(cache_temporal / "compras", adjs)
        mayores = h.compras_estado(2025)["mayores_items"]
        assert [(m["ocid"][-2:], m["importe_pesos"], m["proveedores"]) for m in mayores] == [
            ("60", 700.0, 1),
            ("61", 700.0, 1),
            ("62", 700.0, 1),
            ("62", 650.0, 1),
        ]


class TestRevisionIndependiente:
    """Lo que encontró la revisión independiente de c9da154."""

    def test_con_modalidad_la_copia_cuyo_original_queda_afuera_no_se_descuenta(self, cache_temporal, monkeypatch):
        """La modalidad sale del llamado de cada ocid: la copia y su original pueden tener distinta. Si el
        original no entra en la consulta, la copia es la única vez que esa compra aparece."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        obra = [_item("OBRA VIAL", 1, 1000)]
        dia = "2025-08-13T00:00:00Z"
        adjs = [
            _adj(10, SALTO, obra, proveedor=EMPRESA, fecha_adjudicacion=dia),
            _adj(11, SALTO, obra, proveedor=EMPRESA, fecha_adjudicacion=dia),
        ]
        _zip_de(cache_temporal / "compras", adjs, llamados=[_llamado(11, "Compra Directa")])
        r = h.compras_estado(2025, modalidad="Compra Directa")
        assert r["total_pesos"] == pytest.approx(1000)
        assert r["total_depurado"] == pytest.approx(1000)
        assert r["posibles_duplicados"] == [] and r["posibles_duplicados_total"] == 0
        assert r["importe_duplicado_pesos"] == 0.0
        sin_filtro = h.compras_estado(2025)
        assert sin_filtro["total_depurado"] == pytest.approx(1000)
        assert sin_filtro["posibles_duplicados_total"] == 1

    def test_al_cambiar_de_anio_los_memos_no_retienen_el_anterior(self, cache_temporal, monkeypatch):
        """Se guarda un solo año en memoria: las marcas del año anterior no pueden retener su lista."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        carpeta = _zip_de(cache_temporal / "compras", [_adj(1, IM, [_item("X", 1, 100)])])
        anterior = [_adj(2, IM, [_item("Y", 1, 50)], fecha="2024-03-05T10:00:00Z")]
        with zipfile.ZipFile(carpeta / "2024.zip", "w") as z:
            z.writestr("2024/a-03-2024.json", json.dumps({"releases": anterior}))
        h.compras_estado(2025)
        estado._compras(2024)  # lo que hace otra herramienta de compras al pedir otro año
        vivo = next(iter(estado._compras_memo.values()))
        for memo in (estado._sobrantes_memo, estado._imposibles_memo):
            assert memo.get("de") is None or memo["de"] is vivo


class TestFilasDelMismoProveedor:
    def test_filas_repetidas_del_mismo_proveedor_no_se_juntan(self, cache_temporal, monkeypatch):
        """OSE i410825 (2024) trae dos veces «Rubros Globales 2025» del mismo proveedor, $763 millones cada
        una. No es un ítem repartido: juntarlas inventaba un ítem del doble que podía disparar el 20 %."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        adjs = [_adj(n, SALTO, [_item("PAPEL", 1, 100)], proveedor=(f"R/S{n}", "E")) for n in range(1, 26)]
        rubro = _item("RUBROS GLOBALES 2025", 1, 700)
        adjs.append(_adj(70, SALTO, [rubro, dict(rubro)], proveedor=EMPRESA))
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_estado(2025)
        filas = [(m["ocid"][-2:], m["cantidad"], m["importe_pesos"], m["proveedores"]) for m in r["mayores_items"][:2]]
        assert filas == [
            ("70", 1.0, 700.0, 1),
            ("70", 1.0, 700.0, 1),
        ]
        assert "item_dominante" not in [a["codigo"] for a in r["avisos"]]
        assert r["total_pesos"] == pytest.approx(3900)

    def test_el_item_repartido_entre_dos_proveedores_se_sigue_juntando(self, compras_repartida):
        mayor = h.compras_estado(2025)["mayores_items"][0]
        assert (mayor["cantidad"], mayor["importe_pesos"], mayor["proveedores"]) == (1.0, 1400.0, 2)


class TestCopiasEnImposiblesYAvisos:
    """Hallazgos N2 y N4 de la revisión independiente de c9da154."""

    def test_un_registro_imposible_publicado_dos_veces_se_sigue_marcando(self, cache_temporal, monkeypatch):
        """La copia no cuenta en el resto del comprador: si contara, cada mitad valdría una vez el resto
        y el registro imposible se taparía solo."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        dia = "2025-08-13T00:00:00Z"
        adjs = [_adj(n, UTE, [_item("ENERGIA", 1, 1000)], proveedor=(f"R/U{n}", "E")) for n in range(1, 26)]
        alambrado = [_item("ALAMBRADO", 1, 1_000_000)]
        adjs += [_adj(n, UTE, alambrado, proveedor=EMPRESA, fecha_adjudicacion=dia) for n in (100, 101)]
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(25_000 + 2_000_000)
        assert [d["ocid"][-3:] for d in r["posibles_duplicados"]] == ["101"]
        imposibles = [a for a in r["avisos"] if a["codigo"] == "registro_imposible"]
        assert [a["evidencia"]["ocid"][-3:] for a in imposibles] == ["100"]
        assert imposibles[0]["evidencia"]["veces_el_resto"] == 40.0
        assert r["items_depurados"] == 1
        assert r["total_depurado"] == pytest.approx(25_000)

    def test_la_parte_copiada_de_un_item_repartido_no_cuenta_para_el_20(self, cache_temporal, monkeypatch):
        """La fila de la empresa A en el ocid 60 es copia de la del 59. Sin ella la obra pesa 1.260 de 6.540
        (19,3 %) y no avisa; sumada a la copia pasaba al 21,4 %."""
        monkeypatch.setattr(bcu, "descargar", BcuFalso(valor=lambda d: 40.0))
        dia = "2025-08-13T00:00:00Z"
        a = ("R/211111110011", "EMPRESA A")
        adjs = [_adj(n, SALTO, [_item("PAPEL", 1, 200)], proveedor=(f"R/S{n}", "E")) for n in range(1, 26)]
        adjs.append(_adj(59, SALTO, [_item("ACCESO", 0.1, 1400)], proveedor=a, fecha_adjudicacion=dia))
        adjs.append(_adj(60, SALTO, [_item("ACCESO", 0.1, 1400)], proveedor=a, fecha_adjudicacion=dia))
        adjs.append(_adj(60, SALTO, [_item("ACCESO", 0.9, 1400)], proveedor=("R/212222220012", "EMPRESA B")))
        _zip_de(cache_temporal / "compras", adjs)
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(6540)
        assert [d["ocid"][-2:] for d in r["posibles_duplicados"]] == ["60"]
        assert r["total_depurado"] == pytest.approx(6400)
        assert "item_dominante" not in [x["codigo"] for x in r["avisos"]]
        mayor = r["mayores_items"][0]
        assert (mayor["ocid"][-2:], mayor["importe_pesos"], mayor["proveedores"]) == ("60", 1400.0, 2)

    def test_el_item_repartido_sin_copias_sigue_avisando(self, compras_repartida):
        assert "item_dominante" in [x["codigo"] for x in h.compras_estado(2025)["avisos"]]
