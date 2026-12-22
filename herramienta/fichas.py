"""Lee las fichas técnicas (Excel con el formato de ficha Sinax) y saca los datos logísticos.

Busca cada dato por su etiqueta («Cod. SAP», «corrugado», «cajas/cama»…), no por celda fija,
porque las fichas actuales tienen los mismos bloques pero en filas distintas.

Solo se publican datos útiles para campo: medidas, pesos, piezas por empaque y armado de tarima.
No se publican proveedor, código de proveedor, componentes, impuestos, observaciones ni firmas.
"""
import re, unicodedata, pathlib
import openpyxl


def k(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[.:]', ' ', s)
    s = re.sub(r'\s*/\s*', '/', s)
    return ' '.join(s.split())


def num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v else None
    s = str(v).strip().replace(',', '.')
    try:
        f = float(s)
        return f or None
    except ValueError:
        return None


def limpio(f):
    if f is None:
        return None
    return int(f) if abs(f - round(f)) < 1e-9 else round(f, 3)


# etiqueta -> (campo, factor). Pesos de pieza/caja en gramos; tarima en kg y metros.
DIM = {'peso grs': ('g', 1), 'peso gr': ('g', 1), 'peso g': ('g', 1), 'gramos': ('g', 1), 'peso kg': ('g', 1000),
       'frente mm': ('w', 1), 'ancho mm': ('w', 1), 'fondo mm': ('d', 1), 'profundo mm': ('d', 1), 'alto mm': ('h', 1),
       'frente cm': ('w', 10), 'ancho cm': ('w', 10), 'fondo cm': ('d', 10), 'profundo cm': ('d', 10), 'alto cm': ('h', 10)}
PAL = {'peso kg': ('kg', 1), 'peso c/tarima kg': ('kg', 1), 'peso neto kg': ('neto', 1),
       'ancho m': ('w', 1), 'frente m': ('w', 1), 'frente mts': ('w', 1),
       'profundo m': ('d', 1), 'fondo': ('d', 1), 'fondo m': ('d', 1), 'fondo mts': ('d', 1),
       'alto m': ('h', 1), 'alto mts': ('h', 1),
       'cajas/cama': ('cama', 1), 'camas/pallet': ('camas', 1), 'camas/tarima': ('camas', 1),
       'cajas/pallet': ('cajas', 1), 'cajas/tarima': ('cajas', 1), 'total piezas': ('pzas', 1), 'piezas': ('pzas', 1)}


def leer_hoja(ws):
    G = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ''):
                G[(c.row, c.column)] = c.value
    pos = {}
    for (r, c), v in G.items():
        if isinstance(v, str):
            pos.setdefault(k(v), []).append((r, c))
    if 'cod sap' not in pos:
        return None

    def abajo(r, c, n=3):
        for i in range(1, n + 1):
            v = G.get((r + i, c))
            if v not in (None, '') and not (isinstance(v, str) and k(v) in ('pieza', 'cant', 'dun 14')):
                return v
        return None

    rs, cs = sorted(pos['cod sap'])[0]
    sap = str(abajo(rs, cs) or '').strip()
    if not sap:
        return None
    f = {'sap': sap}
    if 'cod barras' in pos:
        r, c = sorted(pos['cod barras'])[0]
        v = abajo(r, c)
        if v is not None:
            f['upc'] = str(int(v)) if isinstance(v, (int, float)) else str(v).strip()
    if 'descripcion para sap' in pos:
        r, c = pos['descripcion para sap'][0]
        for cc in range(c + 1, c + 6):
            if G.get((r, cc)):
                f['desc'] = ' '.join(str(G[(r, cc)]).split()); break

    # Empaques (en la fila de «Cod. SAP»): inner 1, inner 2, corrugado -> cantidad y DUN-14
    emp = {}
    for nom, cl in (('inner 1', 'i1'), ('inner 2', 'i2'), ('corrugado', 'c')):
        for r, c in pos.get(nom, []):
            if r == rs:
                cant = num(G.get((r + 2, c)))
                dun = G.get((r + 2, c + 1))
                e = {}
                if cant: e['n'] = limpio(cant)
                if dun not in (None, ''): e['dun'] = str(int(dun)) if isinstance(dun, (int, float)) else str(dun).strip()
                if e: emp[cl] = e

    def bloque(rl, c0, c1, mapa):
        out = {}
        for c in range(c0, c1):
            lab = G.get((rl, c))
            if not isinstance(lab, str) or k(lab) not in mapa:
                continue
            campo, fac = mapa[k(lab)]
            v = G.get((rl + 1, c))
            if campo == 'tipo':
                continue
            n = num(v)
            if n is not None and campo not in out:
                out[campo] = limpio(n * fac)
        return out

    # Medidas: «unidad básica» | inner 1 | inner 2
    if 'unidad basica' in pos:
        r, c = pos['unidad basica'][0]
        cols = sorted([c] + [cc for nom in ('inner 1', 'inner 2') for (rr, cc) in pos.get(nom, []) if rr == r]) + [30]
        names = ['u'] + [nom for nom in ('i1', 'i2') if any(rr == r for (rr, _) in pos.get('inner ' + nom[1], []))]
        for nm, c0, c1 in zip(names, cols, cols[1:]):
            d = bloque(r + 1, c0, c1, DIM)
            if d:
                emp.setdefault(nm, {}).update(d)
        # Caja (corrugado) y tarima, debajo
        for rc, cc in pos.get('corrugado', []):
            if rc <= r:
                continue
            cp = [c2 for nom in ('pallet', 'tarima') for (r2, c2) in pos.get(nom, []) if r2 == rc]
            cp = min(cp) if cp else 30
            d = bloque(rc + 1, cc, cp, DIM)
            if d:
                emp.setdefault('c', {}).update(d)
            t = bloque(rc + 1, cp, 30, PAL)
            t2 = bloque(rc + 3, cp, 30, PAL)
            for a, b in t2.items():
                t.setdefault(a, b)
            if t:
                emp['t'] = t
            break
    t = emp.get('t')
    if t and 'pzas' not in t and t.get('cajas') and emp.get('c', {}).get('n'):
        t['pzas'] = limpio(t['cajas'] * emp['c']['n'])
    f.update(emp)
    return f


def codigo(nombre, prefijo, by):
    """Código SAP a partir del nombre de archivo, con o sin prefijo (FT fichas, FO fotos): «FTLK000721», «FT LK000721», «LK000721»."""
    s = nombre.strip().upper()
    if s in by:
        return by[s]
    if s.startswith(prefijo):
        return by.get(re.sub(r'^[\s_\-]+', '', s[len(prefijo):]))
    return None


def leer_carpeta(carpeta, catalogo):
    """catalogo: {SAP: upc}. Devuelve (fichas{SAP:datos}, pdfs{SAP:Path}, reporte[[archivo, hoja, sap, resultado, nota]])."""
    by = {s.upper(): s for s in catalogo}
    fichas, pdfs, rep = {}, {}, []
    for p in sorted(pathlib.Path(carpeta).rglob('*')):
        if not p.is_file() or p.name.startswith('~$'):
            continue
        ext = p.suffix.lower()
        if ext == '.pdf':
            sap = codigo(p.stem, 'FT', by)
            if sap:
                pdfs[sap] = p
            else:
                rep.append([str(p.relative_to(carpeta)), '', '', 'PDF sin usar', 'El nombre del archivo no es un código SAP del catálogo'])
            continue
        if ext not in ('.xlsx', '.xlsm'):
            continue
        try:
            wb = openpyxl.load_workbook(p, data_only=True)
        except Exception as e:
            rep.append([str(p.relative_to(carpeta)), '', '', 'Error', f'No se pudo abrir: {e}']); continue
        hallada = False
        for ws in wb.worksheets:
            f = leer_hoja(ws)
            if not f:
                continue
            hallada = True
            sap = by.get(f['sap'].upper())
            nombre = str(p.relative_to(carpeta))
            if not sap:
                rep.append([nombre, ws.title, f['sap'], 'Excluida', 'El código SAP no está en el catálogo']); continue
            if sap in fichas:
                rep.append([nombre, ws.title, sap, 'Excluida', 'Ficha repetida para este código']); continue
            nota = []
            u = f.pop('upc', None)
            if u and u.lstrip('0') != str(catalogo[sap]).lstrip('0'):
                nota.append(f'El código de barras de la ficha ({u}) no coincide con el catálogo ({catalogo[sap]})')
            if codigo(p.stem, 'FT', by) != sap:
                nota.append('Nombre de archivo distinto a FT + código SAP')
            f['sap'] = sap
            fichas[sap] = f
            rep.append([nombre, ws.title, sap, 'Integrada', '; '.join(nota)])
        if not hallada:
            rep.append([str(p.relative_to(carpeta)), '', '', 'Excluida', 'No encontré «Cod. SAP» en ninguna hoja'])
    return fichas, pdfs, rep
