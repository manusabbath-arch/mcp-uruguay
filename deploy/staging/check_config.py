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
app, proxy = (config["services"][name] for name in ("app", "proxy"))
assert app["network_mode"] == "service:proxy"
assert app["environment"]["MCP_URUGUAY_HTTP_HOST"] == "127.0.0.1"
assert app["environment"]["MCP_URUGUAY_HTTP_PAQUETE"] == "general"
assert app["environment"]["MCP_URUGUAY_CACHE"] == "/var/cache/mcp-uruguay"
assert config["networks"]["offline"]["internal"] is True
for service in (app, proxy):
    assert not service.get("ports")
    assert service["pull_policy"] == "never"
    assert service["user"] == "10001:10001"
    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in service["security_opt"]
    assert int(service["mem_limit"]) > 0 and float(service["cpus"]) > 0 and int(service["pids_limit"]) > 0
    assert service["logging"]["options"]["max-size"]
    assert not any(v["target"] == "/var/run/docker.sock" for v in service.get("volumes", []))
assert next(v for v in app["volumes"] if v["target"] == "/var/cache/mcp-uruguay")["type"] == "volume"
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
    assert directive in source, directive
print("Staging static checks passed")
