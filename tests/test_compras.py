"""`compras_estado`, sin red: un ZIP sintético con la forma de los de la ARCE en la caché y el BCU falso."""

from __future__ import annotations

import json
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


def _adj(ocid, comprador, items, estado="active", fecha="2025-03-05T10:00:00Z"):
    return {
        "tag": ["award"],
        "ocid": f"ocds-yfs5dr-{ocid}",
        "date": fecha,
        "buyer": {"id": comprador[0], "name": comprador[1]},
        "parties": [],
        "awards": [
            {
                "id": "R/210000000019",
                "status": estado,
                "items": items,
                "suppliers": [{"id": "R/210000000019", "name": "PERSONA FISICA DE PRUEBA"}],
            }
        ],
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

    def test_el_total_depurado_saca_el_item_que_domina(self, compras_2025, monkeypatch):
        """`total_pesos` no se toca: se agrega un total sin los ítems que solos pasan el 20 %."""
        monkeypatch.setattr(estado, "MINIMO_ITEMS_AVISO", 3)
        r = h.compras_estado(2025)
        assert r["total_pesos"] == pytest.approx(850000 * 461611 + 300 + 10000 + 40000)
        assert r["total_depurado"] == pytest.approx(300 + 10000 + 40000)
        assert r["items_depurados"] == 1
        assert "depurado" in r["aviso"]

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
