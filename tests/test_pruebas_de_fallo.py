"""Los casos del informe «Pruebas de fallo del MCP» (08/12/2026), uno por test, sin red.

Cada caso respondía sin error con un número equivocado, una lista vacía o un error sin motivo. Las
fuentes se reemplazan por falsos que fallan si se las llega a consultar: la validación tiene que
rechazar antes de salir a buscar datos.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from mcp import Client
from test_limites import capas, sin_descargas_censo, sin_ide  # noqa: F401  (fixtures)
from test_ose_ina import CABECERA_INA, InaFalso, _z
from uydatos import bcu, ibge, indec, red, salto_grande

from mcp_uruguay import herramientas as h
from mcp_uruguay.herramientas import estado
from mcp_uruguay.servidor import servidor

HOY = date(2026, 12, 8)


def _no_consultar(*args, **kwargs):
    raise AssertionError("la validación tenía que rechazar antes de consultar la fuente")


# --- Graves: el resultado engañaba ------------------------------------------------------------------


class TestCaudalMensual:
    """En las crecidas el INA carga más lecturas por día (hasta 8 en enero de 2016): promediar las lecturas
    del mes pondera esos días de más. La media del mes es la de las medias diarias."""

    @staticmethod
    def _bajar_con_crecida(url, destino):
        from urllib.parse import parse_qs, urlparse

        q = parse_qs(urlparse(url).query)
        serie = int(q["series_id"][0])
        desde = date.fromisoformat(q["timestart"][0][:10])
        hasta = date.fromisoformat(q["timeend"][0][:10])
        filas, d, n = [CABECERA_INA], desde, 1
        while d <= hasta:
            # El día 1 de cada mes, 8 lecturas de 100; los demás, una de 10.
            horas = range(8) if d.day == 1 else [10]
            valor = 100.0 if d.day == 1 else 10.0
            for hora in horas:
                t = datetime(d.year, d.month, d.day, 10 + hora, tzinfo=timezone.utc)
                carga = _z(t + timedelta(hours=1))
                filas.append(f"{n},puntual,{serie},{_z(t)},{_z(t)},INA,,,{carga},{valor}")
                n += 1
            d += timedelta(days=1)
        Path(destino).write_bytes(("\n".join(filas) + "\n").encode("utf-8"))
        return Path(destino)

    def test_la_media_del_mes_pondera_por_dia_no_por_lectura(self, monkeypatch):
        InaFalso(monkeypatch)
        monkeypatch.setattr(red, "bajar", self._bajar_con_crecida)
        r = h.nivel_rio_ina("Concordia", "Q", "2016-01-01", "2017-03-31", hoy=HOY)
        assert r["agregacion"] == "mensual"
        enero = r["puntos"][0]
        assert enero["periodo"] == "2016-01"
        # Por día: (100 + 30 × 10) / 31 = 12,903. Por lectura habría dado (800 + 300) / 38 = 28,947.
        assert enero["media"] == pytest.approx(12.903, abs=1e-3)
        assert (enero["min"], enero["max"], enero["lecturas"]) == (10.0, 100.0, 38)


class TestAgregacionInumet:
    def test_la_temperatura_no_se_suma(self, cache_temporal):
        from test_inumet import _csv, _horas

        filas = [f"{t:%Y-%m-%d %H:%M};Salto G3;20" for t in _horas(datetime(2026, 1, 1, 3), 24)]
        _csv(cache_temporal / "inumet", "temperatura", "fecha;estacion_id;temp_aire", filas)
        with pytest.raises(ValueError, match="suma"):
            h.observaciones_inumet("temperatura", "Salto", "2026-01-01", "2026-01-01", "suma")

    def test_la_lluvia_si_se_suma(self, cache_temporal):
        from test_inumet import _csv, _horas

        filas = [f"{t:%Y-%m-%d %H:%M};Salto G3;0.5" for t in _horas(datetime(2026, 1, 1, 3), 24)]
        _csv(cache_temporal / "inumet", "precipitacion", "fecha;estacion_id;precip_horario", filas)
        r = h.observaciones_inumet("precipitacion", "Salto", "2026-01-01", "2026-01-01", "suma")
        assert r["series"][0]["dias"][0]["valor"] == pytest.approx(12.0)


class TestEstacionesCercanas:
    @pytest.fixture(autouse=True)
    def sin_fuente(self, monkeypatch):
        monkeypatch.setattr(salto_grande, "descargar_lista", _no_consultar)

    @pytest.mark.parametrize("lat, lon", [(999, 999), (-91, -57), (-31, 181)])
    def test_coordenadas_imposibles(self, lat, lon):
        with pytest.raises(ValueError, match="coordenadas imposibles"):
            h.estaciones_cercanas(lat, lon)

    @pytest.mark.parametrize("cantidad", [-1, 0, 51])
    def test_cantidad_fuera_de_rango(self, cantidad):
        with pytest.raises(ValueError, match="cantidad"):
            h.estaciones_cercanas(-31.39, -57.96, cantidad)


class TestVariacionReal:
    @pytest.fixture(autouse=True)
    def sin_fuente(self, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", _no_consultar)

    def test_monto_inicial_negativo(self):
        with pytest.raises(ValueError, match="monto_inicial"):
            h.variacion_real(-100, "2025-01", 100, "2026-08", hoy=HOY)

    def test_monto_final_negativo(self):
        with pytest.raises(ValueError, match="monto_final"):
            h.variacion_real(100, "2025-01", -100, "2026-08", hoy=HOY)

    def test_meses_invertidos(self):
        with pytest.raises(ValueError, match="posterior"):
            h.variacion_real(100, "2026-08", 100, "2025-01", hoy=HOY)


# --- Medios -----------------------------------------------------------------------------------------


class TestUbicarPuntoLejos:
    def test_un_punto_a_miles_de_km_se_rechaza(self, capas, sin_ide):  # noqa: F811
        with pytest.raises(ValueError, match="fuera de Uruguay"):
            h.ubicar_punto(40.4168, -3.7038)  # Madrid

    def test_lat_y_lon_cruzadas_lo_sugiere(self, capas, sin_ide):  # noqa: F811
        with pytest.raises(ValueError, match="cruzadas"):
            h.ubicar_punto(-58.0, -31.4)  # (-31.4, -58.0) cae en Salto


class TestRangoInvertido:
    def test_cotizacion_mensual(self, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", _no_consultar)
        with pytest.raises(ValueError, match="posterior"):
            h.cotizacion_mensual("USD", "2026-09", "2026-08", hoy=HOY)

    def test_ipc_argentina(self, monkeypatch):
        monkeypatch.setattr(indec, "descargar", _no_consultar)
        with pytest.raises(ValueError, match="posterior"):
            h.ipc_argentina("2026-03", "2026-01")

    def test_ipca_brasil(self, monkeypatch):
        monkeypatch.setattr(ibge, "descargar", _no_consultar)
        with pytest.raises(ValueError, match="posterior"):
            h.ipca_brasil("2026-03", "2026-01")

    def test_clima(self, monkeypatch):
        from uydatos import inia

        monkeypatch.setattr(inia, "descargar", _no_consultar)
        with pytest.raises(ValueError, match="posterior"):
            h.clima("2026-03-10", "2026-03-01")


class TestAtrasoIna:
    def test_un_periodo_viejo_no_avisa_atraso_respecto_de_hoy(self, monkeypatch):
        InaFalso(monkeypatch)
        r = h.nivel_rio_ina("Concordia", "H", "2016-01-01", "2016-02-01", hoy=HOY)
        assert "ATENCIÓN" not in r["nota"]


@pytest.mark.anyio
@pytest.mark.parametrize("numero, tipo", [("abc", "ci"), ("", "rut"), ("12a", "rut")])
async def test_validar_documento_con_letras_o_vacio_responde_con_motivo(numero, tipo):
    """Antes: `normalizado` llegaba en None contra un esquema `str` y el cliente recibía un error sin texto."""
    async with Client(servidor) as c:
        r = await c.call_tool("validar_documento", {"numero": numero, "tipo": tipo})
    assert not r.is_error
    assert r.structured_content["valido"] is False and r.structured_content["normalizado"] is None
    assert "dígitos" in r.structured_content["nota"]


def test_compras_de_un_anio_futuro_no_contradice_la_lista_real(monkeypatch):
    monkeypatch.setattr(estado, "_compras", _no_consultar)
    with pytest.raises(ValueError) as e:
        h.compras_estado(2027, hoy=HOY)
    assert "futuro" in str(e.value) and "a 2026" not in str(e.value)


def test_la_nota_de_compras_dice_con_que_fecha_convierte():
    """Las dos fechas del archivo no son lo mismo: medido, 21/01/2025 adjudicada y 27/02/2025
    publicada, con 3,1 % de diferencia en el importe. La nota tiene que decir cuál se usa."""
    from mcp_uruguay.herramientas.estado import NOTA_COMPRAS

    assert "día de la adjudicación" in NOTA_COMPRAS
    assert "registro publicado" in NOTA_COMPRAS


def test_la_conversion_usa_la_fecha_de_la_adjudicacion_cuando_esta():
    """Con un `uydatos` que todavía no trae `fecha_adjudicacion` (la clave no está), sigue `fecha`."""
    from datetime import date

    from mcp_uruguay.herramientas.estado import _fecha_cotizacion

    assert _fecha_cotizacion({"fecha": date(2025, 2, 27), "fecha_adjudicacion": date(2025, 1, 21)}) == date(2025, 1, 21)
    assert _fecha_cotizacion({"fecha": date(2025, 2, 27), "fecha_adjudicacion": None}) == date(2025, 2, 27)
    assert _fecha_cotizacion({"fecha": date(2025, 2, 27)}) == date(2025, 2, 27)


# --- Menores ----------------------------------------------------------------------------------------


class TestCantidad:
    @pytest.fixture(autouse=True)
    def sin_fuente(self, monkeypatch):
        monkeypatch.setattr(estado, "_archivo_parlamento", _no_consultar)

    @pytest.mark.parametrize("cantidad", [-5, 0, 101])
    def test_leyes(self, cantidad):
        with pytest.raises(ValueError, match="cantidad"):
            h.leyes("riego", cantidad=cantidad)

    @pytest.mark.parametrize("cantidad", [-5, 0, 101])
    def test_proyectos(self, cantidad):
        with pytest.raises(ValueError, match="cantidad"):
            h.proyectos_parlamento("agua", cantidad=cantidad)

    @pytest.mark.parametrize("cantidad", [-5, 0, 51])
    def test_asistencia(self, cantidad):
        with pytest.raises(ValueError, match="cantidad"):
            h.asistencia_parlamentaria("senado", cantidad=cantidad)

    def test_asistencia_con_minimo_negativo(self):
        with pytest.raises(ValueError, match="minimo_citaciones"):
            h.asistencia_parlamentaria("senado", minimo_citaciones=-10)

    @pytest.mark.parametrize("cantidad", [-1, 101])
    def test_pedidos(self, cantidad):
        with pytest.raises(ValueError, match="cantidad"):
            h.pedidos_de_informes(cantidad=cantidad)

    @pytest.mark.parametrize("cantidad", [-5, 0, 101])
    def test_buscar_indicador_social(self, cantidad, monkeypatch):
        from mcp_uruguay.herramientas import sinred

        monkeypatch.setattr(sinred, "_indice_observatorio", _no_consultar)
        with pytest.raises(ValueError, match="cantidad"):
            h.buscar_indicador_social("pobreza", cantidad=cantidad)

    @pytest.mark.parametrize("cantidad", [-5, 0, 101])
    def test_localidad(self, cantidad, capas):  # noqa: F811
        with pytest.raises(ValueError, match="cantidad"):
            h.localidad("Salto", cantidad=cantidad)


class TestCombustibleSinDato:
    @pytest.fixture(autouse=True)
    def csv_en_cache(self, cache_temporal):
        cache_temporal.mkdir(parents=True, exist_ok=True)
        (cache_temporal / "ancap.csv").write_text(
            "\ufeffAño;Mes;Producto;Unidad;Valor\n2026;6;SUPER 95 *;74,00;$/lt\n2026;7;SUPER 95 *;75,10;$/lt\n",
            encoding="utf-8-sig",
        )

    def test_un_mes_sin_publicar_lo_dice_y_da_el_ultimo(self):
        with pytest.raises(ValueError, match="2026-07"):
            h.combustible_ancap("SUPER 95 *", 2026, 11)

    def test_mes_sin_anio(self):
        with pytest.raises(ValueError, match="anio"):
            h.combustible_ancap("SUPER 95 *", mes=7)


class TestFechaFuturaCitaLaPedida:
    def test_cotizacion_hacia_atras(self, monkeypatch):
        monkeypatch.setattr(bcu, "descargar", _no_consultar)
        with pytest.raises(ValueError, match="2030-01-01"):
            h.cotizacion("USD", "2030-01-01", hacia_atras=True, hoy=HOY)

    def test_nivel_rio_comparado(self, monkeypatch):
        monkeypatch.setattr(salto_grande, "descargar_datos", _no_consultar)
        monkeypatch.setattr(salto_grande, "descargar_lista", _no_consultar)
        with pytest.raises(ValueError, match="2030-01-01"):
            h.nivel_rio_comparado(hasta="2030-01-01", hoy=HOY)
