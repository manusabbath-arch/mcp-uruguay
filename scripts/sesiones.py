"""Herramientas locales para trabajar en worktrees y reservar el árbol principal para integración."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path


class SesionInvalida(RuntimeError):
    """La operación no puede continuar sin poner en riesgo otra sesión."""


def git(raiz: Path, *args: str) -> str:
    # Un hook de commit puede exportar GIT_INDEX_FILE/GIT_DIR: no llevarlos a otro worktree.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    resultado = subprocess.run(
        ["git", "-C", str(raiz), *args],
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if resultado.returncode:
        raise SesionInvalida(resultado.stderr.strip() or "Git no pudo comprobar el estado")
    return resultado.stdout.strip()


@contextmanager
def bloqueo(raiz: Path):
    """Solo un integrador cooperante por repo. Nunca se roba ni se borra un bloqueo ajeno."""
    comun = Path(git(raiz, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    candado = comun / "mcp-integracion.lock"
    try:
        candado.mkdir()
    except FileExistsError as e:
        raise SesionInvalida("integración ocupada: esperar al integrador; no borrar su bloqueo") from e
    try:
        (candado / "propietario.txt").write_text(f"pid={os.getpid()}\n", encoding="utf-8")
        yield
    finally:
        (candado / "propietario.txt").unlink(missing_ok=True)
        candado.rmdir()


def comprobar(raiz: Path) -> str:
    rama = git(raiz, "branch", "--show-current")
    comun = Path(git(raiz, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    propio = Path(git(raiz, "rev-parse", "--absolute-git-dir"))
    if propio.resolve() == comun.resolve() or rama == "main":
        raise SesionInvalida("Árbol de integración: crear un worktree y una rama propios antes de escribir o commitear")
    if not rama:
        raise SesionInvalida("HEAD detached: crear una rama propia antes de trabajar")
    return rama


def _limpio(raiz: Path) -> None:
    if git(raiz, "status", "--porcelain", "--untracked-files=all"):
        raise SesionInvalida("Hay cambios sin commitear: no mover, limpiar ni guardar trabajo ajeno")
    for estado in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer"):
        if Path(git(raiz, "rev-parse", "--path-format=absolute", "--git-path", estado)).exists():
            raise SesionInvalida(f"Operación Git pendiente ({estado}): no abortarla si no es propia")


def _recibo(raiz: Path) -> Path:
    return Path(git(raiz, "rev-parse", "--absolute-git-dir")) / "mcp-verificado.json"


#: Plazo de cada comando de verificación, en segundos. Era 600 y la suite pasó de 4 a ~15 minutos: una
#: corrida legítima terminaba como plazo agotado y sin recibo. Se ajusta con `SESIONES_PLAZO`.
PLAZO_POR_DEFECTO = 1800


def _plazo() -> float:
    crudo = os.environ.get("SESIONES_PLAZO")
    if crudo is None:
        return float(PLAZO_POR_DEFECTO)
    try:
        return float(crudo)
    except ValueError as e:
        raise SesionInvalida(f"SESIONES_PLAZO={crudo!r}: tiene que ser un número de segundos") from e


def _validar(raiz: Path) -> None:
    plazo = _plazo()
    for comando in (
        ["uvx", "ruff", "check", "scripts", "src", "tests"],
        ["uvx", "ruff", "format", "--check", "scripts", "src", "tests"],
        ["uv", "run", "--extra", "test", "pytest", "-q"],
    ):
        print("Verificando:", " ".join(comando), flush=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        if subprocess.run(comando, cwd=raiz, env=env, timeout=plazo).returncode:
            raise SesionInvalida("La verificación falló: no hay autorización de integración")


def verificar(raiz: Path) -> dict:
    comprobar(raiz)
    ruta = _recibo(raiz)
    ruta.unlink(missing_ok=True)  # una corrida fallida invalida cualquier permiso anterior
    _limpio(raiz)
    recibo = {"head": git(raiz, "rev-parse", "HEAD"), "main": git(raiz, "rev-parse", "refs/heads/main")}
    _validar(raiz)
    _limpio(raiz)
    if recibo != {"head": git(raiz, "rev-parse", "HEAD"), "main": git(raiz, "rev-parse", "refs/heads/main")}:
        raise SesionInvalida("HEAD o main cambió durante las pruebas: repetir la verificación")
    ruta.write_text(json.dumps(recibo), encoding="utf-8")
    return recibo


def _integracion(raiz: Path) -> Path:
    camino = None
    for campo in git(raiz, "worktree", "list", "--porcelain", "-z").split("\0"):
        if campo.startswith("worktree "):
            camino = Path(campo.removeprefix("worktree "))
        elif campo == "branch refs/heads/main" and camino is not None:
            return camino
    raise SesionInvalida("main no está en un worktree: no se elige un árbol de integración por suposición")


def integrar(raiz: Path) -> str:
    comprobar(raiz)
    with bloqueo(raiz):
        try:
            recibo = json.loads(_recibo(raiz).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise SesionInvalida("Falta verificar esta rama: ejecutar sesiones.py verificar") from e
        _limpio(raiz)
        esperado = {"head": git(raiz, "rev-parse", "HEAD"), "main": git(raiz, "rev-parse", "refs/heads/main")}
        if recibo != esperado:
            raise SesionInvalida("HEAD o main cambió desde las pruebas: actualizar la rama y volver a verificar")
        destino = _integracion(raiz)
        _limpio(destino)
        if git(destino, "branch", "--show-current") != "main" or git(destino, "rev-parse", "HEAD") != esperado["main"]:
            raise SesionInvalida("El árbol de integración cambió: no se toca")
        # Un SHA, no una rama móvil. --ff-only no deja una resolución de merge pendiente.
        # --no-overwrite-ignore también protege archivos locales que status no muestra.
        git(destino, "merge", "--ff-only", "--no-overwrite-ignore", "--no-edit", esperado["head"])
        _limpio(destino)
        if git(destino, "rev-parse", "HEAD") != esperado["head"]:
            raise SesionInvalida("HEAD de integración inesperado: inspeccionar sin resetear trabajo ajeno")
        _recibo(raiz).unlink(missing_ok=True)
        return esperado["head"]


def _entorno() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _es_ancestro(raiz: Path, rama: str) -> bool:
    """Solo un 0 de Git autoriza a retirar: un error se trata como «no integrada»."""
    return (
        subprocess.run(
            ["git", "-C", str(raiz), "merge-base", "--is-ancestor", f"refs/heads/{rama}", "refs/heads/main"],
            env=_entorno(),
            capture_output=True,
            timeout=30,
        ).returncode
        == 0
    )


def _arboles(raiz: Path) -> list[dict]:
    """Worktrees registrados, con su rama y sus marcas, tal como los informa Git."""
    arboles: list[dict] = []
    entrada: dict | None = None
    for campo in git(raiz, "worktree", "list", "--porcelain", "-z").split("\0"):
        if campo.startswith("worktree "):
            entrada = {"ruta": Path(campo.removeprefix("worktree ")), "rama": None}
            entrada.update(detached=False, bloqueado=False)
            # Una línea por worktree: la marca de bloqueo puede venir sin motivo.
            arboles.append(entrada)
        elif entrada is None:
            continue
        elif campo.startswith("branch "):
            entrada["rama"] = campo.removeprefix("branch refs/heads/")
        elif campo == "detached":
            entrada["detached"] = True
        elif campo == "locked" or campo.startswith("locked "):
            entrada["bloqueado"] = True
        elif campo == "":
            entrada = None
    return arboles


def _parches_fuera(raiz: Path, rama: str) -> bool:
    """`git cherry` marca con «+» el commit cuyo parche no está en main."""
    salida = git(raiz, "cherry", "main", f"refs/heads/{rama}")
    return any(linea.startswith("+") for linea in salida.splitlines())


def _ignorados(raiz: Path) -> list[str]:
    """Rutas ignoradas por Git: no están en main y `git worktree remove` las borra sin preguntar."""
    salida = git(raiz, "status", "--porcelain", "-z", "--ignored=matching", "--untracked-files=all")
    return [campo[3:] for campo in salida.split("\0") if campo.startswith("!! ")]


def _cwds_vivos() -> list[Path]:
    """Directorios de trabajo de procesos vivos. Best-effort: en Windows no se informan."""
    if sys.platform == "win32":
        return []
    if Path("/proc").is_dir():
        vivos = []
        for enlace in Path("/proc").glob("[0-9]*/cwd"):
            try:
                vivos.append(Path(enlace.resolve()))
            except OSError:
                continue  # procesos de otro usuario: no se pueden leer
        return vivos
    try:
        salida = subprocess.run(
            ["lsof", "-w", "-a", "-d", "cwd", "-F", "n"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [Path(linea[1:]) for linea in salida.splitlines() if linea.startswith("n")]


def _esta_en_uso(ruta: Path, vivos: list[Path]) -> bool:
    return any(actual == ruta or actual.is_relative_to(ruta) for actual in vivos)


def sesiones(raiz: Path) -> list[dict]:
    """Clasifica cada worktree. Solo `integrada` es retirable: el resto se informa y no se toca."""
    principal = _integracion(raiz).resolve()
    propio = Path(git(raiz, "rev-parse", "--show-toplevel")).resolve()
    vivos = _cwds_vivos()
    filas = []
    for arbol in _arboles(raiz):
        ruta = arbol["ruta"].resolve()
        fila = {"ruta": ruta, "rama": arbol["rama"], "estado": "", "detalle": "", "ignorados": []}
        if ruta == principal:
            fila.update(estado="integracion", detalle="árbol de main")
        elif ruta == propio:
            fila.update(estado="actual", detalle="esta sesión")
        elif not ruta.is_dir():
            fila.update(estado="desaparecida", detalle="el directorio ya no existe")
        elif arbol["detached"]:
            fila.update(estado="detached", detalle="HEAD sin rama: no se retira")
        elif arbol["bloqueado"]:
            fila.update(estado="bloqueada", detalle="bloqueo de Git: no se retira")
        elif git(ruta, "status", "--porcelain", "--untracked-files=all"):
            fila.update(estado="sucia", detalle="cambios sin commit")
        elif _esta_en_uso(ruta, vivos):
            fila.update(estado="en uso", detalle="un proceso tiene ahí su directorio de trabajo")
        elif arbol["rama"] is None:
            fila.update(estado="detached", detalle="HEAD sin rama: no se retira")
        elif _es_ancestro(raiz, arbol["rama"]):
            # Lo versionado está en main; lo ignorado no, y Git lo borraría sin avisar.
            ignorados = _ignorados(ruta)
            detalle = "todo su contenido versionado está en main"
            if ignorados:
                detalle += f"; {len(ignorados)} rutas ignoradas no están en main"
            fila.update(estado="integrada", detalle=detalle, ignorados=ignorados)
        else:
            fuera = git(raiz, "rev-list", "--count", f"main..refs/heads/{arbol['rama']}")
            if _parches_fuera(raiz, arbol["rama"]):
                fila.update(estado="pendiente", detalle=f"{fuera} commits fuera de main")
            else:
                # Mismo parche, otro SHA (cherry-pick o rebase): se informa, no se retira solo.
                fila.update(estado="redundante", detalle=f"{fuera} commits con parche ya en main")
        filas.append(fila)
    return filas


def cerrar(raiz: Path, de_verdad: bool = False, con_ignorados: bool = False) -> list[dict]:
    """Retira los worktrees integrados y sus ramas.

    Sin `--de-verdad` solo informa qué retiraría. Lo que tiene rutas ignoradas se retiene: esas rutas
    no están en main y `git worktree remove` las borra sin preguntar. `--con-ignorados` es la
    decisión explícita de que se pueden perder.
    """
    if not de_verdad:
        filas = []
        for fila in sesiones(raiz):
            if fila["estado"] != "integrada":
                continue
            retenida = bool(fila["ignorados"]) and not con_ignorados
            filas.append(dict(fila, accion="retenida" if retenida else "se-retiraria"))
        return filas
    with bloqueo(raiz):
        # Registros de directorios borrados a mano: Git los suelta sin tocar ramas.
        git(raiz, "worktree", "prune")
        # Otra sesión pudo integrar, ensuciar o crear trabajo entre la lista y el cierre.
        resultado = []
        for fila in sesiones(raiz):
            if fila["estado"] != "integrada":
                continue
            if fila["ignorados"] and not con_ignorados:
                resultado.append(dict(fila, accion="retenida"))
                continue
            # Sin --force: si Git ve algo que la clasificación no vio, se detiene.
            git(raiz, "worktree", "remove", str(fila["ruta"]))
            # La rama estaba en main bajo el mismo bloqueo; Git ya no la tiene en uso.
            git(raiz, "branch", "-D", fila["rama"])
            resultado.append(dict(fila, accion="retirada"))
        return resultado


def instalar_hook(raiz: Path) -> str:
    """Instala solo en este clon, sin ocultar hooks anteriores ni depender de cada rama."""
    with bloqueo(raiz):
        principal = _integracion(raiz)
        destino = (principal / ".githooks").resolve()
        actual = git(raiz, "config", "--get", "--default", "", "core.hooksPath")
        if actual and actual != destino.as_posix():
            raise SesionInvalida("Ya hay hooks configurados: revisar antes de reemplazarlos")
        if not actual:
            comun = Path(git(raiz, "rev-parse", "--path-format=absolute", "--git-common-dir"))
            if any(p.is_file() and not p.name.endswith(".sample") for p in (comun / "hooks").glob("*")):
                raise SesionInvalida("Hay hooks anteriores en el directorio Git: no se desactivan automáticamente")
        _limpio(principal)
        hook = destino / "pre-commit"
        if not hook.is_file() or not os.access(hook, os.X_OK):
            raise SesionInvalida("Falta el hook ejecutable en main: integrar antes de instalar")
        git(principal, "ls-files", "--error-unmatch", "--", ".githooks/pre-commit", "scripts/sesiones.py")
        git(raiz, "config", "--local", "core.hooksPath", destino.as_posix())
        if git(raiz, "config", "--get", "core.hooksPath") != destino.as_posix():
            raise SesionInvalida("La configuración efectiva del hook no coincide: revisar las opciones del worktree")
        return destino.as_posix()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "accion", choices=["estado", "sesiones", "cerrar", "comprobar", "verificar", "integrar", "instalar-hook"]
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--de-verdad",
        action="store_true",
        help="cerrar: retira los worktrees integrados; sin esto solo informa cuáles retiraría",
    )
    parser.add_argument(
        "--con-ignorados",
        action="store_true",
        help="cerrar: acepta perder rutas ignoradas (venv, cachés) que no están en main",
    )
    args = parser.parse_args(argv)
    try:
        if args.accion == "estado":
            print(git(args.repo, "worktree", "list", "--porcelain"))
            print("hooks:", git(args.repo, "config", "--get", "--default", "(no instalado)", "core.hooksPath"))
        elif args.accion == "sesiones":
            for fila in sesiones(args.repo):
                print(fila["estado"], fila["rama"] or "-", fila["ruta"], fila["detalle"], sep="\t")
        elif args.accion == "cerrar":
            retiradas = cerrar(args.repo, args.de_verdad, args.con_ignorados)
            for fila in retiradas:
                print(
                    fila["accion"],
                    fila["rama"],
                    fila["ruta"],
                    fila["detalle"],
                    ",".join(fila["ignorados"]),
                    sep="\t",
                )
            verbo = "retiradas" if args.de_verdad else "se retirarían"
            print(f"{len(retiradas)} {verbo}; el resto queda como está")
        elif args.accion == "comprobar":
            print("OK: worktree propio, rama", comprobar(args.repo))
        elif args.accion == "verificar":
            print(json.dumps(verificar(args.repo), ensure_ascii=False))
        elif args.accion == "instalar-hook":
            print("Hook instalado; configuración verificada:", instalar_hook(args.repo))
        else:
            print("Integrado y verificado:", integrar(args.repo))
        return 0
    except (SesionInvalida, OSError, subprocess.SubprocessError) as error:
        print(f"BLOQUEADO: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
