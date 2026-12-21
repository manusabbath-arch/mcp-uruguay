"""S1 / T1: el mes en curso de la serie del BCU corta en «hoy», también cuando la copia ya trae días de más.

El mes en curso se refresca cada tres horas, así que la copia en disco puede traer fechas posteriores a
«hoy» (el BCU las publica con anticipación). `bcu_serie` recortaba *la descarga* en «hoy» pero devolvía
todas las filas parseadas del mes: con eso `cotizacion_mensual` de octubre del 9 promediaba 31 fechas en
vez de las 9 que van hasta ese día. Ahora la serie devuelve el rango pedido, inclusive y recortado en
«hoy»; la copia se respeta tal cual (ni se trunca ni se vuelve a bajar) y la procedencia conserva sus
campos de siempre.

Todo corre a reloj fijo, contra una caché temporal y con XML publicados en disco antes de pedir la
serie: sin red y sin la caché del usuario.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import anyio
import pytest
from conftest import BcuFalso, xml_bcu
from mcp import Client
from uydatos import bcu

from mcp_uruguay import cache
from mcp_uruguay import herramientas as h
from mcp_uruguay.servidor import servidor

USD, UI = 2225, 9800
HOY = date(2026, 10, 9)  # viernes: el último día hábil de la ventana de octubre
MES = date(2026, 10, 1)
FIN_OCT = date(2026, 10, 31)


def _dias_habiles(desde: date, hasta: date) -> list[date]:
    out, d = [], desde
    while d <= hasta:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _valor_usd(dia: date) -> float:
    """Cada día un valor distinto por mes y por día: un promedio con días de más no puede dar lo mismo."""
    return round(40.0 + (dia.month - 1) * 0.5 + dia.day / 100, 6)


def _valor_ui(dia: date) -> float:
    return round(6.0 + (dia.month - 1) * 0.002 + dia.day / 10000, 6)


def _periodo(dias: list[date], valor) -> dict[date, float]:
    return {d: valor(d) for d in dias}


#: Septiembre cerrado: el mes completo. Octubre (en curso) con publicaciones hasta fin de mes, así
#: la copia trae fechas posteriores a hoy; esas fechas valen bastante más que las de antes.
USD_SEP = _periodo(_dias_habiles(date(2026, 9, 1), date(2026, 9, 30)), _valor_usd)
USD_OCT_PASADO = _periodo(_dias_habiles(MES, HOY), _valor_usd)
USD_OCT_FUTURO = _periodo(_dias_habiles(HOY + timedelta(days=1), FIN_OCT), _valor_usd)
USD_OCT = {**USD_OCT_PASADO, **USD_OCT_FUTURO}
#: Lo que octubre promedia hasta hoy; si entrara una sola fecha posterior, el promedio lo delataría.
USD_OCT_HASTA_HOY = round(sum(USD_OCT_PASADO.values()) / len(USD_OCT_PASADO), 6)
USD_SEP_PROMEDIO = round(sum(USD_SEP.values()) / len(USD_SEP), 6)

UI_SEP = _periodo(_dias_habiles(date(2026, 9, 1), date(2026, 9, 30)), _valor_ui)
UI_OCT_PASADO = _periodo(_dias_habiles(MES, HOY), _valor_ui)
UI_OCT_FUTURO = _periodo(_dias_habiles(HOY + timedelta(days=1), FIN_OCT), _valor_ui)
UI_OCT = {**UI_OCT_PASADO, **UI_OCT_FUTURO}
UI_OCT_HASTA_HOY = round(sum(UI_OCT_PASADO.values()) / len(UI_OCT_PASADO), 6)
UI_SEP_PROMEDIO = round(sum(UI_SEP.values()) / len(UI_SEP), 6)


def _reloj(monkeypatch, dia: date = HOY) -> float:
    """Fija «ahora» y el reloj de la caché.

    Devuelve el instante para sellar los archivos: `sello` lee el mtime del archivo, así que un
    archivo publicado a las 12:00 de hoy es el que la respuesta debe citar. No toca la zona de la
    máquina (`TZ`/`tzset`): el código ya usa `cache.ahora()`, la hora de Uruguay, y mutar el entorno
    del proceso es global y no se restaura solo.
    """
    instante = datetime(dia.year, dia.month, dia.day, 12, tzinfo=cache._zona()).timestamp()
    monkeypatch.setattr(cache, "ahora", lambda: datetime.fromtimestamp(instante, tz=cache._zona()))
    monkeypatch.setattr(cache.time, "time", lambda: instante)
    return instante


def _publicar(ruta: Path, moneda: int, filas: dict[date, float], cuando: float) -> None:
    """Escribe un XML del BCU en la caché, con el mtime de la bajada fijado. Sin red."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(xml_bcu([(d.isoformat(), moneda, v) for d, v in filas.items()]), encoding="utf-8")
    os.utime(ruta, (cuando, cuando))


@pytest.fixture
def serie_publicada(cache_temporal, monkeypatch):
    """Septiembre cerrado y octubre con publicaciones hasta fin de mes, incluidas fechas posteriores a hoy."""
    instante = _reloj(monkeypatch)
    _publicar(cache_temporal / "bcu" / "2225_2026-09.xml", USD, USD_SEP, instante)
    _publicar(cache_temporal / "bcu" / "2225_2026-10.xml", USD, USD_OCT, instante)
    _publicar(cache_temporal / "bcu" / "9800_2026-09.xml", UI, UI_SEP, instante)
    _publicar(cache_temporal / "bcu" / "9800_2026-10.xml", UI, UI_OCT, instante)
    monkeypatch.setattr(bcu, "descargar", lambda *a, **k: pytest.fail("no debe bajarse: la copia ya existe"))


class TestCorteEnHoy:
    """La serie respeta [desde, hoy] aunque la copia del mes en curso traiga fechas de más."""

    def test_la_serie_no_devuelve_fechas_posteriores_a_hoy(self, serie_publicada):
        serie, _ = cache.bcu_serie(USD, MES, FIN_OCT, hoy=HOY)
        assert serie, "sin datos, el corte pasaría en vano"
        assert max(serie) == HOY
        assert set(serie) == set(USD_OCT_PASADO)

    def test_honra_el_desde_y_el_hasta_del_pedido_dentro_del_mes(self, serie_publicada):
        serie, _ = cache.bcu_serie(USD, date(2026, 10, 5), HOY, hoy=HOY)
        assert set(serie) == {date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 7), date(2026, 10, 8), HOY}

    def test_la_copia_conserva_sus_bytes_y_no_se_rebaja(self, serie_publicada, cache_temporal):
        """El corte es al devolver, no al guardar: la copia no se trunca ni se vuelve a pedir."""
        ruta = cache_temporal / "bcu" / "2225_2026-10.xml"
        antes = (ruta.read_bytes(), ruta.stat().st_mtime_ns)
        cache.bcu_serie(USD, MES, HOY, hoy=HOY)
        cache.bcu_serie(USD, MES, HOY, hoy=HOY)
        assert (ruta.read_bytes(), ruta.stat().st_mtime_ns) == antes
        ultimo = max(USD_OCT)  # la última fecha de la copia; sigue en el archivo aunque sea posterior a hoy
        assert ultimo > HOY and bcu.leer_crudo(ruta, USD)[ultimo] == USD_OCT[ultimo]

    def test_la_procedencia_conserva_sus_campos_de_siempre(self, serie_publicada, cache_temporal):
        """El corte no agrega campos a la procedencia: cada copia sigue con su sha256 y su bajado."""
        ruta = cache_temporal / "bcu" / "2225_2026-10.xml"
        antes = (ruta.read_bytes(), ruta.stat().st_mtime_ns)
        with cache.vigilar_procedencia() as leidas:
            cache.bcu_serie(USD, date(2026, 9, 1), HOY, hoy=HOY)
        oct_ = next(c for c in leidas if c["archivo"] == "bcu/2225_2026-10.xml")
        assert oct_["bajado"].startswith("2026-10-09T12:00")
        assert oct_["sha256"] and oct_["bytes"] > 0
        assert set(oct_) == {"archivo", "url", "sha256", "bajado", "bytes"}
        assert (ruta.read_bytes(), ruta.stat().st_mtime_ns) == antes

    def test_un_mes_cerrado_sigue_completo(self, serie_publicada):
        serie, _ = cache.bcu_serie(USD, date(2026, 9, 1), date(2026, 9, 30), hoy=HOY)
        assert set(serie) == set(USD_SEP)

    def test_si_hoy_cae_en_fin_de_semana_la_serie_termina_en_el_habil_previo(self, serie_publicada):
        """3 de octubre es sábado: no hay publicación los fines de semana, no un recorte especial."""
        sabado = date(2026, 10, 3)
        serie, _ = cache.bcu_serie(USD, MES, HOY, hoy=sabado)
        assert max(serie) == date(2026, 10, 2)

    def test_el_mes_en_curso_sin_publicaciones_sigue_vacio(self, monkeypatch, cache_temporal):
        """Un mes en curso que todavía no publicó no gana filas por el corte."""
        _reloj(monkeypatch, date(2027, 1, 1))
        monkeypatch.setattr(bcu, "descargar", BcuFalso(hasta=date(2026, 12, 31)))
        assert cache.bcu_serie(USD, date(2027, 1, 1), date(2027, 1, 31), hoy=date(2027, 1, 1))[0] == {}


class TestHerramientasSobreElCorte:
    """Las tres herramientas que leen la serie: el mes en curso no suma fechas posteriores a hoy."""

    def test_cotizacion_mensual(self, serie_publicada):
        r = h.cotizacion_mensual("USD", "2026-09", "2026-10", hoy=HOY)
        por_mes = {m["mes"]: m for m in r["meses"]}
        assert por_mes["2026-10"]["dias"] == len(USD_OCT_PASADO)
        assert por_mes["2026-10"]["promedio"] == pytest.approx(USD_OCT_HASTA_HOY)
        assert por_mes["2026-10"]["completo"] is False

    def test_cotizacion_mensual_historico_no_cambia(self, serie_publicada):
        r = h.cotizacion_mensual("USD", "2026-09", "2026-09", hoy=HOY)
        (sep,) = r["meses"]
        assert (sep["dias"], sep["completo"]) == (len(USD_SEP), True)
        assert sep["promedio"] == pytest.approx(USD_SEP_PROMEDIO)

    def test_pesos_constantes_usa_la_ui_hasta_hoy(self, serie_publicada):
        r = h.pesos_constantes({"2026-09": 1000.0}, "2026-10", hoy=HOY)
        assert r["indice_usado"]["2026-10"] == pytest.approx(UI_OCT_HASTA_HOY)
        assert r["indice_usado"]["2026-09"] == pytest.approx(UI_SEP_PROMEDIO)
        convertido = round(1000.0 * UI_OCT_HASTA_HOY / UI_SEP_PROMEDIO, 2)
        assert r["montos_en_pesos_de_la_base"]["2026-09"] == pytest.approx(convertido)

    def test_variacion_real_usa_la_ui_hasta_hoy(self, serie_publicada):
        r = h.variacion_real(100.0, "2026-09", 100.0, "2026-10", indice="UI", hoy=HOY)
        assert r["indice"]["2026-10"] == pytest.approx(UI_OCT_HASTA_HOY)


class TestClienteMCP:
    """Lo mismo por el cliente de verdad: el corte sobrevive al transporte y al esquema de salida."""

    @pytest.fixture
    def llamar(self, serie_publicada):
        async def _llamar(nombre: str, argumentos: dict) -> dict:
            async with Client(servidor) as cliente:
                resultado = await cliente.call_tool(nombre, argumentos)
            assert not resultado.is_error, resultado
            return resultado.structured_content

        return _llamar

    def test_cotizacion_mensual_corta_en_hoy(self, llamar):
        r = anyio.run(llamar, "cotizacion_mensual", {"moneda": "USD", "desde": "2026-09", "hasta": "2026-10"})
        por_mes = {m["mes"]: m for m in r["meses"]}
        assert por_mes["2026-10"]["dias"] == len(USD_OCT_PASADO)
        assert por_mes["2026-10"]["promedio"] == pytest.approx(USD_OCT_HASTA_HOY)
        assert por_mes["2026-10"]["completo"] is False
        origenes = {
            a["archivo"]: {**a, "descargado": a.get("bajado")}
            for p in r["procedencia"]
            for a in p.get("archivos") or ([p] if p.get("archivo") else [])
        }
        assert set(origenes) == {"bcu/2225_2026-09.xml", "bcu/2225_2026-10.xml"}
        assert origenes["bcu/2225_2026-10.xml"]["descargado"] is not None

    def test_cotizacion_mensual_historico_por_el_cliente(self, llamar):
        r = anyio.run(llamar, "cotizacion_mensual", {"moneda": "USD", "desde": "2026-09", "hasta": "2026-09"})
        (sep,) = r["meses"]
        assert (sep["dias"], sep["completo"]) == (len(USD_SEP), True)

    def test_pesos_constantes_por_el_cliente(self, llamar):
        r = anyio.run(llamar, "pesos_constantes", {"montos": {"2026-09": 1000.0}, "base": "2026-10"})
        assert r["indice_usado"]["2026-10"] == pytest.approx(UI_OCT_HASTA_HOY)

    def test_variacion_real_por_el_cliente(self, llamar):
        argumentos = {
            "monto_inicial": 100.0,
            "mes_inicial": "2026-09",
            "monto_final": 100.0,
            "mes_final": "2026-10",
        }
        r = anyio.run(llamar, "variacion_real", argumentos)
        assert r["indice"]["2026-10"] == pytest.approx(UI_OCT_HASTA_HOY)

    def test_cotizacion_diaria_no_cambia(self, llamar):
        """La consulta diaria de un día ya publicado ni ve el corte: mismo número que antes."""
        r = anyio.run(llamar, "cotizacion", {"moneda": "USD", "fecha": "2026-10-08"})
        assert r["fecha_cotizacion"] == "2026-10-08"
        assert r["valor_en_pesos"] == pytest.approx(USD_OCT[date(2026, 10, 8)])
