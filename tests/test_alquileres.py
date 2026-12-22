"""`ajuste_alquiler`, sin red: IMPO y el INE son las respuestas reales del 09/12/2026 (ver `tests/fixtures`)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import impo_valores, ine_ipc

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fuentes(monkeypatch):
    """Reemplaza las dos descargas por las copias reales y cuenta cuántas se pidieron."""
    bajadas: list[str] = []

    def falso(nombre: str, fixture: str):
        def bajar(destino: Path) -> Path:
            bajadas.append(nombre)
            shutil.copy(FIXTURES / fixture, destino)
            return destino

        return bajar

    monkeypatch.setattr(impo_valores, "descargar", falso("impo", "impo_valores.html"))
    monkeypatch.setattr(ine_ipc, "descargar", falso("ine", "ine_ipc_2022-2026.xlsx"))
    return bajadas


def test_el_cra_de_noviembre_de_2026_ajusta_un_alquiler(fuentes):
    r = h.ajuste_alquiler(30000, "2025-11", "2026-11", "cra")
    assert (r["factor"], r["monto_ajustado"], r["variacion_pct"]) == (1.0487, 31461.0, 4.87)
    assert r["valor_final"] == {"mes": "2026-11", "valor": 1.0487, "decretos": ["299/026"]}
    assert r["valor_inicial"] is None and r["formula"] == "CRA publicado para 2026-11"
    assert r["fuente"] == h.FUENTE_IMPO and "no se recalcula" in r["nota"]


def test_el_cra_es_anual_y_rechaza_otro_periodo(fuentes):
    with pytest.raises(ValueError, match="coeficiente anual.*son 6"):
        h.ajuste_alquiler(30000, "2026-05", "2026-11", "cra")
    assert fuentes == []  # rechaza antes de bajar nada


def test_la_ur_ajusta_con_el_cociente_de_los_valores_de_los_dos_meses(fuentes):
    r = h.ajuste_alquiler(10000, "2026-01", "2026-11", "ur")
    assert r["factor"] == round(1948.97 / 1847.96, 6)
    assert r["monto_ajustado"] == round(10000 * 1948.97 / 1847.96, 2)
    assert r["valor_inicial"] == {"mes": "2026-01", "valor": 1847.96, "moneda": "$", "decretos": ["23/026"]}
    assert r["valor_final"]["valor"] == 1948.97


def test_la_ura_trae_el_decreto_de_la_ura_y_no_el_de_la_ur(fuentes):
    r = h.ajuste_alquiler(10000, "2026-01", "2026-03", "ura")
    assert (r["valor_inicial"]["valor"], r["valor_final"]["valor"]) == (1847.12, 1892.59)
    assert r["valor_inicial"]["decretos"] == ["52/026"] and r["valor_final"]["decretos"] == ["91/026"]


def test_el_ipc_es_el_cociente_de_los_dos_meses_que_se_piden(fuentes):
    r = h.ajuste_alquiler(10000, "2025-10", "2026-10", "ipc")
    assert r["factor"] == 1.048735 and r["monto_ajustado"] == 10487.35
    assert r["fuente"] == h.FUENTE_IPC and "no lo decide" in r["nota"]
    assert fuentes == ["ine"]


def test_una_ura_sin_publicar_se_rechaza_diciendo_hasta_cuando_hay(fuentes):
    with pytest.raises(ValueError, match="2026-11: IMPO no publicó URA.*último que publicó es 2026-10"):
        h.ajuste_alquiler(10000, "2026-01", "2026-11", "ura")


def test_un_mes_vacio_de_la_fuente_se_rechaza(fuentes):
    with pytest.raises(ValueError, match="2026-12: IMPO no publicó UR"):
        h.ajuste_alquiler(10000, "2026-01", "2026-12", "ur")


def test_un_typo_de_la_fuente_se_rechaza_con_su_texto_y_no_se_adivina(fuentes):
    with pytest.raises(ValueError, match=r"2020-01.*error de tipeo en URA \('\$ 1,198,81'\)"):
        h.ajuste_alquiler(10000, "2020-01", "2026-01", "ura")


def test_cruzar_los_nuevos_pesos_se_rechaza(fuentes):
    with pytest.raises(ValueError, match="N\\$.*no declara la equivalencia"):
        h.ajuste_alquiler(10000, "1993-01", "1993-03", "ur")


def test_un_mes_de_ipc_que_no_existe_se_rechaza(fuentes):
    with pytest.raises(ValueError, match="2030-01: el INE no publicó"):
        h.ajuste_alquiler(10000, "2025-10", "2030-01", "ipc")


@pytest.mark.parametrize(
    "argumentos, motivo",
    [
        ({"monto": 0}, "monto positivo"),
        ({"monto": -5}, "monto positivo"),
        ({"monto": float("nan")}, "monto positivo"),
        ({"monto": 100, "desde": "2026-11", "hasta": "2026-01"}, "anterior a hasta"),
        ({"monto": 100, "desde": "2026-11", "hasta": "2026-11"}, "anterior a hasta"),
        ({"monto": 100, "indice": "ui"}, "cra, ipc, ur o ura"),
        ({"monto": 100, "desde": "enero"}, "desde"),
    ],
)
def test_los_pedidos_incoherentes_se_rechazan(fuentes, argumentos, motivo):
    pedido = {"desde": "2025-11", "hasta": "2026-11", "indice": "cra", **argumentos}
    with pytest.raises(ValueError, match=motivo):
        h.ajuste_alquiler(**pedido)


def test_las_dos_fuentes_se_sirven_de_la_copia_dentro_del_ttl(fuentes):
    h.ajuste_alquiler(10000, "2026-01", "2026-03", "ur")
    h.ajuste_alquiler(10000, "2026-01", "2026-03", "ur")
    assert fuentes == ["impo"]


class TestElUltimoMesPublicado:
    """Informe de uso 0.24: pedir el alquiler «a diciembre» o «a hoy» rechazaba cuatro veces seguidas
    porque ningún índice tenía publicado el mes en curso. `hasta="ultimo"` no estima: usa el último
    mes que la fuente publicó y lo devuelve en `hasta`."""

    def test_el_cra_resuelve_el_ultimo_publicado(self, fuentes):
        r = h.ajuste_alquiler(25000, "2025-11", "ultimo", "cra")
        assert r["hasta"] == "2026-11"
        assert (r["factor"], r["monto_ajustado"]) == (1.0487, 26217.5)
        assert "Se pidió el último mes publicado y se usó 2026-11" in r["nota"]

    def test_la_grafia_con_tilde_tambien(self, fuentes):
        assert h.ajuste_alquiler(25000, "2025-11", "último", "cra")["hasta"] == "2026-11"

    def test_cada_indice_tiene_su_ultimo(self, fuentes):
        """La UR llega a noviembre y la URA a octubre: «el último» no es uno solo para los cuatro."""
        assert h.ajuste_alquiler(10000, "2026-01", "ultimo", "ur")["hasta"] == "2026-11"
        assert h.ajuste_alquiler(10000, "2026-01", "ultimo", "ura")["hasta"] == "2026-10"

    def test_el_ipc_resuelve_el_ultimo_del_indice(self, fuentes):
        r = h.ajuste_alquiler(10000, "2025-10", "ultimo", "ipc")
        assert (r["hasta"], r["factor"]) == ("2026-11", 1.051883)

    def test_el_ultimo_sigue_exigiendo_los_doce_meses_del_cra(self, fuentes):
        with pytest.raises(ValueError, match=r"coeficiente anual.*son 6"):
            h.ajuste_alquiler(25000, "2026-05", "ultimo", "cra")
