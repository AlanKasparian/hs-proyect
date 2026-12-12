# 3. Accesos y seguridad

## Niveles de permiso
| Nivel | Qué incluye | Cómo |
|---|---|---|
| Libre | Buscar en la web, tiempo, leer calendario, leer correo (metadatos y resumen), estado de los servidores de juegos | Herramienta disponible sin preguntar |
| Con confirmación | Encender/apagar/reiniciar un servidor de juegos, crear/mover eventos, enviar un correo, reservar, acciones de Home Assistant | El agente propone, Alan responde "sí" en el mismo hilo, se ejecuta y se informa |
| Prohibido | Shell en el host, docker.sock, borrar archivos, pagos, tocar Tailscale/ACL, instalar skills de terceros, hablar con terceros en nombre de Alan | La herramienta no existe en el contenedor |

## Quién puede hablarle
- Solo Alan: lista de usuarios permitidos en Slack (ID de usuario, no nombre).
- Workspace de Slack propio o canal privado. Socket Mode: no hace falta URL pública.

## Contenedor
- Usuario sin privilegios, `cap_drop: [ALL]`, `no-new-privileges`, `read_only` si el framework
  lo permite, `mem_limit`.
- Red `secretaria` interna con Ollama; acceso a `gamenet` solo para llamar al panel.
- Restringir salida a internet a los dominios necesarios (Anthropic, Slack, búsqueda, tiempo)
  si se usa el aislamiento de red de Hermes (verificar en 06).
- Secretos en `.env` (clave de Anthropic, tokens de Slack), fuera de Git; plan futuro: SOPS+age.

## Amenazas principales y defensas
1. **Inyección de instrucciones** en correos y webs: se tratan como datos; acciones del nivel
   "con confirmación" siempre pasan por Alan aunque las pida un correo.
2. **Memoria envenenada:** lo guardado vuelve a entrar en conversaciones futuras. Defensa: skill
   `limpieza-memoria` (ver skills/) que PROPONE borrados, nunca borra sola; la ejecuta Claude,
   no el modelo local; cada entrada lleva origen y fecha.
3. **Skills maliciosas:** solo skills escritas aquí o revisadas línea a línea.
4. **Gasto descontrolado:** límite de gasto en el proveedor y tope de llamadas por hora en el
   agente.
