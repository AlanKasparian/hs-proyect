---
titulo: RAID por USB con ORICO 9858RU3 y mdadm
resumen: Bahía en modo CLEAR y espejo con mdadm; elegir el modo antes de meter datos porque cambiarlo puede borrarlos
estado: parcial
revisar: 2027-01-31
---

# RAID por USB con ORICO 9858RU3 y mdadm

Espejo por software: si se rompe la bahía, los discos se leen en cualquier Linux. Con el RAID de la
bahía podría hacer falta otra igual.

## Bahía
- 5 bahías, USB 3.0 a 5 Gbps. Modos RAID 0, 1, 3, 5, 10, JBOD, CLONE y CLEAR. [Probable] [1][2]
- **CLEAR** muestra cada disco por separado. JBOD no sirve: suele juntarlos en uno. [Probable]
- **Cambiar de modo puede borrar los discos.** Elegirlo antes de copiar nada.
- Las fichas no coinciden en si admite discos de 2,5".

## Discos y sistema
- Seagate IronWolf 4 TB (ST4000VNZ06): 3,5", CMR según Seagate para la gama. [Probable]
- `mdadm` 4.5 de Ubuntu. Existe la 4.6, pero es preferible la del sistema por los parches.

## Sin comprobar hasta tenerla
- Si SMART se ve a través del USB y si aguanta una copia larga sin desconectarse. Si el USB se
  corta, el RAID puede degradarse y tocará resincronizar.

RAID no es copia de seguridad. Pasos y estado: [TODO](../TODO.md).

## Fuentes
- [1] https://device.report/orico/9858ru3 (sin fecha)
- [2] https://www.pccasegear.com/products/70996/orico-raid-das-solution-5-bay-hard-drive-enclosure (sin fecha)
