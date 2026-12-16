"""Conexión a PostgreSQL y carga idempotente de los datos limpios (se recarga solo si cambia el CSV)."""
import csv, hashlib, json, os, time
from pathlib import Path
import psycopg
from psycopg_pool import ConnectionPool

DSN = os.environ.get('DATABASE_URL', 'postgresql://eilu:eilu@db:5432/eilu')
DATA = Path(__file__).parent/'data'
META = json.load(open(DATA/'meta.json', encoding='utf-8'))
VARS = META['fuertes'] + META['contexto']
pool: ConnectionPool | None = None

def esperar_db(intentos=60):
    for i in range(intentos):
        try:
            with psycopg.connect(DSN, connect_timeout=3) as c:
                c.execute('select 1'); return
        except Exception as e:
            print(f'[db] esperando a PostgreSQL ({i+1}/{intentos}): {e.__class__.__name__}', flush=True); time.sleep(2)
    raise RuntimeError('PostgreSQL no responde')

def sha(*paths):
    h = hashlib.sha256()
    for p in paths: h.update(Path(p).read_bytes())
    return h.hexdigest()[:16]

def _val(x):
    return None if x == '' else x

def cargar():
    cols = ', '.join(f'{v.lower()} text' for v in VARS)
    with psycopg.connect(DSN) as c:
        c.execute(f'''create table if not exists personas (colectivo text not null, ident text, factor double precision not null,
                      sueldo smallint not null, alto boolean not null, {cols})''')
        c.execute('create index if not exists personas_col on personas (colectivo)')
        c.execute('''create table if not exists ranking (colectivo text, posicion int, variable text, descripcion text, tipo text, familia text, bloque text,
                     niveles int, eta2 double precision, cramer_v double precision, perm_imp double precision, fuerza double precision, seleccionada boolean)''')
        c.execute('''create table if not exists efectos (colectivo text, variable text, codigo text, categoria text, n int, pct_pob double precision,
                     pct_alto_bruto double precision, es_referencia boolean, efecto_ajustado_pp double precision, ic_inf double precision, ic_sup double precision)''')
        c.execute('create table if not exists carga (colectivo text primary key, huella text, filas int, cargado timestamptz default now())')
        for n in META['colectivos']:
            fp, fr, fe = DATA/f'personas_{n}.csv', DATA/f'ranking_{n}.csv', DATA/f'efectos_{n}.csv'
            h = sha(fp, fr, fe)
            ya = c.execute('select huella from carga where colectivo=%s', (n,)).fetchone()
            if ya and ya[0] == h:
                print(f'[db] {n}: datos al día ({h})', flush=True); continue
            for t in ('personas', 'ranking', 'efectos'): c.execute(f'delete from {t} where colectivo=%s', (n,))
            cn = 0
            with c.cursor().copy(f'copy personas (colectivo, ident, factor, sueldo, alto, {", ".join(v.lower() for v in VARS)}) from stdin') as cp, open(fp, encoding='utf-8', newline='') as f:
                rd = csv.DictReader(f)
                for r in rd:
                    cp.write_row([n, r['ident'], float(r['factor']), int(r['y']), r['y_alto'] == '1'] + [r[v.lower()] for v in VARS]); cn += 1
            with c.cursor().copy('copy ranking (colectivo, posicion, variable, descripcion, tipo, familia, bloque, niveles, eta2, cramer_v, perm_imp, fuerza, seleccionada) from stdin') as cp, open(fr, encoding='utf-8', newline='') as f:
                for r in csv.DictReader(f):
                    cp.write_row([n, r['posicion'], r['variable'], r['descripcion'], r['tipo'], r['familia'], r['bloque'], r['niveles'], r['eta2'], r['cramer_v'], r['perm_imp'], r['fuerza'], r['seleccionada'] == 'True'])
            with c.cursor().copy('copy efectos (colectivo, variable, codigo, categoria, n, pct_pob, pct_alto_bruto, es_referencia, efecto_ajustado_pp, ic_inf, ic_sup) from stdin') as cp, open(fe, encoding='utf-8', newline='') as f:
                for r in csv.DictReader(f):
                    cp.write_row([n, r['variable'], r['codigo'], r['categoria'], r['n'], r['pct_pob'], r['pct_alto_bruto'], r['es_referencia'] == 'True',
                                  _val(r['efecto_ajustado_pp']), _val(r['ic_inf']), _val(r['ic_sup'])])
            c.execute('insert into carga (colectivo, huella, filas) values (%s,%s,%s) on conflict (colectivo) do update set huella=excluded.huella, filas=excluded.filas, cargado=now()', (n, h, cn))
            print(f'[db] {n}: {cn} filas cargadas ({h})', flush=True)

def iniciar():
    global pool
    esperar_db(); cargar()
    pool = ConnectionPool(DSN, min_size=1, max_size=8, open=True)

def q(sql, params=()):
    with pool.connection() as c:
        return c.execute(sql, params).fetchall()
