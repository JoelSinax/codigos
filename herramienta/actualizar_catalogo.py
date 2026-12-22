"""Genera la app de códigos de barras Sinax · Bekax a partir del Excel maestro.

Uso:  python actualizar_catalogo.py <Excel.xlsx> [carpeta_salida] [carpeta_fotos] [carpeta_fichas]

Salida:
  dist/                -> archivos para publicar (index.html, catalogo.json, sw.js, manifest, íconos)
  vista_previa.html    -> versión de un solo archivo (sin modo offline) para revisar
  reporte_validacion.csv -> productos excluidos o corregidos y motivo
  reporte_fichas.csv   -> fichas técnicas integradas, excluidas y avisos

Reglas de catálogo (validadas por Joel):
  - Se excluyen los códigos SAP que empiezan con ST (semiterminados, no son artículos de venta).
  - Cada código SAP se muestra por separado aunque comparta UPC con otro.
  - Los códigos de 14 dígitos se muestran como código de caja (ITF-14).
"""
import sys, json, csv, datetime, pathlib, shutil, unicodedata, base64
import openpyxl
import fichas as fichas_mod
try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None

HERE = pathlib.Path(__file__).parent
COLS = {'marca': 'marca', 'codigosap': 'sap', 'codigo sap': 'sap', 'cod sap': 'sap',
        'upc': 'upc', 'descripcion': 'desc', 'descripción': 'desc'}


def key(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower().strip()
    return s


def check_ok(d):
    s = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(d[:-1])))
    return (10 - s % 10) % 10 == int(d[-1])


def leer(path):
    ws = openpyxl.load_workbook(path, data_only=True, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    for h, r in enumerate(rows):
        m = {i: COLS[key(v)] for i, v in enumerate(r) if key(v) in COLS}
        if len(set(m.values())) == 4:
            return [{m[i]: r[i] for i in m} for r in rows[h + 1:]], h + 2
    raise SystemExit('No encontré los encabezados Marca, CodigoSAP, UPC, Descripcion')


def normalizar_upc(v):
    if v is None:
        return None, 'UPC vacío'
    if isinstance(v, float):
        if v != int(v):
            return None, 'UPC con decimales'
        v = int(v)
    s = str(v).strip().replace(' ', '')
    if not s.isdigit():
        return None, 'UPC con caracteres no numéricos'
    nota = ''
    if len(s) == 11:
        s, nota = '0' + s, 'Se agregó el 0 inicial perdido (UPC-A)'
    if len(s) == 13 and s.startswith('0'):
        s, nota = s[1:], 'EAN-13 con 0 inicial convertido a UPC-A'
    fmt = {8: 'EAN8', 12: 'UPC', 13: 'EAN13', 14: 'ITF14'}.get(len(s))
    if not fmt:
        return None, f'Largo inválido ({len(s)} dígitos)'
    if not check_ok(s):
        return None, 'Dígito verificador incorrecto'
    return (s, fmt), nota


def main():
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / 'salida'
    fotos_src = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
    fichas_src = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else None
    data, first = leer(src)
    items, rep, saps = [], [], set()
    marcas = {}
    for n, r in enumerate(data, start=first):
        if all(r.get(k) in (None, '') for k in ('marca', 'sap', 'upc', 'desc')):
            continue
        sap = str(r.get('sap') or '').strip()
        marca = str(r.get('marca') or '').strip()
        desc = ' '.join(str(r.get('desc') or '').split())
        falta = [c for c, v in (('Código SAP', sap), ('Marca', marca), ('Descripción', desc)) if not v]
        if falta:
            rep.append([n, sap, r.get('upc'), marca, desc, 'Excluido', 'Falta ' + ', '.join(falta)]); continue
        if sap.upper().startswith('ST'):
            rep.append([n, sap, r.get('upc'), marca, desc, 'Excluido', 'Semiterminado (prefijo ST): no es artículo de venta']); continue
        if sap in saps:
            rep.append([n, sap, r.get('upc'), marca, desc, 'Excluido', 'Código SAP repetido']); continue
        res, nota = normalizar_upc(r.get('upc'))
        if res is None:
            rep.append([n, sap, r.get('upc'), marca, desc, 'Excluido', nota]); continue
        if nota:
            rep.append([n, sap, r.get('upc'), marca, desc, 'Corregido', nota])
        saps.add(sap)
        mi = marcas.setdefault(marca, len(marcas))
        items.append([sap, res[0], res[1], mi, desc])

    lista_marcas = sorted(marcas, key=lambda m: key(m))
    remap = {marcas[m]: i for i, m in enumerate(lista_marcas)}
    for it in items:
        it[3] = remap[it[3]]
    items.sort(key=lambda it: (it[3], key(it[4])))
    # ---- Fotos: nombre de archivo = código SAP (sin importar mayúsculas)
    fotos_ok, fotos_rep = {}, []
    if fotos_src and fotos_src.is_dir():
        if Image is None:
            raise SystemExit('Para procesar fotos instala Pillow:  pip install pillow')
        by_key = {it[0].upper(): it[0] for it in items}
        for f in sorted(fotos_src.iterdir()):
            if not f.is_file() or f.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp', '.heic'):
                continue
            k = f.stem.strip().upper()
            sap = by_key.get(k)
            if not sap:
                fotos_rep.append([f.name, 'Sin código SAP en el catálogo']); continue
            if sap in fotos_ok and f.suffix.lower() != '.jpg':
                fotos_rep.append([f.name, 'Duplicada (se usó ' + fotos_ok[sap].name + ')']); continue
            fotos_ok[sap] = f
    for it in items:
        it.append(1 if it[0] in fotos_ok else 0)
    # ---- Fichas técnicas: Excel con formato de ficha (el SAP se lee de la ficha) y PDF con nombre = código SAP.
    # Los códigos de caja (C) y tarima (P) usan la ficha del código base si no tienen una propia.
    fichas, pdfs, fichas_rep, alias = {}, {}, [], {}
    if fichas_src and fichas_src.is_dir():
        fichas, pdfs, fichas_rep = fichas_mod.leer_carpeta(fichas_src, {it[0]: it[1] for it in items})
        todos = {it[0] for it in items}
        for it in items:
            s0 = it[0]
            if s0 not in fichas and s0 not in pdfs and s0[-1:].upper() in ('C', 'P') and s0[:-1] in todos \
                    and (s0[:-1] in fichas or s0[:-1] in pdfs):
                alias[s0] = s0[:-1]
    for it in items:
        b = alias.get(it[0], it[0])
        it.append((1 if b in fichas else 0) + (2 if b in pdfs else 0))
    hoy = datetime.date.today()
    meses = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()
    cat = {'fecha': f'{hoy.day} {meses[hoy.month-1]} {hoy.year}', 'version': datetime.datetime.now().strftime('%Y%m%d%H%M'),
           'marcas': lista_marcas, 'items': items}

    out.mkdir(parents=True, exist_ok=True)
    dist = out / 'dist'
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    tpl = (HERE / 'app_template.html').read_text(encoding='utf-8')
    jsb = (HERE / 'JsBarcode.all.min.js').read_text(encoding='utf-8')
    tpl = tpl.replace('/*JSBARCODE*/', jsb)
    cjson = json.dumps(cat, ensure_ascii=False, separators=(',', ':'))
    pwa = ('<link rel="manifest" href="manifest.json">\n<link rel="icon" href="icon-192.png">\n'
           '<link rel="apple-touch-icon" href="apple-touch-icon.png">')
    (dist / 'index.html').write_text(tpl.replace('<!--PWA_LINKS-->', pwa).replace('<!--DATA-->', ''), encoding='utf-8')
    (dist / 'catalogo.json').write_text(cjson, encoding='utf-8')
    fjson = json.dumps({'version': cat['version'], 'fichas': fichas, 'alias': alias}, ensure_ascii=False, separators=(',', ':'))
    (dist / 'fichas.json').write_text(fjson, encoding='utf-8')
    if pdfs:
        pd = dist / 'fichas'; pd.mkdir()
        for sap, f in pdfs.items():
            shutil.copy(f, pd / (sap + '.pdf'))
    sw = (HERE / 'sw_template.js').read_text(encoding='utf-8').replace('__VERSION__', cat['version'])
    (dist / 'sw.js').write_text(sw, encoding='utf-8')
    if fotos_ok:
        fd = dist / 'fotos'; fd.mkdir()
        for sap, f in fotos_ok.items():
            im = ImageOps.exif_transpose(Image.open(f))
            if im.mode in ('RGBA', 'LA', 'P'):
                im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[-1]); im = bg
            im = im.convert('RGB'); im.thumbnail((600, 600))
            im.save(fd / (sap + '.jpg'), 'JPEG', quality=70, optimize=True, progressive=True)
        with open(out / 'reporte_fotos.csv', 'w', newline='', encoding='utf-8-sig') as fh:
            w = csv.writer(fh); w.writerow(['Archivo', 'Motivo']); w.writerows(fotos_rep)
    for f in ('manifest.json', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png', 'zxing.min.js', 'logo-sinax.png', 'logo-bekax.png'):
        shutil.copy(HERE / f, dist / f)
    for lg in ('logo-sinax.png', 'logo-bekax.png'):  # la vista previa es un solo archivo: logos embebidos
        tpl = tpl.replace('src="' + lg + '"', 'src="data:image/png;base64,' + base64.b64encode((HERE / lg).read_bytes()).decode() + '"')
    prev = tpl.replace('<!--PWA_LINKS-->', '').replace('<!--DATA-->', '<script>window.CATALOGO=' + cjson.replace('</', '<\\/') + ';window.FICHAS=' + fjson.replace('</', '<\\/') + ';</script>')
    (out / 'vista_previa.html').write_text(prev, encoding='utf-8')
    with open(out / 'reporte_validacion.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Fila Excel', 'Código SAP', 'UPC original', 'Marca', 'Descripción', 'Resultado', 'Motivo'])
        w.writerows(rep)
    exc = sum(1 for r in rep if r[5] == 'Excluido')
    cor = sum(1 for r in rep if r[5] == 'Corregido')
    print(f'Publicados: {len(items)} productos, {len(lista_marcas)} marcas | Corregidos: {cor} | Excluidos: {exc}')
    if fichas_src:
        with open(out / 'reporte_fichas.csv', 'w', newline='', encoding='utf-8-sig') as fh:
            w = csv.writer(fh); w.writerow(['Archivo', 'Hoja', 'Código SAP', 'Resultado', 'Nota']); w.writerows(fichas_rep)
        print(f'Fichas: {len(fichas)} con datos | {len(pdfs)} PDF | {len(alias)} códigos de caja/tarima ligados al código base | ver reporte_fichas.csv')
    if fotos_src:
        print(f'Fotos: {len(fotos_ok)} integradas | {len(fotos_rep)} sin usar (ver reporte_fotos.csv)')


if __name__ == '__main__':
    main()
