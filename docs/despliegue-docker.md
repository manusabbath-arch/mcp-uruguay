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
a la reconstrucción; para precalentar lo que usan las herramientas del modo remoto:
`docker compose -f deploy/compose.yaml run --rm servidor mcp-uruguay --precalentar-piloto`
(`--precalentar` a secas baja los datos de todas las herramientas, aunque en remoto se publica solo el
subconjunto del piloto: ver [Qué publica el modo remoto](#qué-publica-el-modo-remoto)).

## Publicarlo como servidor público

Lista para pasar de "corre en mi máquina" a una URL que cualquiera pueda usar. Los pasos 1 a 5 son
reversibles (apagar con `docker compose -f deploy/compose.yaml down`); el 6 deja la URL en el registro de MCP.

1. **DNS:** un registro A (y AAAA si la máquina tiene IPv6) del dominio elegido, por ejemplo
   `mcp.<tu-dominio>`, apuntando a la IP del VPS. Comprobar con `dig +short mcp.<tu-dominio>`.
2. **Firewall:** abrir 80 y 443 (con `ufw`: `ufw allow 80,443/tcp`). El 8420 queda cerrado.
3. **Levantar:** los pasos de arriba, con `DOMINIO` en `deploy/.env`. Caddy pide el certificado la
   primera vez que arranca; `docker compose -f deploy/compose.yaml logs caddy` muestra si lo consiguió.
4. **Precalentar:** `docker compose -f deploy/compose.yaml run --rm servidor mcp-uruguay --precalentar-piloto`,
   así el primer usuario no espera la descarga.
5. **Probar desde afuera**, desde otra máquina:

   ```bash
   curl -s https://mcp.<tu-dominio>/health                     # {"estado":"ok"}
   uv run --with mcp python scripts/sonda_remota.py https://mcp.<tu-dominio>/mcp   # {"estado": "ok", ...}
   ```

6. **Anunciarlo:** poner `https://mcp.<tu-dominio>/mcp` en `remotes` de `server.json` y publicar una versión;
   el registro de MCP la ofrece desde entonces. `publicar.yml` y `scripts/publicar.sh` se niegan a publicar
   una URL de ejemplo en `.invalid`. Para que la URL deje de figurar hay que publicar otra versión sin ella.

### Variante con nginx y certbot (la instancia pública)

`https://mcp.cuantocuestauruguay.com/mcp` no usa este compose: en ese VPS el puerto 80 ya lo tiene nginx con
otro sitio, así que el proceso corre como servicio de systemd (`mcp-uruguay --remoto` en 127.0.0.1:8420) y
nginx hace de proxy con un certificado de certbot (`certbot --nginx -d <dominio> --redirect`):

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name mcp.<tu-dominio>;
    location / {
        proxy_pass http://127.0.0.1:8420;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;
        proxy_read_timeout 120s;
    }
}
```

El dominio va igual en `MCP_URUGUAY_HTTP_HOSTS_EXTRA` del servicio. Si la zona está en Cloudflare, el
registro tiene que ser **solo DNS** (nube gris): con el proxy de Cloudflare y Bot Fight Mode prendido, los
clientes MCP reciben el desafío «Just a moment...» (HTTP 403) y nunca llegan al servidor, y en el plan
gratuito Bot Fight Mode no se puede exceptuar por subdominio.

### Cómo se conecta un cliente

- **Claude Code:** `claude mcp add --transport http uruguay https://mcp.<tu-dominio>/mcp`
- **Claude (web y escritorio):** agregar un conector personalizado con esa misma URL.
- **Otros clientes:** cualquier cliente con transporte Streamable HTTP, con la URL que termina en `/mcp`.

No hace falta cuenta ni clave: el servidor no tiene autenticación porque solo sirve datos públicos de
lectura. Lo que sí tiene es el límite por IP (30 pedidos por minuto) y como mucho dos llamadas a la vez.

### Qué publica el modo remoto

Las del piloto (`_HERRAMIENTAS_PILOTO` en `servidor.py`; la lista está en [remoto.md](remoto.md)): agua y
agro, catálogo, cálculos locales, ajuste de alquiler y el kit del contador. Las que leen datos del BCU no
están en el modo remoto (#134): se usan solo en la instalación local. Combustibles, compras del
Estado, Parlamento y el resto siguen disponibles solo instalando el paquete. Sumar herramientas al
modo remoto es un cambio de código aparte: cada una agrega descargas que el VPS hace en nombre de
todos los clientes.

### ¿VPS o Railway?

Este compose está pensado para un VPS propio y conviene quedarse ahí:

- El limitador solo confía en `X-Forwarded-For` si el pedido llega desde 127.0.0.1 (punto siguiente).
  En Railway el proxy de la plataforma llega desde otra IP: todos los clientes compartirían una sola
  cubeta de 30 pedidos por minuto, y arreglarlo exige cambiar `remoto.py` para confiar en ese proxy.
- Railway entrega el puerto en `$PORT` y espera que el proceso escuche en `0.0.0.0`; habría que pasar
  `MCP_URUGUAY_HTTP_HOST=0.0.0.0`, el dominio de Railway en `MCP_URUGUAY_HTTP_HOSTS_EXTRA` y montar un
  volumen en `/cache` para no perder la caché en cada despliegue.

Railway sirve si no hay VPS, pero no sin ese cambio en el limitador.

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
