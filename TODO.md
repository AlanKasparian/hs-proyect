# TODO: proyectos presentes y futuros

Última revisión: 2027-01-01. Sustituye como lista viva a `~/PENDIENTES.md` (12-dic).

**Cómo se usa:** nada tiene fecha límite. Cada proyecto está en "Lo próximo", "En investigación" o "To do".
Al terminar algo se marca `[x]` en el mismo momento. El detalle vive en los documentos de cada proyecto.

## Lo próximo: RAID (bahía y discos llegan el 9-ene-2027)
- [x] Discos actuales (`lsblk`, 30-dic):
  - `sda` 1,8T Seagate Expansion, USB, ext4, `/mnt/fotos` (Immich), 14 % usado
  - `sdb` 1,8T Toshiba MQ03UBB200, USB, **NTFS**, `/mnt/media` (anime), 94 % usado
  - `nvme0n1` 238,5G Samsung, sistema en `p5` (ext4); `p3` y `p4` son NTFS
- [x] Discos pedidos: 2 x 4 TB (RAID 1 = 4 TB útiles). El anime se queda en la Toshiba
- [x] Bahía: ORICO 9858RU3 (5 bahías, USB 3.0 5 Gbps, RAID por hardware y modo CLEAR)
- [x] Discos: 2 x Seagate IronWolf 4 TB (ST4000VNZ06), 3,5", gama NAS
- [ ] Al llegar: modo CLEAR (un disco por unidad), comprobar SMART y una copia larga sin cortes
- [ ] Antes: inventariar puertos SATA y alimentación libres
- [x] Decidido: al RAID va Immich; el Seagate Expansion queda libre para otros proyectos
- [ ] Antes: decidir cómo se migra Immich (fotos y base de datos)
- [ ] Instalar bahía y discos, comprobar su estado (SMART)
- [ ] Montar RAID 1
- [ ] Después: backups 3-2-1 (Immich y su base, Craftoria, secretaria, Vaultwarden, configuración). RAID no es copia de seguridad.
- [ ] Después: liberar `/mnt/media` (94 %)

## En investigación

### Worst Seller (libros infantiles en Amazon KDP)
Especificación: `hs-proyect/worst-seller/README.md`. Sustituye a Escaparate.
- [x] Investigado lo legal, los costes y las herramientas de cuentos y pasatiempos (1-ene)
- [x] Primer libro: sudokus y sopas de letras generados por software, sin IA (Alan, 1-ene)
- [x] Algoritmos investigados; propuesta: programa propio (1-ene)
- [x] Generador de sudokus y sopas en `worst-seller/pasatiempos/`: terminado en 6 rondas, 43 pruebas (1-ene; la última la probó Claude, sin probador nuevo)
- [ ] Alan: elegir título, autor, cantidad y niveles del primer libro de sudokus; después, portada y prueba impresa
- [ ] Antes de la primera sopa: Alan revisa `prohibidas/propias-es.txt`, y unas 90 listas de 12 palabras por idioma (sin IA con el plan Pro)
- [ ] Demanda: Alan mira los más vendidos de Amazon
- [ ] Antes de publicar: preguntar a KDP por la dirección (GPSR) y mirar la marca "Sudoku" en TMview
- [ ] Hacer a mano el primer libro
- [ ] Preguntar al gestor las obligaciones antes de la primera venta
- [x] Verificado en KDP (30-dic): 2 títulos nuevos por formato y semana; lo generado con IA se declara
- [ ] Después: especificar y programar el bot (canal propio en Slack)

### Videos con IA (Instagram y TikTok, 16-35) — aparcado
Negocio aparte, sin relación con los libros. Se retoma cuando Worst Seller tenga 10 libros publicados.
- [ ] Decidir cómo cobra (30-dic, sin verificar: TikTok Creator Rewards no incluye España)
- [ ] Comprobar cómo publicar solo (apps de TikTok sin auditar solo publican en privado)

### Escaparate (vídeos para negocios locales) — descartado el 30-dic
Exigía visitas y venta en persona. `~/escaparate.md` se conserva como referencia.

### Secretaria IA
Plan: `hs-proyect/secretaria/docs/`. Fase 1 en curso. Primera versión: calendario, recordatorios y tareas.
- [x] Claude: plan A descartado, plan B con clave de API (28-dic)
- [ ] Pendientes 12-16 y 18-22 de `06-pendientes.md`
- [ ] T3 (RAM) y T7 (memoria externa: comparar Hindsight y `claude-mem`)
- [ ] Elegir calendario
- [ ] Fases 1 a 7 (`05-fases.md`)

## En curso: todo como código (EaC)
Regla en `AI-skills/CLAUDE-global.md`. `tools/instalar.sh` deja una máquina nueva igual que esta.
- [x] Trivy, cron y configuración de Claude en el repo: `tools/trivy.sh` y `tools/instalar.sh` (30-dic, 3 rondas; escaneo real correcto)
- [ ] Comprobar que el cron del domingo 3-ene funciona y después borrar `~/antes-eac/` (scripts y crontab anteriores)
- [ ] Fijar versión de los contenedores que usan `:latest` (13 en marcha el 30-dic)
- [ ] Montajes de `/etc/fstab` (cambiarán con el RAID)
- [ ] Paquetes instalados con apt y ajustes del sistema (candidato: Ansible)
- [ ] Política de acceso (ACL) de Tailscale, paneles de Grafana y configuración de AdGuard
- [ ] Pruebas automáticas de `panel` y `anime`
- [ ] CI/CD: elegir plataforma. Primero comprobar (compose, secretos, pruebas, wiki); desplegar solo, después. Relacionado: Forgejo → k3s → Argo CD

## En curso: herramientas de Claude
- [x] SkillSpector: `tools/revisar-skill.sh`, en Docker sin red ni IA; 186 y 57 pruebas correctas (1-ene)
- [x] Comando `claude` en la terminal: `tools/claude`, enlazado con `tools/instalar.sh enlaces` (1-ene)
- [ ] `tools/revisar-skill.sh`: si se mata el script, el contenedor sigue hasta 10 min; que lo pare al salir
- [ ] Renovar el login de Claude antes del 29-ene-2027, 04:12 (renovado el 1-ene)
- [x] `claude-mem` descartado para Claude Code (1-ene): usa el token de la suscripción y Anthropic no parece permitirlo. Seguimos con la memoria propia, la wiki y este archivo
- [x] Regla global: las tareas las hacen siempre subagentes (1-ene)
- [x] Skill `ponytail` en `desarrollador`, que escribe todo el código; comprobado en sesión nueva (1-ene)
- [x] Las fuentes de la wiki llevan la fecha en que la web actualizó la página (1-ene)
- [ ] Buscar otra fuente para los precios de GPU por horas (la anterior ya no está en línea)
- [x] Skill `rondas` con `desarrollador` y `probador` (30-dic, estrenada con `trivy.sh` e `instalar.sh`)
- [x] `investigador`: lee páginas con WebFetch y navegador, probado en sesión nueva (30-dic). Los chats abiertos antes de registrar el MCP no tienen navegador
- [x] Contenedores del MCP `navegador` encendidos: es normal, hay uno por cada chat abierto y se borran al cerrarlo (30-dic)
- [x] Wiki con índice, `tools/wiki.py` y regla global (30-dic)
- [x] Plugin duplicado `minecraft-server-stack` quitado en claude.ai (30-dic, según Alan). Falta ver que desaparece la copia local al abrir otra sesión
- [x] Activar `home-server-stack` y `minecraft-server-stack` (enlaces en `~/.claude/skills/`)
- [x] MCP de Grafana en solo lectura (30-dic; falta fijar la versión de la imagen)
- [ ] Immich: de momento se usa la clave de `import-seagate` (permisos `all`, admin). Cambiarla por una de solo lectura tras la migración
- [x] Toshiba: comparación por SHA-1 hecha (resultado abajo)
- [x] Skill `seguridad` (adaptada de txRandria, CC BY 4.0) y `tools/exposicion.sh`
- [ ] Seguridad: `immich-postgres` dio SCAN ERROR el 13, 20 y 27-dic. El 30-dic a mano escaneó bien (20 CRITICAL, los ya conocidos). Causa sin saber: si se repite, el motivo estará en `~/reportes/errores-FECHA.txt`
- [ ] Skills de terceros `grill-me` y Trail of Bits (`semgrep`, `codeql`, `sarif-parsing`): copiadas (`AI-skills/TERCEROS.md`), faltan probar e instalar Semgrep
- [ ] Skill `almacenamiento` propia (no encontré ninguna de RAID, SMART o Immich)
- [x] Skill `investigacion` activa
- [x] MCP `navegador` (`stacks/navegador`, bajo demanda), probado por Alan en sesión nueva
- [x] Regla global de investigación (`AI-skills/CLAUDE-global.md`)
- [x] `tools/estado.sh`, skill `anotar`, filtro de secretos (gitleaks) y confirmación de `git push` (30-dic; el push pide confirmación, según Alan)
- [x] Subagente `investigador` (haiku, `subagentes/`), probado en sesión nueva (30-dic)
- [x] Toshiba comparada con Immich (30-dic, solo la biblioteca de Alan). Detalle: `~/reportes/toshiba-vs-immich-2026-12-30.json`
  - `fotos`, `pen plateado` y `fotos comunion juli` (raíz y `seagate/`): todas sus fotos y vídeos están en Immich
  - **`seagate/Celu Brenda`: 6.076 archivos (49,5 GB) NO están en la biblioteca de Alan. No borrar**
- [ ] Toshiba: decidir si `Celu Brenda` se importa al usuario de Brenda
- [ ] Toshiba: borrar copias solo cuando Immich tenga RAID y copia de seguridad; antes revisar lo que no sea foto o vídeo

## En curso: aspecto de las páginas (aprobado por Alan, 1-ene)
Solo cambia el aspecto, no el funcionamiento. Sin descargar nada de internet al abrirlas.
- [x] Skill `frontend-design` (Anthropic), escaneada, leída e instalada con ajustes propios (1-ene)
- [x] Homepage: propuesta A aplicada, imagen fijada en v2.9.1; copia en `~/backups/2027-01-01_2018-homepage` (1-ene)
- [x] Homepage: versión para pantallas anchas aplicada (3 columnas desde 1280 px; el móvil no cambia); copia en `~/backups/2027-01-01_2032-homepage-ancho` (1-ene)
- [x] Homepage: Alan da el visto bueno a la versión ancha (1-ene)
- [x] Homepage: borrada `stacks/homepage/propuestas/`; copia, con la propuesta B, en `~/backups/2027-01-01_2304-homepage-propuestas` (1-ene)
- [x] Regla global: copia antes de cualquier cambio (1-ene)
- [x] Colores, letra y botones comunes, sacados de la propuesta elegida (1-ene)
- [x] Panel de servidores: rediseño aplicado; copia en `~/backups/2027-01-01_2049-panel-anime` e imagen `panel-panel:antes-rediseno` (1-ene)
- [x] Descargas de anime: rediseño aplicado; misma copia e imagen `anime-anime:antes-rediseno` (1-ene)
- [ ] Anime: `log_message` de `app.py` falla (TypeError en el registro) si llega un método no admitido, como HEAD; no afecta a la página y es anterior al rediseño (visto 1-ene)

## To do: mantenimiento (tareas cortas)

### Seguridad
- [ ] Revisar los CRITICAL aceptados
- [ ] Sustituir `dockge:1` (imagen estancada, 20 CRITICAL)
- [ ] cAdvisor 0.55.1 → 0.56.2
- [ ] Comparar el digest de `immich-postgres` con el del compose oficial
- [ ] `docker compose pull` y recrear Samba
- [ ] Completar `trivy-ignore.yaml` con motivo y caducidad
- [ ] Anotar el `sed` de Postgres en `seguridad/notas-seguridad.md`
- [ ] Prueba del proxy de acciones: `POST /containers/create` debe dar 403
- [ ] Alerta en Grafana si AdGuard cae
- [ ] Vaultwarden: probar la app móvil

### Juegos y panel
- [ ] Skill `minecraft-server-stack`: añadir los dos proxies y la prueba del 403
- [ ] Panel: comprobar apagar, encender, reiniciar y la lista de jugadores
- [ ] Craftoria 2 para amigos: compartir nodo, `docs/guia-amigos.md`, probar juego y voz

### Familia, Immich y AdGuard
- [ ] Comprobar la migración de plantillas y el informe de integridad de Immich
- [ ] Carpetas UUID y archivos sin rastrear (aparcado)
- [ ] Probar la política de Tailscale y AdGuard en móviles de la familia

### Limpieza
- [ ] Revisar y borrar `~/secretaria.tar.gz`

## To do: futuros
- [ ] Project Zomboid (medir RAM junto a Craftoria)
- [ ] Cifrar secretos con SOPS + age
- [ ] Forgejo → k3s → Argo CD (aprendizaje)
- [ ] Escáner de CVEs con informes de IA (posible tarea de la secretaria)
- [ ] Panel: botón de copia del mundo (después del RAID) e historial persistente
- [ ] Steam Link · temas de Jellyfin · personalizar Homepage
- [ ] Canal sobre el servidor casero
- [ ] Rack con GPU (cuando los proyectos den ingresos)

## Bloqueado por hardware
- [ ] RAM a 32 GB (para servidores de 8-12 GB)
  - 2026-12-30: EliteDesk 800 G5 SFF con 1×16 GB (DIMM1, SK hynix HMA82GU6DJR8N-XN, a 2667 MT/s) y 3 ranuras libres. Basta 1 módulo DDR4 UDIMM non-ECC 1,2 V de 16 GB, en el otro canal (DIMM3). Candidato: Goodram GR3200D464L22/16G, 76,16 € + 15 € envío (amazon.es, B09979ZLN7). Sin comprar.

## Hecho
- [x] Panel v3 y memoria de Craftoria 2 en Git, subidos a `origin/main`
- [x] Skill `minecraft-server-stack`, `secretaria/` y todos los stacks en el repo
- [x] Restos `.bak` y `panel.tar.gz` borrados
- [x] Panel y AdGuard en Homepage
- [x] Informes de Trivy generándose (6, 13, 20 y 27-dic)
- [x] Firmware sin actualizaciones pendientes
- [x] Stack `whoami` ya no está
- [x] Regla de Tailscale para los amigos (12-dic)
