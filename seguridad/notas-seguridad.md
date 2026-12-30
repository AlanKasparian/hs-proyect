# Contexto de seguridad del home server (revisado 2026-12-06)

## Exposicion (quien puede llegar a cada servicio)
- Solo Tailscale (solo el administrador): Dockge, Grafana, Homepage, Vaultwarden (via tailscale serve 443).
- LAN + Tailscale: Immich (2283) y Jellyfin (8096). Los familiares, por politica Tailscale, solo llegan a esos dos puertos.
- LAN + Tailscale: Samba (445). La politica Tailscale no permite 445 a los familiares.
- Sin puertos publicados (solo red interna de Docker): Prometheus, Loki, Alloy, cAdvisor, node-exporter, docker-proxy, Postgres y Valkey de Immich.

## Endurecimiento aplicado
- no-new-privileges en todos los stacks. cap_drop ALL en monitorizacion (cAdvisor solo SYSLOG y DAC_OVERRIDE, ya sin privileged), Homepage, Vaultwarden y Jellyfin.
- Alloy no monta docker.sock: usa docker-socket-proxy (solo lectura, POST bloqueado).
- Dockge monta docker.sock con escritura por diseno; imagen louislam/dockge:1 estancada, candidata a sustituir.

## Hallazgos CRITICAL aceptados (siguen apareciendo; revisar 2027-01-06)
- anyio CVE-2026-63374 y certifi CVE-2026-144304 en immich-machine-learning: dependencias de la imagen oficial de Immich, sin parche aun. Contenedor sin puertos publicados.
- libopenexr-3-1-30 CVE-2026-42216 y CVE-2026-42217 en immich-server: solo aplican a archivos EXR, poco habituales en fotos de movil. Esperar actualizacion de Immich.
- Los CVE de MariaDB en Vaultwarden estan en trivy-ignore.yaml (la imagen solo trae librerias cliente, usa SQLite).

## Notas
- Imagenes con tag latest se actualizan a mano con docker compose pull. Immich esta fijado a version; actualizar leyendo sus notas de version y haciendo antes un volcado de la base de datos.
- Backups reales (3-2-1) pendientes de comprar discos; el volcado de Immich en ~/backups esta en el mismo disco que la base de datos.

## Pendientes conocidos (no aceptados, esperan accion)
- immich-postgres (20 CRITICAL, perl/openssl/gnutls/Go stdlib): imagen base Debian con parches atrasados, fijada por digest. Accion: comparar el digest del compose con el del compose oficial de la version de Immich en uso. No exponer ni modificar antes de tener backup real.
- dockge:1 (20 CRITICAL, paquetes de Node y Debian): imagen estancada. Accion: sustituir por otro gestor de stacks. Mitigacion: solo accesible por Tailscale (administrador).
- cadvisor 0.55.1 (4 CRITICAL: grpc, openssl, Go stdlib): sin puertos publicados. Accion: probar el tag 0.56.2 en ghcr.io cuando exista; el registro oficial iba retrasado respecto a GitHub.
- samba (brotli-libs): esperando imagen reconstruida del autor. Accion: docker compose pull periodicamente.

## Samba: share de fotos (2026-12-12)
- Share Fotos (solo lectura): /mnt/fotos/library montado con :ro en el contenedor y read only = yes en smb.conf. Solo el usuario alan.
- Expone las fotos de todos los usuarios de Immich a quien tenga esa contrasena en la LAN o por Tailscale (solo administrador).
- smb.conf propio en /opt/stacks/samba/smb.conf (copia de la configuracion generada + share Fotos).
