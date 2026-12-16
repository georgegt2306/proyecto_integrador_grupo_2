"""API + sitio estático del explorador salarial EILU 2019."""
import math
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import db

META = db.META
COLS = {c.lower(): c for c in db.VARS}

@asynccontextmanager
async def lifespan(app):
    db.iniciar(); yield

app = FastAPI(title='EILU 2019 · El sueldo en perspectiva', lifespan=lifespan)

def valida_col(c):
    if c not in META['colectivos']: raise HTTPException(404, 'colectivo desconocido')
    return c

def filtros(request: Request, col, excluir=()):
    """f=VARIABLE:cod1,cod2 (repetible). Se valida contra el catálogo; los valores siempre van parametrizados."""
    vm = META['colectivos'][col]['variables']; sql, par = '', []
    for k, v in request.query_params.multi_items():
        if k != 'f': continue
        var, _, cods = v.partition(':')
        if var not in vm: raise HTTPException(400, f'variable no permitida: {var}')
        if var in excluir: continue
        lst = [x for x in cods.split(',') if x in vm[var]['codigos']]
        if lst:
            sql += f' and {var.lower()} = any(%s)'; par.append(lst)
    return sql, par

def wilson(p, neff, z=1.96):
    if neff <= 0: return None, None
    d = 1 + z*z/neff; c = p + z*z/(2*neff); a = z*math.sqrt(p*(1-p)/neff + z*z/(4*neff*neff))
    return 100*(c-a)/d, 100*(c+a)/d

def estado(n):
    return 'insuficiente' if n < 30 else ('aviso' if n < 100 else 'ok')

def resumen_de(col, extra, par, desglose=None):
    sel = f', {desglose.lower()}' if desglose else ''
    rows = db.q(f'select sueldo{sel}, count(*), sum(factor), sum(factor*factor) from personas where colectivo=%s{extra} group by sueldo{sel}', [col, *par])
    grupos = {}
    for r in rows:
        k = r[1] if desglose else 'total'
        n, w, w2 = r[-3], r[-2], r[-1]
        g = grupos.setdefault(k, dict(b=[0]*7, w=[0.0]*7, n=0, w2=0.0)); g['b'][r[0]-1] += n; g['w'][r[0]-1] += w; g['n'] += n; g['w2'] += w2
    out = {}
    for k, g in grupos.items():
        tw = sum(g['w']); neff = tw*tw/g['w2'] if g['w2'] else 0
        pct = [100*x/tw if tw else 0 for x in g['w']]; alto = sum(pct[4:])
        acc, med = 0, None
        for i, x in enumerate(pct):
            acc += x
            if med is None and acc >= 50: med = i
        lo, hi = wilson(alto/100, neff)
        out[k] = dict(n=g['n'], poblacion=tw, n_eff=neff, bandas=[dict(banda=i+1, etiqueta=META['bandas'][i], n=g['b'][i], pct=pct[i], personas=g['w'][i]) for i in range(7)],
                      pct_alto=alto, personas_alto=sum(g['w'][4:]), ic_alto=[lo, hi], mediana=med, estado=estado(g['n']))
    return out

@app.middleware('http')
async def sin_cache(request: Request, call_next):
    # el navegador revalida siempre la página, el JS y el CSS (así nunca se queda con una versión antigua tras actualizar)
    r = await call_next(request)
    if not request.url.path.startswith('/api'): r.headers['Cache-Control'] = 'no-cache'
    return r

@app.get('/api/meta')
def meta(): return META

@app.get('/api/ranking')
def ranking(colectivo: str):
    colectivo = valida_col(colectivo)
    cols = ['posicion', 'variable', 'descripcion', 'tipo', 'familia', 'bloque', 'niveles', 'eta2', 'cramer_v', 'perm_imp', 'fuerza', 'seleccionada']
    rows = db.q(f'select {", ".join(cols)} from ranking where colectivo=%s order by posicion', [colectivo])
    return [dict(zip(cols, r)) for r in rows]

@app.get('/api/resumen')
def resumen(request: Request, colectivo: str, desglose: str | None = None):
    col = valida_col(colectivo)
    if desglose and desglose not in META['colectivos'][col]['variables']: raise HTTPException(400, 'desglose no permitido')
    extra, par = filtros(request, col)
    return dict(filtrado=resumen_de(col, extra, par, desglose), total=resumen_de(col, '', [])['total'])

@app.get('/api/segmentos')
def segmentos(request: Request, colectivo: str, por: str):
    col = valida_col(colectivo); vm = META['colectivos'][col]['variables']
    if por not in vm: raise HTTPException(400, 'variable no permitida')
    extra, par = filtros(request, col, excluir=(por,))
    elegidas = []
    for k, v in request.query_params.multi_items():
        if k == 'f' and v.partition(':')[0] == por: elegidas = v.partition(':')[2].split(',')
    rows = db.q(f'''select {por.lower()}, count(*), sum(factor), sum(factor*factor), sum(factor) filter (where alto)
                    from personas where colectivo=%s{extra} group by 1''', [col, *par])
    tot_w = sum(r[2] for r in rows); tot_alto = sum(r[4] or 0 for r in rows); tot_w2 = sum(r[3] for r in rows)
    out = []
    for cod, n, w, w2, wa in rows:
        p = (wa or 0)/w; neff = w*w/w2; lo, hi = wilson(p, neff)
        out.append(dict(codigo=cod, categoria=vm[por]['codigos'].get(cod, cod), n=n, poblacion=w, pct_pob=100*w/tot_w, pct_alto=100*p, personas_alto=(wa or 0),
                        ic=[lo, hi], estado=estado(n), seleccionada=cod in elegidas))
    ref = 100*tot_alto/tot_w if tot_w else None
    return dict(referencia=ref, n=sum(r['n'] for r in out), filas=sorted(out, key=lambda r: -r['pct_alto']))

@app.get('/api/cruce')
def cruce(request: Request, colectivo: str, a: str, b: str):
    col = valida_col(colectivo); vm = META['colectivos'][col]['variables']
    if a not in vm or b not in vm or a == b: raise HTTPException(400, 'variables no permitidas')
    extra, par = filtros(request, col, excluir=(a, b))
    rows = db.q(f'''select {a.lower()}, {b.lower()}, count(*), sum(factor), sum(factor) filter (where alto)
                    from personas where colectivo=%s{extra} group by 1,2''', [col, *par])
    celdas = [dict(a=r[0], b=r[1], n=r[2], pct_alto=100*(r[4] or 0)/r[3], estado=estado(r[2])) for r in rows]
    return dict(a={c: vm[a]['codigos'][c] for c in vm[a]['codigos']}, b={c: vm[b]['codigos'][c] for c in vm[b]['codigos']}, celdas=celdas)

@app.get('/api/efectos')
def efectos(colectivo: str, variable: str):
    col = valida_col(colectivo)
    cols = ['codigo', 'categoria', 'n', 'pct_pob', 'pct_alto_bruto', 'es_referencia', 'efecto_ajustado_pp', 'ic_inf', 'ic_sup']
    rows = db.q(f'select {", ".join(cols)} from efectos where colectivo=%s and variable=%s order by es_referencia desc, efecto_ajustado_pp desc', [col, variable])
    return [dict(zip(cols, r)) for r in rows]

@app.get('/api/universo')
def universo(request: Request, colectivo: str):
    """Composición del universo analizado (ocupados con sueldo válido) y de la selección actual, por cada filtro."""
    col = valida_col(colectivo); vm = META['colectivos'][col]['variables']
    extra, par = filtros(request, col)
    sel = db.q(f'select count(*), coalesce(sum(factor),0) from personas where colectivo=%s{extra}', [col, *par])[0]
    tot = db.q('select count(*), sum(factor) from personas where colectivo=%s', [col])[0]
    out = []
    for v in META['fuertes']:
        a = {r[0]: (r[1], r[2]) for r in db.q(f'select {v.lower()}, count(*), sum(factor) from personas where colectivo=%s group by 1', [col])}
        b = {r[0]: (r[1], r[2]) for r in db.q(f'select {v.lower()}, count(*), sum(factor) from personas where colectivo=%s{extra} group by 1', [col, *par])}
        out.append(dict(variable=v, filas=[dict(codigo=c, categoria=vm[v]['codigos'].get(c, c), n=a[c][0], pct=100*a[c][1]/tot[1], n_sel=b.get(c, (0, 0))[0],
                        pct_sel=100*b[c][1]/sel[1] if c in b and sel[1] else 0) for c in sorted(a, key=lambda c: -a[c][1])]))
    return dict(n=tot[0], poblacion=tot[1], n_sel=sel[0], poblacion_sel=sel[1], variables=out)

@app.get('/api/salud')
def salud():
    return dict(ok=True, filas=db.q('select colectivo, count(*) from personas group by 1'))

static = Path(__file__).parent/'static'
@app.get('/')
def inicio(): return FileResponse(static/'index.html')
app.mount('/', StaticFiles(directory=static), name='static')
