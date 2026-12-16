# Códigos de barras · Sinax / Bekax

App web para consultar el código de barras de los productos desde el celular, también sin internet.

- **Link de la app:** https://joelsinax.github.io/codigos/
- **Archivos de la app:** `index.html`, `catalogo.json`, `sw.js`, `manifest.json` y los íconos.
- **Actualizar el catálogo:** `python herramienta/actualizar_catalogo.py Listado_UPC.xlsx salida`. Después se reemplazan `catalogo.json`, `sw.js` e `index.html` con los de `salida/dist/`.
