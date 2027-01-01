// Si el navegador deja de llegar al servidor, Homepage sigue enseñando los últimos estados y un
// "Bien" viejo engaña. Este aviso lo dice. Es lo único que se hace con JavaScript.
(() => {
  const aviso = document.createElement("div");
  aviso.id = "sin-conexion";
  aviso.setAttribute("role", "alert");
  aviso.hidden = true;
  aviso.textContent = "Sin conexión con el servidor. Los estados que ves pueden ser antiguos.";
  document.body.append(aviso);

  const comprobar = async () => {
    try {
      const r = await fetch("/api/healthcheck", { cache: "no-store", signal: AbortSignal.timeout(5000) });
      aviso.hidden = r.ok;
    } catch {
      aviso.hidden = false;
    }
  };
  window.addEventListener("offline", comprobar);
  window.addEventListener("online", comprobar);
  setInterval(comprobar, 15000);
  comprobar();
})();
