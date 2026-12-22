"""Check the staging configuration without a daemon or real images."""

import json
import os
import pathlib
import shutil
import subprocess

staging = pathlib.Path(__file__).resolve().parent
compose = ["docker-compose"] if shutil.which("docker-compose") else ["docker", "compose"]
env = os.environ | {
    "PILOT_APP_IMAGE": "mcp-uruguay-pilot:local-test",
    "PILOT_PROXY_IMAGE": "nginx-pilot:local-test",
}
config = json.loads(
    subprocess.check_output(
        [*compose, "-p", "mcp-uy-check", "-f", str(staging / "compose.yml"), "config", "--format", "json"],
        env=env,
        text=True,
    )
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Staging static checks failed: {message}")


app, proxy = (config["services"][name] for name in ("app", "proxy"))
require(app["network_mode"] == "service:proxy", "app must share the proxy network namespace")
require(app["environment"]["MCP_URUGUAY_HTTP_HOST"] == "127.0.0.1", "app must bind to loopback")
require(app["environment"]["MCP_URUGUAY_HTTP_PAQUETE"] == "general", "expected general profile")
require(app["environment"]["MCP_URUGUAY_CACHE"] == "/var/cache/mcp-uruguay", "unexpected cache path")
require(config["networks"]["offline"]["internal"] is True, "offline network must be internal")
for name, service in (("app", app), ("proxy", proxy)):
    require(not service.get("ports"), f"{name} must not publish ports")
    require(service["pull_policy"] == "never", f"{name} must not pull images")
    require(service["user"] == "10001:10001", f"{name} must be non-root")
    require(service["read_only"] is True, f"{name} root filesystem must be read-only")
    require(service["cap_drop"] == ["ALL"], f"{name} must drop all capabilities")
    require("no-new-privileges:true" in service["security_opt"], f"{name} must reject privilege escalation")
    require(
        int(service["mem_limit"]) > 0 and float(service["cpus"]) > 0 and int(service["pids_limit"]) > 0,
        f"{name} resource limits are missing",
    )
    require(bool(service["logging"]["options"]["max-size"]), f"{name} log rotation is missing")
    require(
        not any(v["target"] == "/var/run/docker.sock" for v in service.get("volumes", [])),
        f"{name} must not mount the Docker socket",
    )
require(
    any(v["target"] == "/var/cache/mcp-uruguay" and v["type"] == "volume" for v in app["volumes"]),
    "cache must use a persistent volume",
)
source = (staging / "nginx.conf").read_text()
for directive in (
    "listen 127.0.0.1:8080;",
    "proxy_pass http://127.0.0.1:8420;",
    "proxy_set_header Host $http_host;",
    "proxy_set_header X-Forwarded-For $remote_addr;",
    'proxy_set_header Forwarded "";',
    "proxy_buffering off;",
    "client_max_body_size 256k;",
):
    require(directive in source, f"missing proxy directive: {directive}")
print("Staging static checks passed")
