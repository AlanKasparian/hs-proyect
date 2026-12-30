#!/usr/bin/env bash
# Solo lectura. Lista los puertos TCP que escuchan fuera de loopback: alcance, direccion y contenedor.
# Es lo declarado en el host; la exposicion real se mide desde otro equipo.
set -euo pipefail
pub=$(docker ps --format '{{.Names}} {{.Ports}}')
ss -ltnH | awk '{print $4}' | sort -u | while read -r s; do
  dir=${s%:*}; puerto=${s##*:}
  case $dir in
    127.*|'[::1]') continue ;;
    0.0.0.0|'[::]'|'*') alcance=TODAS ;;
    100.*|'[fd7a:'*) alcance=tailscale ;;
    192.168.*) alcance=LAN ;;
    *) alcance=otra ;;
  esac
  quien=$(awk -v m="$dir:$puerto->" 'index($0,m){print $1}' <<<"$pub" | paste -sd, -)
  printf '%-10s %-6s %-45s %s\n' "$alcance" "$puerto" "$dir" "${quien:--}"
done | sort -k1,1 -k2,2n
