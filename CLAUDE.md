# App de códigos de barras · Sinax / Bekax

App web instalable (PWA) para que el equipo de campo consulte en el celular el código de barras y la foto de cada producto, también sin internet.

- **Publicada en:** https://joelsinax.github.io/codigos/ (GitHub Pages, rama `main`, carpeta raíz).
- **Administrador:** Joel. Habla con él en español, directo y sin relleno. Antes de publicar cambios que cambien lo que ven los usuarios, muéstrale qué cambia y pide su visto bueno.
- **Este repositorio es público.** No subas datos internos, nombres de personas, precios ni rutas privadas. Solo el catálogo (SAP, UPC, marca, descripción) y las fotos de producto.

## Estructura

| Ruta | Qué es |
| --- | --- |
| `index.html`, `catalogo.json`, `sw.js`, `manifest.json`, íconos, `zxing.min.js`, `fotos/` | Lo publicado. **Se generan; no se editan a mano.** |
| `herramienta/app_template.html` | Código fuente de la app (HTML + CSS + JS en un solo archivo). |
| `herramienta/sw_template.js` | Service worker (modo sin internet). `__VERSION__` se reemplaza en cada build. |
| `herramienta/actualizar_catalogo.py` | Build: lee el Excel, valida, procesa fotos y genera todo en `salida/dist/`. |
| `herramienta/JsBarcode.all.min.js`, `zxing.min.js` | Librerías: dibujar códigos (JsBarcode 3.11.6) y leer con la cámara (@zxing/library 0.21.3). |

## Cómo se actualiza

```
pip install openpyxl pillow
python herramienta/actualizar_catalogo.py "<Excel del catálogo>.xlsx" salida "<carpeta Fotos>"
```

Después copia el contenido de `salida/dist/` a la raíz del repo (reemplaza `fotos/` completa), revisa y haz commit/push a `main`. GitHub Pages publica en 1–2 minutos y los celulares toman la versión nueva al abrir la app con internet.

- **Fuentes (en el OneDrive de Joel, carpeta `Claude/App Codigos`):** el Excel del catálogo y la subcarpeta `Fotos/`.
- **Reportes que genera el build:** `salida/reporte_validacion.csv` (productos corregidos o excluidos) y `salida/reporte_fotos.csv` (fotos sin código SAP en el catálogo). Resume a Joel los números y los casos raros.

## Reglas del catálogo (validadas por Joel; no cambiarlas sin preguntarle)

1. Columnas del Excel: Marca, CodigoSAP, UPC, Descripcion. El encabezado se detecta solo.
2. **Se excluyen los códigos SAP que empiezan con `ST`** (semiterminados, no son de venta).
3. Cada código SAP se muestra por separado, aunque comparta UPC con otro. Sufijos: `C` caja, `P` pallet, `NP`/`NP1` nueva presentación.
4. UPC de 11 dígitos: se agrega el 0 inicial perdido (UPC-A). Se valida largo y dígito verificador; los inválidos se excluyen y se reportan.
5. Formatos: 12 → UPC-A, 13 → EAN-13, 8 → EAN-8, 14 → ITF-14 (se marca como **CAJA**).
6. Fotos: el nombre del archivo es el código SAP (sin importar mayúsculas). Se reducen a 600 px y JPEG calidad 70. **Si un código no tiene foto propia se muestra «Foto en proceso» en fondo negro**; no se usa la foto de otro código con el mismo UPC.
7. Corregir la causa en origen (SAP o el Excel) y avisar a Joel; no parchar datos a mano en el catálogo.

## Comportamiento de la app

- Búsqueda por UPC (aunque falte el 0 inicial), código SAP, descripción (sin acentos) y marca → lista de productos de esa marca.
- Escáner con cámara: usa `BarcodeDetector` si existe y si no, ZXing. Si el UPC está en el catálogo abre la etiqueta; si hay varios SAP muestra la lista; si no está, avisa.
- Etiqueta con pestañas **Código de barras** / **Foto**, pantalla completa para escanear (giro y mantener pantalla encendida) y Copiar UPC.
- Sin internet: el service worker guarda la app y el catálogo (internet primero, copia guardada si no hay señal). Las fotos se guardan en la caché `sb-fotos` la primera vez que se ven (decisión de Joel: no se descargan todas).
- Usuarios: unos 120 representantes de campo con iPhone y Android y poca experiencia técnica. Textos cortos y sencillos.

## Cómo probar antes de publicar

- Sirve `salida/dist/` con `python -m http.server` y revísala en vista de celular: búsqueda, etiqueta, foto, pantalla completa, escáner y modo sin conexión.
- Para el escáner se puede usar Chromium con cámara simulada (`--use-fake-device-for-media-stream --use-file-for-fake-video-capture=<video.y4m>`).
- Códigos de prueba: `AD001590` (con foto), `HZ000410` (sin foto), `RY2163C` (caja ITF-14).

## Actualización mensual (tarea programada)

Corre el primer lunes de cada mes a las 9:00 (hora de Ciudad de México) en la computadora de Joel.

1. Toma el Excel del catálogo y la carpeta `Fotos/` de OneDrive `Claude/App Codigos`.
2. Genera la app con `herramienta/actualizar_catalogo.py` y la prueba como dice «Cómo probar antes de publicar».
3. La compara con lo publicado: productos nuevos, dados de baja y con cambios, fotos nuevas, UPC con error (excluidos por algo distinto a `ST`) y fotos sin código SAP.
4. Manda el resumen por correo solo a Joel, con asunto «App códigos – actualización [mes]». Si no hay cambios, manda un correo corto que lo diga. Si algo falla, manda el correo con el problema.
5. **No publica.** Deja todo listo en `salida/dist/` y publica (copiar a la raíz, commit y push a `main`) solo cuando Joel escriba «publica».

En esta máquina Python se llama con `py` (`python` abre la Microsoft Store).

## Pendientes

- Contacto para dudas de los representantes en el manual de usuario (lo define Joel).
- 155 fotos con códigos SAP que no están en el catálogo: Joel revisa si faltan productos en el Excel.
