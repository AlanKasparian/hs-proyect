#!/usr/bin/env bash
# Solo lectura. Resumen del servidor en una pantalla.
set -uo pipefail
t(){ printf '\n== %s\n' "$*"; }
t "Sistema $(date '+%F %H:%M')"; uptime -p; free -h | awk 'NR<=3'
t "Discos"; df -h / /mnt/media /mnt/fotos 2>&1 | awk '{print $6, $2, "usado="$5, "libre="$4}'
t "Contenedores: $(docker ps -q | wc -l) encendidos. Parados o con problemas:"
docker ps -a --format '{{.Names}}|{{.Status}}' | grep -Ev '\|Up [^(]*($|\(healthy\))' || echo "ninguno"
t "Puertos visibles en LAN o en todas las interfaces"
"$(dirname "$(readlink -f "$0")")/exposicion.sh" | grep -E '^(LAN|TODAS|otra)' || echo "ninguno"
t "Ultimo informe de Trivy"
r=$(ls -1 "$HOME"/reportes/resumen-*.txt 2>/dev/null | tail -1)
if [ -n "$r" ]; then echo "$r"; grep -E 'CRITICAL=[1-9]|ERROR$' "$r" || echo "sin criticos ni errores"; else echo "no hay informes"; fi
t "Excepciones de Trivy y su caducidad"; grep -E 'id:|expired_at:' "$HOME/seguridad/trivy-ignore.yaml" | paste - - | awk '{print $3, $5}'
t "Repo hs-proyect"; git -C "$HOME/hs-proyect" status -sb
