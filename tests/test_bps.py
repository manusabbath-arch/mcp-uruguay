"""Las herramientas del Observatorio del BPS, sin red: menú, panel y bloque reales en la caché."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from uydatos import bps_observatorio

from mcp_uruguay import herramientas as h

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def observatorio(monkeypatch):
    bajadas: list[tuple[str, dict]] = []

    def bajar(destino: Path, endpoint: str = "menu", *, bloque=None, pagina: int = 1) -> Path:
        bajadas.append((endpoint, {"bloque": bloque, "pagina": pagina}))
        if endpoint == "menu":
            shutil.copy(FIXTURES / "bps_observatorio_menu.json", destino)
        elif endpoint == "panel":
            shutil.copy(FIXTURES / "bps_observatorio_panel.json", destino)
        elif bloque == 2:
            shutil.copy(FIXTURES / "bps_observatorio_jubilaciones.json", destino)
        else:
            destino.write_bytes(b"[]")
        return destino

    monkeypatch.setattr(bps_observatorio, "descargar", bajar)
    return bajadas


class TestMenu:
    def test_el_menu_trae_sus_nodos(self, observatorio):
        r = h.bps_menu()
        assert len(r["nodos"]) == 91
        assert r["nodos"][0] == {"id": 3, "padre": 0, "orden": 3, "nombre": "Recaudación"}
        assert "días conmemorativos" in r["nota"]
        assert r["fuente"].startswith("BPS, Observatorio") and r["bajado"]

    def test_un_dia_conmemorativo_viene_con_su_path(self, observatorio):
        dia = next(n for n in h.bps_menu()["nodos"] if n["nombre"] == "Día del trabajador rural")
        assert dia["id"] == 21 and dia["path"] == "/dia-del-trabajador-rural"


class TestPaneles:
    def test_los_paneles_traen_sus_bloques(self, observatorio):
        r = h.bps_paneles()
        assert len(r["paneles"]) == 12
        panel = next(p for p in r["paneles"] if p["id"] == 2)
        assert panel["bloques"] == [19, 20, 21, 22, 23, 24, 25, 26]
        assert "encontrado=false" in r["nota"]


class TestIndicador:
    def test_el_bloque_2_trae_sus_filas_sin_convertir(self, observatorio):
        r = h.bps_indicador(2)
        assert r["bloque"] == 2 and r["encontrado"] is True
        assert r["nombre"] == "Jubilciones"  # con la errata de la fuente
        assert r["columnas"] == ["Importe $", "Dólar", "Departamento", "Valor", "IPC", "IMS"]
        assert len(r["filas"]) == 18  # recorte del fixture (privacidad)
        assert r["filas"][0]["Departamento"] == "Total" and r["filas"][0]["Valor"] == 526587
        assert r["fecha_upload"] == "06/03/2024"
        assert r["archivos"] == [
            {
                "nombre": "3-serie-Jubilaciones e importe por departamento.csv",
                "fecha": "06/03/2024",
                "tamanio": 56,
            }
        ]
        assert r["filtro_sexo"] is False and r["filtro_departamento"] is True
        assert "16 de los 118 bloques" in r["nota"]

    def test_un_bloque_sin_datos_lo_dice_sin_inventar(self, observatorio):
        r = h.bps_indicador(19)
        assert r["encontrado"] is False
        assert r["nombre"] is None and r["filas"] == [] and r["columnas"] == []

    @pytest.mark.parametrize("argumentos, motivo", [({"bloque": -1}, "bloque"), ({"bloque": 2, "pagina": 0}, "pagina")])
    def test_los_pedidos_incoherentes_se_rechazan(self, observatorio, argumentos, motivo):
        with pytest.raises(ValueError, match=motivo):
            h.bps_indicador(**argumentos)

    def test_el_bloque_se_sirve_de_la_copia_dentro_del_ttl(self, observatorio):
        h.bps_indicador(2)
        h.bps_indicador(2)
        assert observatorio == [("instancia_de_indicador", {"bloque": 2, "pagina": 1})]
