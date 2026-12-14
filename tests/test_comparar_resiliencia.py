"""Offline retries, quota cuts, cancellation, question isolation and durable resume through the CLI.

Los reintentos quedan reservados para el throttling pasajero (429 sin texto de cuota, 5xx, conexiones
reiniciadas). Una cuota agotada corta el motor de una (S1) con salida distinta y reanudación posterior;
la cancelación de la petición cierra el socket de verdad (S2); y la reanudación recupera prefijos
válidos con cola dañada y valida el manifiesto de experimento (S4, L5).
"""

import asyncio
import contextlib
import json
import socket
import sys
import threading
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.error import URLError

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402
import motor_ollama  # noqa: E402

BANCO = {
    "preguntas": [
        {"id": name, "conjunto": "desarrollo", "tipo": "texto", "pregunta": name, "patron": "yes"}
        for name in ("one", "two", "three")
    ]
}

ARGS = ["--motor", "ollama", "--modelo", "test", "--brazo", "sin", "--salida"]


def banco_comun(monkeypatch, tmp_path):
    bank = tmp_path / "bank.json"
    bank.write_text(json.dumps(BANCO))
    monkeypatch.setitem(comparar.PANELES, "uruguay", bank)


def resultado_de(tmp_path) -> Path:
    """El JSON final de la corrida (no el banco de preguntas y no el manifiesto)."""
    candidatas = [
        p for p in tmp_path.glob("*.json") if "-comparar-" in p.name and not p.name.endswith("-manifiesto.json")
    ]
    (resultado,) = candidatas
    return resultado


def cliente_ok(monkeypatch):
    class Cliente:
        messages = None
        reintentos_429 = 0

        def __init__(self):
            self.messages = self
            self.seen = []

        async def create(self, **kwargs):
            self.seen.append(kwargs["messages"][0]["content"])
            return NS(
                content=[NS(type="text", text="RESPUESTA: yes")],
                stop_reason="end_turn",
                usage=NS(input_tokens=7, output_tokens=2),
            )

    fake = Cliente()
    monkeypatch.setattr(motor_ollama, "ClienteOllama", lambda: fake)
    return fake


def scriptar(monkeypatch, respuestas, capturar=None):
    """Cada entrada da (status, headers, bytes) o levanta; se puede inspeccionar el cuerpo pedido."""

    class Peticion:
        def __init__(self, url, cuerpo, timeout):
            if capturar is not None:
                capturar.append(cuerpo)

        def ejecutar(self):
            item = next(respuestas)
            if isinstance(item, Exception):
                raise item
            return item

        def cerrar(self):
            pass

    monkeypatch.setattr(motor_ollama.ClienteOllama, "_nueva_peticion", lambda self, cuerpo: Peticion("", cuerpo, 1))


# --- S1: throttling pasajero se reintenta; cuota agotada no ------------------------------------------


def fabricar_peticion(monkeypatch, resultado_de):
    """Parcha `_nueva_peticion` con un objeto petición cuyo `ejecutar` corre `resultado_de`."""

    class Peticion:
        def __init__(self, url, cuerpo, timeout):
            self.cuerpo = cuerpo

        def ejecutar(self):
            item = resultado_de()
            if isinstance(item, Exception):
                raise item
            return item

        def cerrar(self):
            pass

    monkeypatch.setattr(motor_ollama.ClienteOllama, "_nueva_peticion", lambda self, cuerpo: Peticion("", cuerpo, 1))


@pytest.mark.parametrize("failure", [503, "reset", "urlreset"])
def test_retry_backoff_and_exhaustion(monkeypatch, failure):
    sleeps, pedidos = [], []

    async def sleep(seconds):
        sleeps.append(seconds)

    def resultado():
        pedidos.append(1)
        if failure == "urlreset":
            raise URLError(ConnectionResetError("reset"))
        if failure == "reset":
            raise ConnectionResetError("reset")
        return 503, None, b"provider busy"

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    fabricar_peticion(monkeypatch, resultado)
    client = motor_ollama.ClienteOllama()
    with pytest.raises(RuntimeError, match="5 attempts"):
        asyncio.run(client.create(model="test", messages=[]))
    assert len(pedidos) == 5 and sleeps == [5, 15, 45, 90] and client.reintentos_429 == 0


def test_un_429_de_throttle_sin_texto_de_cuota_sigue_reintentando(monkeypatch):
    """La parte válida del patrón viejo: un 429 sin texto de cuota sigue siendo throttle pasajero."""
    sleeps, pedidos = [], []

    async def sleep(seconds):
        sleeps.append(seconds)

    def resultado():
        pedidos.append(1)
        return 429, None, b"provider busy"

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    fabricar_peticion(monkeypatch, resultado)
    client = motor_ollama.ClienteOllama()
    with pytest.raises(RuntimeError, match="5 attempts"):
        asyncio.run(client.create(model="test", messages=[]))
    assert len(pedidos) == 5 and sleeps == [5, 15, 45, 90] and client.reintentos_429 == 4


@pytest.mark.parametrize(
    "cuerpo",
    [
        b"You've hit your usage limit. Try again at 22:16 UTC",
        b"You've hit your weekly limit. Your usage resets tomorrow",
        b"model unavailable: usage limit reached",
    ],
)
def test_cuota_agotada_no_se_reintenta(monkeypatch, cuerpo):
    sleeps, pedidos = [], []

    async def sleep(seconds):
        sleeps.append(seconds)

    def resultado():
        pedidos.append(1)
        return 429, None, cuerpo

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    fabricar_peticion(monkeypatch, resultado)
    client = motor_ollama.ClienteOllama()
    with pytest.raises(motor_ollama.LimiteUso) as atrapado:
        asyncio.run(client.create(model="test", messages=[]))
    assert len(pedidos) == 1 and sleeps == [] and client.reintentos_429 == 0
    assert "limit" in str(atrapado.value)  # cada texto de cuota nombra el límite
    if b"Try again at" in cuerpo:
        assert atrapado.value.reinicio == "22:16 UTC"


def test_cuota_via_error_json_corta_y_el_motor_queda_detenido(monkeypatch):
    pedidos = []

    async def sleep(seconds):
        raise AssertionError("la cuota agotada no debe esperar nada")

    def resultado():
        pedidos.append(1)
        if len(pedidos) == 1:
            return 200, None, json.dumps({"error": "You've hit your usage limit. Try again at 08:00"}).encode()
        raise AssertionError("el motor quedó detenido: no debió haber segundo pedido")

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    fabricar_peticion(monkeypatch, resultado)
    client = motor_ollama.ClienteOllama()
    with pytest.raises(motor_ollama.LimiteUso) as primero:
        asyncio.run(client.create(model="test", messages=[]))
    assert primero.value.reinicio == "08:00"
    with pytest.raises(motor_ollama.LimiteUso):
        asyncio.run(client.create(model="test", messages=[]))
    assert len(pedidos) == 1  # el motor queda detenido: la segunda llamada no salió a la red


# --- Retry-After y errores no reintentables ----------------------------------------------------------


@pytest.mark.parametrize("header,expected", [("22", 22), ("bad", 5), ("-2", 5), ("date", 30)])
def test_retry_after_then_success(monkeypatch, header, expected):
    sleeps, pedidos = [], []
    now = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    if header == "date":
        header = format_datetime(datetime.fromtimestamp(now + 30, timezone.utc), usegmt=True)
    monkeypatch.setattr(motor_ollama.time, "time", lambda: now)

    async def sleep(seconds):
        sleeps.append(seconds)

    def resultado():
        pedidos.append(1)
        if len(pedidos) == 1:
            return 429, {"Retry-After": header}, b"rate limited"
        return 200, None, json.dumps({"message": {"content": "done"}, "prompt_eval_count": 3, "eval_count": 2}).encode()

    monkeypatch.setattr(motor_ollama.asyncio, "sleep", sleep)
    fabricar_peticion(monkeypatch, resultado)
    client = motor_ollama.ClienteOllama()
    result = asyncio.run(client.create(model="test", messages=[]))
    assert result.content[0].text == "done" and result.usage.input_tokens == 3
    assert sleeps == [expected] and len(pedidos) == 2 and client.reintentos_429 == 1


def test_nonretryable_http_error(monkeypatch):
    fabricar_peticion(monkeypatch, lambda: (400, None, b"invalid model"))
    with pytest.raises(RuntimeError, match="invalid model"):
        asyncio.run(motor_ollama.ClienteOllama().create(model="test", messages=[]))


# --- S2: cancelar la petición cierra el socket de verdad ---------------------------------------------


@pytest.mark.skipif(
    sys.platform == "win32",
    reason=(
        "cancelar cierra el socket y despierta al hilo bloqueado con shutdown(SHUT_RDWR), que es el "
        "mecanismo documentado en `_PeticionHTTP.cerrar` para Linux: en Windows el hilo no despierta y la "
        "espera acotada tarda sus 5 s"
    ),
)
def test_cancel_closes_socket_and_returns_promptly():
    oyente = socket.socket()
    oyente.bind(("127.0.0.1", 0))
    oyente.listen(1)
    conexiones, cierres = [], []

    def aceptar():
        conexion, _ = oyente.accept()
        conexiones.append(conexion)
        conexion.settimeout(5)
        pedidos = b""
        while b"api/chat" not in pedidos:
            pedidos += conexion.recv(65536)  # el pedido completo del cliente
        try:
            while conexion.recv(65536):
                pass  # cualquier resto del pedido antes del cierre
            cierres.append(True)  # EOF: el cliente cerró el socket al cancelar
        except socket.timeout:
            cierres.append(False)

    threading.Thread(target=aceptar, daemon=True).start()
    client = motor_ollama.ClienteOllama(host=f"http://127.0.0.1:{oyente.getsockname()[1]}", timeout=120)

    async def escena():
        tarea = asyncio.ensure_future(client.create(model="test", messages=[{"role": "user", "content": "x"}]))
        await asyncio.sleep(0.3)
        reloj = asyncio.get_running_loop().time
        antes = reloj()
        tarea.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarea
        return reloj() - antes

    transcurrido = asyncio.run(escena())
    oyente.close()
    assert conexiones and cierres == [True], "el socket quedó cerrado del lado del servidor"
    assert transcurrido < 2.0, "cancelación real: ni el timeout de 120 s ni esperas del executor"


# --- CLI: error de motor reanudable, cuota con código propio ------------------------------------------


def test_cli_failure_incremental_resume(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    seen = []

    class Client:
        messages = None
        reintentos_429 = 0

        def __init__(self):
            self.messages = self

        async def create(self, **kwargs):
            question = kwargs["messages"][0]["content"]
            seen.append(question)
            if question == "one":
                raise RuntimeError("HTTP 429 exhausted")
            if question == "two":
                partial = next(tmp_path.glob("*-comparar-*.jsonl"))
                rows = [json.loads(line) for line in partial.read_text().splitlines()]
                assert len(rows) == 1 and rows[0]["clase"] == "error_motor"
            return NS(
                content=[NS(type="text", text="RESPUESTA: yes")],
                stop_reason="end_turn",
                usage=NS(input_tokens=7, output_tokens=2),
            )

    monkeypatch.setattr(motor_ollama, "ClienteOllama", Client)
    args = ["--motor", "ollama", "--modelo", "test", "--brazo", "sin", "--salida", str(tmp_path)]
    assert comparar.main(args) == 0
    result_path = next(p for p in tmp_path.glob("*-comparar-*.json") if not p.name.endswith("-manifiesto.json"))
    partial = result_path.with_suffix(".jsonl")
    result = json.loads(result_path.read_text())
    assert [r["clase"] for r in result["filas"]] == ["error_motor", "correcta", "correcta"]
    assert "HTTP 429 exhausted" in result["filas"][0]["motivo"]
    assert "error_motor: 1" in capsys.readouterr().out
    lines = partial.read_text().splitlines()
    assert [json.loads(line) for line in lines] == result["filas"]
    # Simulate an interrupted run after two completed rows, then resume only the third.
    partial.write_text("\n".join(lines[:2]) + "\n")
    seen.clear()
    assert comparar.main(args + ["--reanudar", str(partial)]) == 0
    assert seen == ["three"]
    resumed = json.loads(result_path.read_text())
    assert resumed["filas"] == result["filas"]
    assert len(partial.read_text().splitlines()) == 3


def test_cli_quota_corta_con_codigo_distinto_y_luego_reanuda(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)

    class Agotado:
        messages = None
        reintentos_429 = 0

        def __init__(self):
            self.messages = self
            self.pedidos = 0

        async def create(self, **kwargs):
            self.pedidos += 1
            raise motor_ollama.LimiteUso("You've hit your usage limit. Try again at 22:16 UTC", "22:16 UTC")

    agotado = Agotado()
    monkeypatch.setattr(motor_ollama, "ClienteOllama", lambda: agotado)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 3
    assert agotado.pedidos == 1  # una sola llamada: sin reintento y sin seguir con las otras preguntas
    result_path = resultado_de(tmp_path)
    corpus = json.loads(result_path.read_text())
    assert corpus["cortado_por_limite_uso"] is True
    assert corpus["limite_uso"]["reinicio"] == "22:16 UTC" and "usage limit" in corpus["limite_uso"]["motivo"]
    (fila,) = corpus["filas"]
    assert fila["clase"] == "error_motor" and fila["limite_uso"] is True
    assert fila["limite_reinicio"] == "22:16 UTC" and "usage limit" in fila["motivo"]
    salida = capsys.readouterr()
    assert "CORTADO por límite de uso (ollama)" in salida.err and "Reinicio: 22:16 UTC" in salida.err
    assert "--reanudar" in salida.err
    # Después del reinicio del proveedor, la corrida es reanudable con un cliente sano.
    cliente = cliente_ok(monkeypatch)
    parcial = result_path.with_suffix(".jsonl")
    assert comparar.main([*args, "--reanudar", str(parcial)]) == 0
    assert cliente.seen == ["two", "three"]  # one quedó guardado con su error; el resto corre luego
    reanudado = json.loads(result_path.read_text())
    assert [r["clase"] for r in reanudado["filas"]] == ["error_motor", "correcta", "correcta"]
    assert len(parcial.read_text().splitlines()) == 3


# --- S4: prefijo válido y cola dañada -----------------------------------------------------------------


def test_cli_resume_recovers_valid_prefix_with_damaged_tail(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    result_path = resultado_de(tmp_path)
    parcial = result_path.with_suffix(".jsonl")
    lineas = parcial.read_text().splitlines()
    truncada = lineas[2][:60]
    parcial.write_text("\n".join([*lineas[:2], truncada]) + "\n")
    cliente = cliente_ok(monkeypatch)
    assert comparar.main([*args, "--reanudar", str(parcial)]) == 0
    aviso = capsys.readouterr().err
    assert "truncada" in aviso and "2 filas válidas" in aviso
    corpus = json.loads(result_path.read_text())
    assert corpus["cola_danada"]["lineas"] == truncada
    cola = Path(corpus["cola_danada"]["archivo"])
    assert cola.is_file() and cola.read_text(encoding="utf-8") == truncada
    assert cliente.seen == ["three"]  # solo la fila dañada se volvió a correr
    assert len(parcial.read_text().splitlines()) == 3


def test_cli_resume_rejects_interior_corruption(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    parcial = resultado_de(tmp_path).with_suffix(".jsonl")
    lineas = parcial.read_text().splitlines()
    parcial.write_text("\n".join([lineas[0], lineas[1][:30], lineas[2]]) + "\n")
    with pytest.raises(SystemExit) as error:
        comparar.main([*args, "--reanudar", str(parcial)])
    assert error.value.code == 2
    assert "línea 2" in capsys.readouterr().err


def test_cli_resume_rejects_incompatible_rows(monkeypatch, tmp_path):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    parcial = resultado_de(tmp_path).with_suffix(".jsonl")
    filas = [json.loads(line) for line in parcial.read_text().splitlines()]
    filas[0]["modelo"] = "otro"
    parcial.write_text("\n".join(json.dumps(f) for f in filas) + "\n")
    with pytest.raises(SystemExit) as error:
        comparar.main([*args, "--reanudar", str(parcial)])
    assert error.value.code == 2


# --- L5: el manifiesto separa experimentos -----------------------------------------------------------


def test_cli_resume_refuses_changed_experiment(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    parcial = resultado_de(tmp_path).with_suffix(".jsonl")
    with pytest.raises(SystemExit) as error:
        comparar.main([*args, "--reanudar", str(parcial), "--esfuerzo", "high"])
    assert error.value.code == 2
    salida = capsys.readouterr().err
    assert "experimento incompatible" in salida and "corrida nueva" in salida


def test_cli_resume_refuses_missing_manifest(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    parcial = resultado_de(tmp_path).with_suffix(".jsonl")
    for mani in tmp_path.glob("*-manifiesto.json"):
        mani.unlink()
    with pytest.raises(SystemExit) as error:
        comparar.main([*args, "--reanudar", str(parcial)])
    assert error.value.code == 2
    assert "no tiene manifiesto" in capsys.readouterr().err


def test_cli_resume_refuses_changed_arm_definition(monkeypatch, tmp_path, capsys):
    banco_comun(monkeypatch, tmp_path)
    cliente_ok(monkeypatch)
    args = [*ARGS, str(tmp_path)]
    assert comparar.main(args) == 0
    parcial = resultado_de(tmp_path).with_suffix(".jsonl")
    brazos_cambiados = tmp_path / "brazos-cambiados.json"
    brazos_cambiados.write_text(
        json.dumps({"brazos": [{"id": "sin", "tipo": "sin", "paneles": ["uruguay"], "marca": "otra"}]})
    )
    with pytest.raises(SystemExit) as error:
        comparar.main([*args, "--brazos-archivo", str(brazos_cambiados), "--reanudar", str(parcial)])
    assert error.value.code == 2
    assert "hashes.brazos" in capsys.readouterr().err
