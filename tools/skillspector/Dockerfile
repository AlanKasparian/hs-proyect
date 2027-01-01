# Imagen local de SkillSpector (NVIDIA no publica ninguna). La construye tools/revisar-skill.sh.
# Python 3.13 porque yara-python aún no trae paquete para el 3.14 del servidor.
# La base va fijada por digest: la etiqueta "3.13-slim" cambia sola.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
# Todas las dependencias van fijadas con hash, para que una versión nueva o manipulada en PyPI no
# entre sin que nadie la mire. Para subir de versión hay que regenerar el archivo (y cambiar la
# etiqueta en revisar-skill.sh), dentro de un contenedor de esta misma base:
#   pip install pip-tools && echo skillspector==X.Y.Z >r.in
#   pip-compile --generate-hashes --strip-extras -o requisitos.txt r.in
COPY requisitos.txt /requisitos.txt
# --only-binary: instalar desde código fuente ejecutaría scripts del paquete al construir.
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /requisitos.txt
USER 65534:65534
ENTRYPOINT ["skillspector"]
