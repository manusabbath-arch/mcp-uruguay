#!/usr/bin/env bash
# Publica docs/vitrina.html en https://mcp.cuantocuestauruguay.com/
# No toca el proceso MCP (/mcp, /health) ni otros sitios del VPS.
# La imagen social necesita en nginx: location = /social-1280x640.png { root /var/www/vitrina; }
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${1:-$ROOT/docs/vitrina.html}"
IMG="$ROOT/docs/social-1280x640.png"
HOST="${VITRINA_SSH_HOST:-hetzner-polymarket}"
DEST="/var/www/vitrina/index.html"
DEST_IMG="/var/www/vitrina/social-1280x640.png"

test -f "$SRC" || { echo "no está $SRC" >&2; exit 1; }
python3 - "$SRC" <<'PY'
import sys
from pathlib import Path
t = Path(sys.argv[1]).read_text()
need = ("ticket-easy", 'id="tool-q"', 'role="tabpanel"', "Sin instalar", 'property="og:image"')
missing = [s for s in need if s not in t]
if missing:
    raise SystemExit(f"HTML incompleto: {missing}")
PY

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ssh -o BatchMode=yes "$HOST" "cp -a $DEST $DEST.bak.$STAMP"
scp -q "$SRC" "$HOST:$DEST"
if [ -f "$IMG" ]; then
  scp -q "$IMG" "$HOST:$DEST_IMG"
fi
ssh -o BatchMode=yes "$HOST" "test -s $DEST && echo publicado $DEST"

echo "comprobar: curl -fsS https://mcp.cuantocuestauruguay.com/ | grep -q ticket-easy"
echo "comprobar: curl -fsSI https://mcp.cuantocuestauruguay.com/social-1280x640.png | head -1"
echo "rollback:  ssh $HOST 'cp -a $DEST.bak.$STAMP $DEST'"
