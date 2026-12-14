"""Frontera de entorno para el ejecutable MCP de terceros (revisión R1 y R2).

R1: los servidores stdio de un brazo (la propia `uvx` y los que spawnéa Codex) corren con un
entorno mínimo: un HOME y un TMPDIR temporales, PATH, y la caché de paquetes de `uv` reutilizada
explicitamente si existe (artefactos de paquetes, no credenciales). Nada más del entorno padre
llega al hijo: una variable como ANTHROPIC_API_KEY no sale de este proceso.

R2: los valores de `brazo.env` no van en argv. Se entregan como variables de entorno del proceso
(los valores no aparecen en la línea de comandos) y la config del servidor declara `env_vars`,
que según el esquema oficial de Codex (RawMcpServerConfig, learn.chatgpt.com/docs/config-schema.json)
es una lista de NOMBRES de variables del host a pasar al servidor; los valores nunca se serializan
en los `-c`. Si la versión de Codex instalada no admite ese campo, `--strict-config` lo rechaza y el
preflight del brazo falla visiblemente: ese límite se declara, no se encubre.

En Linux, /proc/<pid>/environ solo puede leerlo el dueño del proceso; /proc/<pid>/cmdline (argv) es
legible por cualquier proceso local. Por eso el valor viaja en el environment y no en un argumento.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

#: Lo que el entorno mínimo copia del padre. PATH es necesario para resolver `uvx` y `codex`;
#: UV_CACHE_DIR reutiliza la caché de paquetes autorizados para no re-descargar todo en cada corrida.
_COPIAR = ("PATH", "UV_CACHE_DIR", "TEMP", "TMP")


class EntornoTemporal:
    """Un raíz de directorios temporales: HOME, TMP y caché propias de esta corrida de brazo.

    Context manager sincrónico: al salir borra el raíz completo. Las rutas vacías al entrar:
    el servidor empieza sin HOME precargado y arma su estado (cachés, configs) dentro del directorio
    temporal, que el comparador borra al terminar el brazo.
    """

    def __init__(self, raiz=None):
        self._raiz_fija = raiz
        self.base: Path | None = None

    def __enter__(self):
        if self._raiz_fija is not None:
            self.base = Path(self._raiz_fija)
            self.base.mkdir(parents=True, exist_ok=True)
        else:
            self.base = Path(tempfile.mkdtemp(prefix="comparar-entorno-"))
        self.home = self.base / "home"
        self.tmp = self.base / "tmp"
        self.cache = self.base / "cache"
        for carpeta in (self.home, self.tmp, self.cache):
            carpeta.mkdir(parents=True, exist_ok=True)
        return self

    def __exit__(self, *exc):
        self.cerrar()
        return False

    def cerrar(self):
        if self.base is not None:
            shutil.rmtree(self.base, ignore_errors=True)
            self.base = None

    def base_env(self) -> dict[str, str]:
        """El entorno mínimo compartido por los hijos: solo lo declarado, nada del resto del padre."""
        if self.base is None:
            raise RuntimeError("EntornoTemporal no está activo: usalo como context manager")
        env = {k: v for k in _COPIAR if (v := os.environ.get(k)) is not None}
        env["HOME"] = str(self.home)
        env["TMPDIR"] = str(self.tmp)
        env["XDG_CACHE_HOME"] = str(self.cache)
        # Sin UV_CACHE_DIR en el padre, apuntar la caché de uv al temporal: los paquetes se
        # re-descargan por corrida, pero el servidor no ve la caché del usuario.
        if os.environ.get("UV_CACHE_DIR") is None and (Path.home() / ".cache" / "uv").is_dir():
            env["UV_CACHE_DIR"] = str(Path.home() / ".cache" / "uv")
        return env

    def con_copiadas(self, variables: dict[str, str] | None) -> dict[str, str]:
        """Env mínimo pasando por encima las variables que pide el brazo (sin tocar el padre)."""
        env = self.base_env()
        env.update(variables or {})
        return env


def entorno_stdio(brazo: dict, temp: EntornoTemporal) -> dict[str, str]:
    """Entorno del servidor stdio de un brazo vía `mcp.Client`: mínimo + el env del brazo."""
    return temp.con_copiadas(brazo.get("env"))


def entorno_codex(brazo: dict, temp: EntornoTemporal) -> dict[str, str]:
    """Entorno del proceso `codex`: mínimo + CODEX_HOME real si existe (Codex autentica ahí).

    El comparador no abre CODEX_HOME ni sus archivos: solo se lo señala a Codex, que con HOME
    temporal seguiría buscando su login en el HOME nuevo y fallaría. Si no existe (por ejemplo en
    una máquina sin Codex), se omite y Codex usa su valor por defecto.
    """
    env = temp.con_copiadas(brazo.get("env"))
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if codex_home.is_dir():
        env["CODEX_HOME"] = str(codex_home)
    return env


def con_entorno_aislado(destino: Any, brazo: dict, temp: EntornoTemporal):
    """Un destino de `mcp.Client` con el entorno mínimo (R1); los servidores in-process quedan igual."""
    try:
        from mcp import StdioServerParameters
    except ImportError:  # pragma: no cover - mcp siempre está en los usos reales del comparador
        return destino
    if isinstance(destino, StdioServerParameters):
        # StdioServerParameters es un modelo pydantic: `model_copy` copia sin tocar el original.
        return destino.model_copy(update={"env": entorno_stdio(brazo, temp)})
    return destino
