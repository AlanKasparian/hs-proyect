---
name: seguridad
description: Revisa la seguridad del home server en solo lectura (informes de Trivy, puertos expuestos, excepciones aceptadas, endurecimiento de contenedores). Úsala al revisar vulnerabilidades o reportes, comprobar qué está expuesto, auditar un stack o decidir si un hallazgo se acepta.
---

# Seguridad del home server

Método adaptado de `server-security-audit`, de Tahina Fabien
(https://github.com/txRandria/skills), licencia CC BY 4.0. Traducido, resumido y ajustado.

## Regla principal
Auditar es observar. No cambies nada mientras recoges datos. Las correcciones van después,
una a una, con la aprobación de Alan, y Alan quiere ejecutarlas él para aprender.

## Dónde está cada cosa
- Escaneo semanal: `~/hs-proyect/tools/trivy.sh escanear` (cron, domingo 04:00 hora de Madrid). Solo
  HIGH/CRITICAL con parche.
- Informes: `~/reportes/resumen-FECHA.txt`, `vulns-FECHA.txt` y `errores-FECHA.txt` si algo falló.
  Solo se guardan los 2 últimos escaneos: lo que haga falta recordar va a las notas.
- Solo críticos, al momento: `~/hs-proyect/tools/trivy.sh criticos [patrón]`.
- Aceptados y contexto: `~/hs-proyect/seguridad/notas-seguridad.md` y `trivy-ignore.yaml` (con
  caducidad). Su historial está en Git.
- Puertos: `~/hs-proyect/tools/exposicion.sh`.

## Revisar un informe
1. Busca primero `ERROR` en el resumen. Una imagen que no se escaneó sale con 0 críticos.
2. Compara con el informe anterior: qué es nuevo, qué desapareció.
3. Descarta lo ya aceptado y avisa si la fecha de revisión o `expired_at` ha pasado.
4. Para cada crítico: ¿el componente se usa?, ¿quién llega al contenedor?, ¿hay imagen nueva?
5. Propón actualizar, sustituir o aceptar con motivo y caducidad.

## Comprobar exposición
- Lo publicado por Docker se salta ufw. La política declarada no prueba nada.
- Se mide desde fuera del servidor (PC en la LAN y equipo en Tailscale), y Alan lo ejecuta.
- Esperado: puertos en la IP de Tailscale; en la LAN solo Immich, Jellyfin y Samba.
  Cualquier otro caso se pregunta.

## Cómo informar
Por hallazgo: qué se observó (comando y salida), qué permite, qué hacer. Ordena por lo que
permite un acceso, no por la puntuación del CVE. Escribe "no encontré indicios con estos
métodos", no "está limpio". Etiqueta [Seguro], [Probable] o [Suposición].

## Límites
Nunca muestres secretos (de `docker inspect`, solo nombres de variables). Al verificar algo,
anótalo en `~/hs-proyect/TODO.md` o en las notas de seguridad en el mismo paso.
