# Despliegue con Docker en un VPS

Receta para correr `mcp-uruguay --remoto` en una máquina propia, detrás de Caddy con TLS automático.
Complementa la sección "Servidor remoto (HTTP)" del README y las decisiones de
[`2026-11-18-plan-http.md`](2026-11-18-plan-http.md); no cambia código del servidor.

## Requisitos

- Una máquina Linux con Docker y el plugin `docker compose`.
- Un dominio cuyo registro A/AAAA apunte a esa máquina, y los puertos 80 y 443 libres (Caddy los usa
  para pedir el certificado y para servir).

## Pasos

```bash
git clone https://github.com/manusabbath-arch/mcp-uruguay && cd mcp-uruguay
cp deploy/.env.ejemplo deploy/.env       # completar DOMINIO
docker compose -f deploy/compose.yaml up -d --build
docker compose -f deploy/compose.yaml ps # "servidor" tiene que figurar como healthy
```

El cliente MCP se configura contra `https://<DOMINIO>/mcp`.

Para actualizar: `git pull` y repetir `up -d --build`. La caché vive en el volumen `cache` y sobrevive
a la reconstrucción; para precalentarla: `docker compose -f deploy/compose.yaml run --rm servidor
mcp-uruguay --precalentar`.

## Por qué `network_mode: host`

Es la decisión que más fácil se rompe al "simplificar" el compose, así que va explicada:

1. El limitador lee `X-Forwarded-For` **solo** si el pedido llega desde loopback (`_es_local` en
   `src/mcp_uruguay/remoto.py`). Es lo que impide que un cliente invente su IP por encabezado.
2. Con la red bridge por defecto de Docker, los pedidos que Caddy reenvía llegan desde la IP de la
   bridge (por ejemplo `172.18.0.x`), no desde `127.0.0.1`. El servidor ignoraría `X-Forwarded-For`
   y **todos los clientes compartirían la cubeta de Caddy**: con el default de 30 por minuto, un solo
   cliente insistente deja sin servicio a los demás.
3. Publicar el puerto en `127.0.0.1:8420` del host no lo resuelve: el reenvío de Docker también
   entrega la conexión desde una IP de la bridge.
4. Escuchar en `0.0.0.0` dentro del contenedor para que la bridge llegue tampoco: además del punto 2,
   expone el proceso sin TLS en todas las interfaces si alguien publica el puerto sin el prefijo
   `127.0.0.1`.

Con la red del host, el servidor sigue escuchando en `127.0.0.1` como en el plan y Caddy es un proxy
local de verdad. Comprobado sin Docker (proceso en 127.0.0.1, `curl` con `Host` y `X-Forwarded-For`
como los manda Caddy): `Host` ajeno → 421; misma IP de origen pasada la ráfaga → 429; otra IP → 200.

## Otras notas

- **Host permitido:** Caddy conserva el `Host` original, por eso `DOMINIO` se pasa también a
  `MCP_URUGUAY_HTTP_HOSTS_EXTRA`. Si falta, todo responde 421.
- **Un solo proceso:** el limitador vive en memoria; no escalar a réplicas con este compose (ver el plan).
- **Usuario sin privilegios:** la imagen corre como `mcp` (uid 10001), dueño solo de `/cache`.
- **Firewall:** abrir 80 y 443; el 8420 no hace falta abrirlo, y no debería estarlo.
- **cloudflared en vez de Caddy:** funciona igual si `cloudflared` corre en la misma máquina (red del
  host) y apunta a `http://127.0.0.1:8420`; el `Host` público igual va en `MCP_URUGUAY_HTTP_HOSTS_EXTRA`.
