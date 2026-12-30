---
titulo: GPU en la nube (Colab y alquiler)
resumen: Colab gratis no vale como servidor; para tandas de imágenes o vídeo, alquilar GPU por horas
estado: parcial
fecha: 2026-12-30
revisar: 2027-03-31
---

# GPU en la nube

## Google Colab
- Gratis: 12 h por sesión como máximo, según disponibilidad y uso. El acceso a GPU está muy
  restringido y el modelo varía. [Seguro] [1]
- En el plan gratuito se prohíben SSH, escritorio remoto y procesos de computación distribuida.
  En todos: minería, DoS, romper contraseñas y deepfakes. [Seguro] [1]
- Pro: 9,99 $ al mes con 100 unidades. [Probable; otra fuente dice 11,79 $]
- No encontramos forma oficial de lanzarlo desde un servidor propio (búsqueda superficial).

**Conclusión:** no sirve como modelo siempre encendido.

## Alquiler por horas
RTX 4090 a 0,34-0,69 $/h; A100 80 GB a 0,40-1,09 $/h; H100 a 1,80-2,90 $/h. [Probable, comparadores]
Encaja con generar imágenes para [[amazon-kdp]] o vídeos para [[instagram-tiktok]] en tandas.

## Fuentes
[1] https://research.google.com/colaboratory/faq.html
[2] https://dev.to/lanternworks/gpu-rental-prices-compared-h100-a100-rtx-4090-and-more-oct-2026-eha
