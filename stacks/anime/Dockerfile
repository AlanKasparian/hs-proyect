FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
# ffmpeg: limpiar y convertir los vídeos · tzdata: horas locales (TZ) en el programador y el historial
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg tzdata \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py descarga.py ./
COPY static ./static
# uid 1000 = alan: el disco NTFS de la biblioteca solo deja escribir a ese usuario (montado con uid=1000)
USER 1000:1000
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/healthz'%os.environ.get('PORT','8080'),timeout=2)"
# Prioridad baja: si hay que recodificar, no le quita CPU a Jellyfin ni a los demás servicios
CMD ["nice", "-n", "10", "python", "-u", "app.py"]
