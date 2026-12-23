"""Sprint 4: snapshot precomputado, schema_version y banco de preguntas de evaluación."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp import Client

from mcp_uruguay import SCHEMA_VERSION, __version__, snapshot
from mcp_uruguay.servidor import servidor

RAIZ = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.anyio


# --- 7.1 snapshot --------------------------------------------------------------------------------------


def _cache_de_prueba(tmp_path: Path) -> Path:
    origen = tmp_path / "origen"
    (origen / "ose").mkdir(parents=True)
    (origen / "inia").mkdir(parents=True)
    (origen / "bcu").mkdir(parents=True)
    (origen / "ose" / "bacteriologia.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (origen / "inia" / "ppt_tmax_tmin_sg_2025.csv").write_text("x\n1\n", encoding="utf-8")
    (origen / "bcu" / "2225_2026-12.xml").write_text("<x/>", encoding="utf-8")  # fuera de `pesados`
    (origen / "ose" / ".bacteriologia.csv.abc.nuevo").write_text("temporal", encoding="utf-8")
    return origen


def test_snapshot_es_determinista_y_solo_toma_el_conjunto(tmp_path):
    origen = _cache_de_prueba(tmp_path)
    uno = snapshot.construir(tmp_path / "uno.tar.gz", origen=origen, fecha="2026-12-18T10:00-03:00")
    dos = snapshot.construir(tmp_path / "dos.tar.gz", origen=origen, fecha="2026-12-18T10:00-03:00")
    assert uno["sha256"] == dos["sha256"] and uno["archivos"] == 2
    assert not (tmp_path / "dos.tar.gz").with_name("dos.tar.gz.sha256").read_text().startswith("x")
    info = snapshot.verificar(tmp_path / "uno.tar.gz")
    assert info["verificado"] is True and info["snapshot_version"] == snapshot.SNAPSHOT_VERSION
    assert info["schema_version"] == SCHEMA_VERSION


def test_snapshot_verifica_sha_por_archivo_y_rechaza_alterado(tmp_path):
    origen = _cache_de_prueba(tmp_path)
    archivo = tmp_path / "s.tar.gz"
    snapshot.construir(archivo, origen=origen, fecha="2026-12-18T10:00-03:00")
    # Un tar.gz alterado (un byte del miembro cambia) no coincide con el .sha256.
    datos = bytearray(archivo.read_bytes())
    datos[-10] ^= 0xFF
    archivo.write_bytes(bytes(datos))
    with pytest.raises(ValueError, match="sha256"):
        snapshot.verificar(archivo)


def test_snapshot_instala_sin_pisar_copias_existentes(tmp_path):
    origen = _cache_de_prueba(tmp_path)
    archivo = tmp_path / "s.tar.gz"
    snapshot.construir(archivo, origen=origen, fecha="2026-12-18T10:00-03:00")
    destino = tmp_path / "cache_destino"
    (destino / "ose").mkdir(parents=True)
    (destino / "ose" / "bacteriologia.csv").write_text("copia mas nueva", encoding="utf-8")
    r = snapshot.instalar(archivo, destino=destino)
    assert r["verificado"] is True and r["instalados"] == 1 and r["saltados"] == 1
    assert (destino / "inia" / "ppt_tmax_tmin_sg_2025.csv").read_text(encoding="utf-8") == "x\n1\n"
    assert (destino / "ose" / "bacteriologia.csv").read_text(encoding="utf-8") == "copia mas nueva"
    otra = snapshot.instalar(archivo, destino=destino, forzar=True)
    assert otra["instalados"] == 2
    assert not list(destino.rglob("*.nuevo"))


def test_snapshot_rechaza_nombres_inseguros():
    with pytest.raises(ValueError, match="inseguro"):
        snapshot._nombre_seguro("../afuera.txt")
    with pytest.raises(ValueError, match="inseguro"):
        snapshot._nombre_seguro("/etc/passwd")


def test_snapshot_cli_construir_y_verificar(tmp_path, capsys):
    origen = _cache_de_prueba(tmp_path)
    archivo = tmp_path / "cli.tar.gz"
    assert snapshot.main(["construir", str(archivo), "--origen", str(origen), "--fecha", "2026-12-18"]) == 0
    construido = json.loads(capsys.readouterr().out)
    assert construido["archivos"] == 2
    assert snapshot.main(["verificar", str(archivo)]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["verificado"] is True


def test_snapshot_descarga_verifica_e_instala_desde_url(tmp_path, monkeypatch):
    origen = _cache_de_prueba(tmp_path)
    archivo = tmp_path / "remoto.tar.gz"
    snapshot.construir(archivo, origen=origen, fecha="2026-12-18T10:00-03:00")
    bytes_zip = archivo.read_bytes()
    sha = snapshot.verificar(archivo)["sha256"]

    from uydatos import red

    monkeypatch.setattr(red, "pedir", lambda url, timeout=30: bytes_zip)
    destino = tmp_path / "cache_nueva"
    r = snapshot.instalar_desde_url("https://example.invalid/s.tar.gz", cache_destino=destino, sha_esperado=sha)
    assert r["instalados"] == 2 and r["verificado"] is True
    assert (destino / "inia" / "ppt_tmax_tmin_sg_2025.csv").exists()


# --- 7.2 versión del esquema ---------------------------------------------------------------------------


async def test_schema_version_esta_en_el_manifiesto_y_en_diagnostico():
    """En el manifiesto va dentro de `_meta`: el esquema 0.4 de MCPB rechaza cualquier clave propia en la
    raíz, y con `schema_version` ahí `mcpb pack` fallaba y la Release salía sin la extensión (0.32.0 y
    0.33.0, medido el 2026-12-23)."""
    manifiesto = json.loads((RAIZ / "manifest.json").read_text(encoding="utf-8"))
    assert "schema_version" not in manifiesto
    assert manifiesto["_meta"]["io.github.manusabbath-arch/mcp-uruguay"]["schema_version"] == SCHEMA_VERSION
    async with Client(servidor) as c:
        r = await c.call_tool("diagnostico", {})
    assert r.structured_content["schema_version"] == SCHEMA_VERSION
    assert r.structured_content["version"] == __version__


# --- 7.4 banco de preguntas ----------------------------------------------------------------------------


def _banco() -> list[dict]:
    return json.loads((RAIZ / "evals" / "banco_plan.json").read_text(encoding="utf-8"))["preguntas"]


def test_el_banco_tiene_al_menos_30_preguntas_y_herramientas_reales():
    banco = _banco()
    assert len(banco) >= 30
    assert len({p["id"] for p in banco}) == len(banco)
    from mcp_uruguay.servidor import _ENTRADAS

    faltan = sorted({p["herramienta"] for p in banco} - set(_ENTRADAS))
    assert not faltan, faltan


def test_cero_rechazos_de_validacion_en_el_banco():
    """Cada argumento del banco valida contra el esquema publicado, como en el cliente MCP."""
    from mcp_uruguay.servidor import servidor as srv

    rechazos = []
    for p in _banco():
        registro = srv._tool_manager.get_tool(p["herramienta"])  # noqa: SLF001
        if registro is None:
            rechazos.append((p["id"], "herramienta no registrada"))
            continue
        modelo = registro.fn_metadata.arg_model
        try:
            modelo.model_validate(p["argumentos"])
        except Exception as e:  # noqa: BLE001
            rechazos.append((p["id"], str(e)))
    assert not rechazos, rechazos


async def test_las_preguntas_offline_corren_y_respetan_el_techo(cache_temporal):
    banco = [p for p in _banco() if p.get("offline")]
    assert len(banco) >= 5
    async with Client(servidor) as c:
        for p in banco:
            r = await c.call_tool(p["herramienta"], p["argumentos"])
            assert not r.is_error, (p["id"], r.content)
            texto = r.content[0].text
            assert len(texto) <= p["techo_bytes"], (p["id"], len(texto), p["techo_bytes"])
