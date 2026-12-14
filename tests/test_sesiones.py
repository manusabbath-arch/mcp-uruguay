"""Sesiones aisladas: pruebas sobre repos Git temporales, nunca sobre el índice del usuario."""

from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sesiones.py"


def cargar():
    spec = importlib.util.spec_from_file_location("sesiones", SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def git(raiz, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "-C", str(raiz), *args], env=env, capture_output=True, encoding="utf-8", errors="replace", check=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path, request):
    raiz = tmp_path / getattr(request, "param", "repo")
    raiz.mkdir()
    git(raiz, "init", "-b", "main")
    git(raiz, "config", "user.name", "Prueba")
    git(raiz, "config", "user.email", "prueba@example.invalid")
    git(raiz, "config", "commit.gpgsign", "false")
    (raiz / "dato.txt").write_text("base\n", encoding="utf-8")
    git(raiz, "add", "dato.txt")
    git(raiz, "commit", "-m", "base")
    return raiz


@pytest.fixture
def vinculada(repo, tmp_path):
    ruta = tmp_path / "sesion"
    git(repo, "worktree", "add", "-b", "agente/tarea", str(ruta), "main")
    return ruta


def test_comprobar_acepta_worktree_propio(vinculada):
    assert cargar().comprobar(vinculada) == "agente/tarea"


def test_comprobar_rechaza_detached(vinculada):
    git(vinculada, "checkout", "--detach")
    sesiones = cargar()
    with pytest.raises(sesiones.SesionInvalida, match="detached"):
        sesiones.comprobar(vinculada)


def test_git_no_hereda_el_indice_de_un_hook(repo, vinculada, monkeypatch):
    monkeypatch.setenv("GIT_INDEX_FILE", str(repo / ".git" / "index"))
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    assert cargar().comprobar(vinculada) == "agente/tarea"


def test_bloqueo_se_comparte_entre_worktrees_y_no_se_roba(repo, vinculada):
    sesiones = cargar()
    with sesiones.bloqueo(repo):
        with pytest.raises(sesiones.SesionInvalida, match="integración ocupada"):
            with sesiones.bloqueo(vinculada):
                pytest.fail("dos integradores entraron juntos")
    with sesiones.bloqueo(vinculada):
        pass


def test_verificar_sella_un_sha_y_sin_cambios(repo, vinculada, monkeypatch):
    sesiones = cargar()
    ejecutados = []
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: ejecutados.append(raiz))
    recibo = sesiones.verificar(vinculada)
    assert recibo["head"] == git(vinculada, "rev-parse", "HEAD")
    assert recibo["main"] == git(repo, "rev-parse", "main")
    assert ejecutados == [vinculada]


def test_verificar_no_acepta_un_arbol_sucio(vinculada, monkeypatch):
    sesiones = cargar()
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: pytest.fail("no debe validar trabajo sin commit"))
    (vinculada / "ajeno.txt").write_text("no tocar", encoding="utf-8")
    with pytest.raises(sesiones.SesionInvalida, match="sin commitear"):
        sesiones.verificar(vinculada)


def test_integrar_exige_verificacion_previa(repo, vinculada):
    sesiones = cargar()
    antes = git(repo, "rev-parse", "HEAD")
    with pytest.raises(sesiones.SesionInvalida, match="verificar"):
        sesiones.integrar(vinculada)
    assert git(repo, "rev-parse", "HEAD") == antes


def test_integrar_hace_fast_forward_sin_borrar_la_rama(repo, vinculada, monkeypatch):
    sesiones = cargar()
    (repo / ".git" / "info" / "exclude").write_text("local.txt\n", encoding="utf-8")
    (repo / "local.txt").write_text("ignorado ajeno sin colisión\n", encoding="utf-8")
    (vinculada / "dato.txt").write_text("cambio\n", encoding="utf-8")
    git(vinculada, "add", "dato.txt")
    git(vinculada, "commit", "-m", "cambio")
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: None)
    esperado = sesiones.verificar(vinculada)["head"]
    assert sesiones.integrar(vinculada) == esperado
    assert git(repo, "rev-parse", "HEAD") == esperado
    assert git(repo, "status", "--porcelain") == ""
    assert git(vinculada, "branch", "--show-current") == "agente/tarea"
    assert (repo / "local.txt").read_text(encoding="utf-8") == "ignorado ajeno sin colisión\n"


@pytest.mark.parametrize("cambio", ["main", "rama", "sucio_principal", "sucio_propio"])
def test_integrar_rechaza_cambios_posteriores_sin_tocarlos(repo, vinculada, monkeypatch, cambio):
    sesiones = cargar()
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: None)
    sesiones.verificar(vinculada)
    destino = repo if cambio in ("main", "sucio_principal") else vinculada
    (destino / "ajeno.txt").write_text("trabajo de otra sesión\n", encoding="utf-8")
    if cambio in ("main", "rama"):
        git(destino, "add", "ajeno.txt")
        git(destino, "commit", "-m", "otra sesión")
    antes = git(repo, "rev-parse", "HEAD")
    with pytest.raises(sesiones.SesionInvalida):
        sesiones.integrar(vinculada)
    assert git(repo, "rev-parse", "HEAD") == antes
    assert (destino / "ajeno.txt").read_text(encoding="utf-8") == "trabajo de otra sesión\n"


def test_verificacion_fallida_no_deja_un_recibo_anterior(vinculada, monkeypatch):
    sesiones = cargar()
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: None)
    sesiones.verificar(vinculada)

    def falla(raiz):
        raise sesiones.SesionInvalida("fallaron los tests")

    monkeypatch.setattr(sesiones, "_validar", falla)
    with pytest.raises(sesiones.SesionInvalida):
        sesiones.verificar(vinculada)
    assert not sesiones._recibo(vinculada).exists()


def test_main_movida_durante_las_pruebas_no_se_sella(repo, vinculada, monkeypatch):
    sesiones = cargar()

    def mueve(raiz):
        (repo / "ajeno.txt").write_text("otro", encoding="utf-8")
        git(repo, "add", "ajeno.txt")
        git(repo, "commit", "-m", "otra sesión")

    monkeypatch.setattr(sesiones, "_validar", mueve)
    with pytest.raises(sesiones.SesionInvalida, match="durante las pruebas"):
        sesiones.verificar(vinculada)
    assert not sesiones._recibo(vinculada).exists()


def test_validadores_no_heredan_un_indice_ajeno(vinculada, monkeypatch):
    from types import SimpleNamespace

    sesiones = cargar()
    monkeypatch.setenv("GIT_INDEX_FILE", "indice-ajeno")
    llamadas = []

    def ejecutar(comando, **opciones):
        llamadas.append((comando, opciones))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(sesiones.subprocess, "run", ejecutar)
    sesiones._validar(vinculada)
    assert len(llamadas) == 3
    assert all("GIT_INDEX_FILE" not in opciones.get("env", os.environ) for _, opciones in llamadas)


def test_el_plazo_de_verificacion_se_ajusta_por_entorno(vinculada, monkeypatch):
    """La suite ya tarda más que el plazo fijo que había: un entorno propio evita leerla como fallo."""
    from types import SimpleNamespace

    sesiones = cargar()
    monkeypatch.setenv("SESIONES_PLAZO", "1234")
    plazos = []

    def ejecutar(comando, **opciones):
        plazos.append(opciones.get("timeout"))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(sesiones.subprocess, "run", ejecutar)
    sesiones._validar(vinculada)
    assert plazos == [1234.0, 1234.0, 1234.0]


def test_un_plazo_que_no_es_numero_se_rechaza_con_motivo(vinculada, monkeypatch):
    sesiones = cargar()
    monkeypatch.setenv("SESIONES_PLAZO", "media hora")
    with pytest.raises(sesiones.SesionInvalida, match="SESIONES_PLAZO"):
        sesiones._validar(vinculada)


@pytest.mark.parametrize("utf8_heredado", ["0", "1"])
def test_cli_rechaza_main_con_motivo(repo, utf8_heredado):
    import sys

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["PYTHONUTF8"] = utf8_heredado
    env.pop("PYTHONIOENCODING", None)
    resultado = subprocess.run(
        # Igual que el hook: el hijo emite UTF-8 aunque Windows herede el modo regional.
        [sys.executable, "-X", "utf8", str(SCRIPT), "comprobar", "--repo", str(repo)],
        capture_output=True,
        encoding="utf-8",
        errors="strict",
        env=env,
    )
    assert resultado.returncode == 1
    assert "BLOQUEADO" in resultado.stderr and "integración" in resultado.stderr


def test_fast_forward_imposible_no_deja_merge_pendiente(repo, vinculada, monkeypatch):
    sesiones = cargar()
    for destino, texto in [(repo, "main"), (vinculada, "rama")]:
        (destino / "dato.txt").write_text(texto, encoding="utf-8")
        git(destino, "add", "dato.txt")
        git(destino, "commit", "-m", texto)
    antes = git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: None)
    sesiones.verificar(vinculada)
    with pytest.raises(sesiones.SesionInvalida):
        sesiones.integrar(vinculada)
    assert git(repo, "rev-parse", "HEAD") == antes
    assert not (repo / ".git" / "MERGE_HEAD").exists()
    assert (repo / "dato.txt").read_text(encoding="utf-8") == "main"


@pytest.mark.parametrize("nombre", ["ignorado.txt", "ignorado/sub.txt"])
def test_integrar_no_sobrescribe_archivos_ignorados_ajenos(repo, vinculada, monkeypatch, nombre):
    sesiones = cargar()
    (repo / ".gitignore").write_text("ignorado.txt\nignorado/\n", encoding="utf-8")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-m", "ignorar archivos locales")
    git(vinculada, "merge", "--ff-only", "main")
    propio = vinculada / nombre
    propio.parent.mkdir(parents=True, exist_ok=True)
    propio.write_text("contenido-rama\n", encoding="utf-8")
    git(vinculada, "add", "-f", nombre)
    git(vinculada, "commit", "-m", "incorporar ruta antes ignorada")
    ajeno = repo / nombre
    ajeno.parent.mkdir(parents=True, exist_ok=True)
    ajeno.write_text("trabajo-ajeno\n", encoding="utf-8")
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    antes = git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(sesiones, "_validar", lambda raiz: None)
    sesiones.verificar(vinculada)
    with pytest.raises(sesiones.SesionInvalida):
        sesiones.integrar(vinculada)
    assert ajeno.read_text(encoding="utf-8") == "trabajo-ajeno\n"
    assert git(repo, "rev-parse", "HEAD") == antes
    assert not (repo / ".git" / "MERGE_HEAD").exists()


@pytest.mark.parametrize("repo", ["repo con espacios"], indirect=True)
def test_hook_real_bloquea_main_y_permite_un_worktree_anterior(repo, vinculada):
    import shutil

    # El hook hace `exec uv run ...`: sin uv en PATH el commit igual queda bloqueado (fail-closed),
    # pero stderr trae «uv: not found» y no puede traer BLOQUEADO. Saltar con motivo explícito:
    # nunca un silencio. Con uv presente, el requisito de BLOQUEADO en stderr no cambia.
    if shutil.which("uv") is None:
        pytest.skip("uv no está en PATH: el hook ejecuta 'uv run' y falla con 'uv: not found', no con BLOQUEADO")
    sesiones = cargar()
    hook = SCRIPT.parents[1] / ".githooks" / "pre-commit"
    assert hook.is_file(), "Falta el hook versionado"
    (repo / "scripts").mkdir()
    (repo / ".githooks").mkdir()
    shutil.copy2(SCRIPT, repo / "scripts" / "sesiones.py")
    shutil.copy2(hook, repo / ".githooks" / "pre-commit")
    (repo / ".githooks" / "pre-commit").chmod(0o755)
    git(repo, "add", "scripts/sesiones.py", ".githooks/pre-commit")
    git(repo, "commit", "-m", "coordinador y hook")
    destino = sesiones.instalar_hook(vinculada)
    assert git(repo, "config", "--get", "core.hooksPath") == destino
    assert sesiones.instalar_hook(vinculada) == destino
    antes = git(repo, "rev-parse", "HEAD")
    with pytest.raises(subprocess.CalledProcessError) as error:
        git(repo, "commit", "--allow-empty", "-m", "prohibido")
    assert "BLOQUEADO" in error.value.stderr and "integración" in error.value.stderr
    assert git(repo, "rev-parse", "HEAD") == antes
    # La rama anterior no trae el script: el hook canónico tiene que alcanzarla igualmente.
    assert not (vinculada / "scripts" / "sesiones.py").exists()
    (vinculada / "tarea.txt").write_text("cambio propio\n", encoding="utf-8")
    git(vinculada, "add", "tarea.txt")
    # El commit por ruta exporta un índice temporal al hook: no debe confundirse con main.
    git(vinculada, "commit", "-m", "permitido", "--", "tarea.txt")
    assert git(vinculada, "log", "-1", "--format=%s") == "permitido"
    git(vinculada, "checkout", "--detach")
    with pytest.raises(subprocess.CalledProcessError) as error:
        git(vinculada, "commit", "--allow-empty", "-m", "detached prohibido")
    assert "detached" in error.value.stderr
    git(repo, "switch", "-c", "otra-rama-en-principal")
    with pytest.raises(subprocess.CalledProcessError) as error:
        git(repo, "commit", "--allow-empty", "-m", "principal prohibido")
    assert "integración" in error.value.stderr


@pytest.mark.parametrize("tipo", ["configurado", "directorio_predeterminado"])
def test_instalar_hook_no_desactiva_hooks_ajenos(repo, tipo):
    sesiones = cargar()
    if tipo == "configurado":
        git(repo, "config", "core.hooksPath", "hooks-ajenos")
    else:
        (repo / ".git" / "hooks" / "pre-push").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    antes = git(repo, "config", "--get", "--default", "", "core.hooksPath")
    with pytest.raises(sesiones.SesionInvalida, match="hooks"):
        sesiones.instalar_hook(repo)
    assert git(repo, "config", "--get", "--default", "", "core.hooksPath") == antes
    if tipo == "directorio_predeterminado":
        assert (repo / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8") == "#!/bin/sh\nexit 0\n"


def test_instalar_hook_faltante_no_cambia_configuracion(repo):
    sesiones = cargar()
    with pytest.raises(sesiones.SesionInvalida, match="Falta el hook"):
        sesiones.instalar_hook(repo)
    assert git(repo, "config", "--get", "--default", "", "core.hooksPath") == ""


def test_comprobar_rechaza_el_arbol_compartido(repo):
    sesiones = cargar()
    with pytest.raises(sesiones.SesionInvalida, match="integración"):
        sesiones.comprobar(repo)


def _estados(raiz):
    return {f["ruta"].name: f["estado"] for f in cargar().sesiones(raiz)}


def test_sesiones_clasifica_sin_tocar_nada(repo, vinculada):
    assert _estados(repo) == {"repo": "integracion", "sesion": "integrada"}
    assert git(repo, "worktree", "list", "--porcelain").count("worktree ") == 2


def test_cerrar_sin_de_verdad_solo_informa(repo, vinculada):
    sesiones = cargar()
    filas = sesiones.cerrar(repo)
    assert [(f["ruta"].name, f["accion"]) for f in filas] == [("sesion", "se-retiraria")]
    # Desde la propia sesión el árbol es «actual» y no se propone nunca.
    assert sesiones.cerrar(vinculada) == []
    assert vinculada.is_dir()
    assert git(repo, "branch", "--list", "agente/tarea") != ""


def test_cerrar_retira_arbol_integrado_y_su_rama(repo, vinculada):
    sesiones = cargar()
    antes = git(repo, "rev-parse", "HEAD")
    filas = sesiones.cerrar(repo, de_verdad=True)
    assert [(f["rama"], f["accion"]) for f in filas] == [("agente/tarea", "retirada")]
    assert not vinculada.exists()
    assert git(repo, "branch", "--list", "agente/tarea") == ""
    assert git(repo, "rev-parse", "HEAD") == antes
    assert git(repo, "status", "--porcelain") == ""


def test_cerrar_no_retira_commits_fuera_de_main(repo, vinculada):
    (vinculada / "dato.txt").write_text("cambio sin integrar\n", encoding="utf-8")
    git(vinculada, "commit", "-am", "trabajo pendiente")
    assert _estados(repo)["sesion"] == "pendiente"
    assert cargar().cerrar(repo, de_verdad=True) == []
    assert vinculada.is_dir()
    assert git(repo, "branch", "--list", "agente/tarea") != ""


def test_sesiones_informa_redundante_pero_no_la_retira(repo, vinculada):
    (vinculada / "dato.txt").write_text("cambio\n", encoding="utf-8")
    git(vinculada, "commit", "-am", "cambio")
    # El mismo parche con otro SHA y otro mensaje: no es ancestro, pero nada se perdería.
    git(repo, "cherry-pick", "--no-commit", git(vinculada, "rev-parse", "HEAD"))
    git(repo, "commit", "-m", "el cambio, traído a main")
    assert _estados(repo)["sesion"] == "redundante"
    assert cargar().cerrar(repo, de_verdad=True) == []
    assert git(repo, "branch", "--list", "agente/tarea") != ""


def test_cerrar_no_retira_un_arbol_sucio(repo, vinculada):
    (vinculada / "ajeno.txt").write_text("no tocar\n", encoding="utf-8")
    assert _estados(repo)["sesion"] == "sucia"
    assert cargar().cerrar(repo, de_verdad=True) == []
    assert (vinculada / "ajeno.txt").read_text(encoding="utf-8") == "no tocar\n"


def test_cerrar_no_retira_detached_ni_bloqueado(repo, vinculada):
    git(vinculada, "checkout", "--detach")
    assert _estados(repo)["sesion"] == "detached"
    git(vinculada, "checkout", "agente/tarea")
    git(repo, "worktree", "lock", str(vinculada))
    assert _estados(repo)["sesion"] == "bloqueada"
    assert cargar().cerrar(repo, de_verdad=True) == []
    assert vinculada.is_dir()


def test_sesiones_marca_lo_que_tiene_un_proceso_vivo(repo, vinculada):
    import sys

    if sys.platform == "win32":
        pytest.skip("Windows no informa el directorio de trabajo de otros procesos")
    proceso = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=vinculada)
    try:
        assert _estados(repo)["sesion"] == "en uso"
        assert cargar().cerrar(repo, de_verdad=True) == []
        assert vinculada.is_dir()
        assert git(repo, "branch", "--list", "agente/tarea") != ""
    finally:
        proceso.terminate()
        proceso.wait(timeout=10)
    assert _estados(repo)["sesion"] == "integrada"


def test_cerrar_retiene_lo_ignorado_que_no_esta_en_main(repo, vinculada):
    (repo / ".git" / "info" / "exclude").write_text("local.txt\n", encoding="utf-8")
    (vinculada / "local.txt").write_text("corrida paga\n", encoding="utf-8")
    sesiones = cargar()
    assert _estados(repo)["sesion"] == "integrada"
    assert sesiones.cerrar(repo)[0]["accion"] == "retenida"
    filas = sesiones.cerrar(repo, de_verdad=True)
    assert [(f["accion"], f["ignorados"]) for f in filas] == [("retenida", ["local.txt"])]
    assert (vinculada / "local.txt").read_text(encoding="utf-8") == "corrida paga\n"
    assert git(repo, "branch", "--list", "agente/tarea") != ""


def test_cerrar_con_ignorados_es_una_decision_explicita(repo, vinculada):
    (repo / ".git" / "info" / "exclude").write_text("local.txt\n", encoding="utf-8")
    (vinculada / "local.txt").write_text("caché regenerable\n", encoding="utf-8")
    sesiones = cargar()
    assert sesiones.cerrar(repo)[0]["accion"] == "retenida"
    assert sesiones.cerrar(repo, con_ignorados=True)[0]["accion"] == "se-retiraria"
    filas = sesiones.cerrar(repo, de_verdad=True, con_ignorados=True)
    assert [f["accion"] for f in filas] == ["retirada"]
    assert not vinculada.exists()
    assert git(repo, "branch", "--list", "agente/tarea") == ""


def test_cerrar_informa_un_directorio_borrado_y_lo_poda(repo, vinculada):
    import shutil

    shutil.rmtree(vinculada)
    assert _estados(repo)["sesion"] == "desaparecida"
    cargar().cerrar(repo, de_verdad=True)
    assert "sesion" not in git(repo, "worktree", "list")


def test_cerrar_no_entra_si_otra_sesion_tiene_el_bloqueo(repo, vinculada):
    sesiones = cargar()
    with sesiones.bloqueo(repo):
        with pytest.raises(sesiones.SesionInvalida, match="integración ocupada"):
            sesiones.cerrar(repo, de_verdad=True)
    assert vinculada.is_dir()
    assert git(repo, "branch", "--list", "agente/tarea") != ""


def test_cerrar_reclasifica_dentro_del_bloqueo(repo, vinculada, monkeypatch):
    sesiones = cargar()
    original = sesiones.sesiones
    bajo_bloqueo = []

    def clasifica(raiz):
        bajo_bloqueo.append((raiz / ".git" / "mcp-integracion.lock").exists())
        return original(raiz)

    monkeypatch.setattr(sesiones, "sesiones", clasifica)
    sesiones.cerrar(repo, de_verdad=True)
    # Una sola clasificación, y ya con el bloqueo tomado: nunca se retira con una foto vieja.
    assert bajo_bloqueo == [True]
