# %% [markdown]
# # EILU 2019: ¿qué hacen los titulados cinco años después?
# Comparación de las cohortes de grado y máster 2013–2014. Objetivo primario: empleo actual (trabajando / no trabajando). La encuesta es observacional; no identifica el efecto causal del máster. El análisis conserva las observaciones y utiliza FACTOR para estimaciones descriptivas poblacionales. El contraste convencional sin ponderar es exploratorio, no ajustado al diseño muestral.
# %%
from pathlib import Path
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import confint_proportions_2indep
import os
START = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd().resolve()
ROOT = next((p for p in [START, *START.parents] if (p/'data'/'raw').is_dir() and (p/'requirements.txt').is_file()), None)
if ROOT is None:
    raise FileNotFoundError('Abre el notebook desde el repositorio EILU.')
BASE = Path(os.environ.get('EILU_DATA', ROOT/'data'/'raw'))
DICT = Path(os.environ.get('EILU_DICT', ROOT/'data'/'dictionary'))
RESULTS = Path(os.environ.get('EILU_OUT', ROOT/'results'))
OUT, FIG, PROCESSED = RESULTS/'tables', RESULTS/'figures', ROOT/'data'/'processed'
for folder in (OUT, FIG, PROCESSED): folder.mkdir(parents=True, exist_ok=True)
for tag in ('GRAD','MAST'):
    for source in (BASE/f'EILU_{tag}_2019.csv', DICT/f'dr_EILU_{tag}_2019.xlsx'):
        if not source.is_file(): raise FileNotFoundError(f'Falta {source}. Consulta README.md.')
sns.set_theme(style='whitegrid', palette=['#247B88','#DC8B40'])
ORDER=['Grado','Máster']
# %% [markdown]
# ## 1. Lectura, diccionarios y auditoría de todas las columnas
# Se importan códigos como texto para no perder ceros iniciales. Los diccionarios son específicos de cada fichero: no se equiparan automáticamente titulaciones o ámbitos. Los blancos y NA se distinguen de NS/NC según cada tabla de códigos; un 9 no es universalmente un nulo. Los códigos no documentados se auditan antes de seleccionar variables. En tablas de año, número de empleos y miembros del hogar se admiten valores ordinarios coherentes con su definición, pues los Excel solo enumeran los códigos especiales. No se presume que cada blanco sea estructural sin conocer el filtro.
# %%
def load(tag):
    raw=pd.read_csv(BASE/f'EILU_{tag}_2019.csv',sep='\t',dtype=str,keep_default_na=False)
    book=pd.ExcelFile(DICT/f'dr_EILU_{tag}_2019.xlsx')
    design=pd.read_excel(book,'Diseño',header=1,dtype=str).set_index('Variable').loc[raw.columns]
    dicts={}
    for sheet in ['Tablas1','Tablas2','Tablas3']:
        tab=pd.read_excel(book,sheet,header=None,dtype=str,keep_default_na=False).apply(lambda c:c.str.strip())
        for i in tab.index[tab[0].shift(-1).eq('Código')]:
            mapping={}
            for j in range(i+2,len(tab)):
                code,label=tab.loc[j,[0,1]]
                if not code and not label: break
                if code and not label: break
                if not label: break
                if code: mapping[code]=label
            dicts[(sheet,tab.loc[i,0])]=mapping
    audit=[]; clean={}; maps={}
    for c in raw:
        v=raw[c].str.strip(); m=dicts.get((design.loc[c,'Diccionario ubicado en la hoja…'],design.loc[c,'Diccionario de la variable']),{})
        maps[c]=m
        blank=v.eq(''); na=v.eq('NA'); ns=v.isin([k for k,l in m.items() if 'NS/NC' in l.upper()]); inap=v.isin([k for k,l in m.items() if 'NO APLICABLE' in l.upper()]); missing=blank|na|ns|inap
        # Algunas tablas solo documentan los códigos especiales, no enumeran los valores ordinarios.
        table=design.loc[c,'Diccionario de la variable']
        valid=v.isin(m)
        if table=='TAnio': valid |= pd.to_numeric(v,errors='coerce').between(1900,2019)&v.str.fullmatch(r'\d{4}')
        if table=='TNmEmpl': valid |= v.str.fullmatch(r'0[0-9]|10')
        if table=='TNPER': valid |= v.str.fullmatch(r'[0-5]')
        unknown=(~missing & ~valid) if m else pd.Series(False,index=v.index)
        clean[c]=v.mask(missing)
        audit.append({'variable':c,'descripcion':design.loc[c,'Descripción'],'tipo_INE':design.loc[c,'Tipo'],'diccionario':design.loc[c,'Diccionario de la variable'],'blancos':int(blank.sum()),'NA_literal':int(na.sum()),'NS_NC':int(ns.sum()),'no_aplicable_codificado':int(inap.sum()),'codigos_no_documentados':int(unknown.sum()),'ejemplos_no_documentados':', '.join(v[unknown].unique()[:10]),'nulos_total':int(missing.sum()),'pct_nulos':100*missing.mean()})
    dup=raw.duplicated().sum(); ids=raw.IDENT.duplicated().sum()
    print(tag,raw.shape,'duplicados exactos:',dup,'ID repetidos:',ids)
    assert ids==0 and dup==0, 'Revisar duplicados antes de continuar'
    return pd.DataFrame(clean),pd.DataFrame(audit),maps,design
G,ag,mg,dg=load('GRAD'); M,am,mm,dm=load('MAST')
audit=pd.concat([ag.assign(nivel='Grado'),am.assign(nivel='Máster')],ignore_index=True)
audit.to_csv(OUT/'auditoria_variables.csv',index=False)
print('Columnas comunes:',len(set(G)&set(M)))
print(audit.groupby('nivel')[['blancos','NA_literal','NS_NC','codigos_no_documentados']].sum())
# %% [markdown]
# ## 2. Selección comparable, tratamiento y feature engineering
# Se compara la misma definición y códigos en ambos diccionarios. Edad y sueldo son intervalos ordinales, no edades exactas ni euros. Idiomas está truncado en 5 o más; se conserva como ordinal discreta. Días cotizados son conteos observados de marzo, no duración anual. FACTOR es continuo y no es un predictor de la persona. No se imputan empleo, sueldo ni respuestas no aplicables. Para cada análisis se usan sus casos válidos y se indica el denominador.
# %%
cols=['IDENT','SEXO','EDAD','RAMA','T_UNIV','LUG_RES_PAIS','EST_M1','IDIOMAS','TRBPRN1','TR_SUELDO','TR_D21','TR_D20','SIT_PRO','JORNADA','TRABOC','ALSSM19','DIAS18','DIAS19','FACTOR']
for c in cols:
    assert mg[c]==mm[c],f'Diccionario distinto: {c}'

def prepare(raw,maps,nivel):
    d=raw[cols].copy(); d['nivel']=nivel; d['id_persona']=nivel+'_'+d.IDENT
    for c in cols:
        if maps[c]:
            d[c]=d[c].where(d[c].isin(maps[c]))
    for c in ['DIAS18','DIAS19','FACTOR']:
        d[c]=pd.to_numeric(d[c],errors='coerce')
    for c in ['DIAS18','DIAS19']:
        d[c]=d[c].where(d[c].between(1,31)&d[c].mod(1).eq(0)).astype('Int64')
    d['FACTOR']=d.FACTOR.where(d.FACTOR.gt(0)&np.isfinite(d.FACTOR))
    d['empleo']=d.TRBPRN1.map({'1':1,'2':0,'3':0}).astype('Int64')
    d['extranjero']=d.LUG_RES_PAIS.ne('01').where(d.LUG_RES_PAIS.notna()).astype('Int64')
    d['movilidad']=d.EST_M1.map({'1':1,'2':0}).astype('Int64')
    d['usa_conocimientos']=d.TR_D21.map({'1':1,'2':0}).astype('Int64')
    d['area_relacionada']=d.TR_D20.map({'1':1,'2':1,'3':0,'4':0}).astype('Int64')
    d['sueldo_1500']=d.TR_SUELDO.map({str(i):int(i>=4) for i in range(1,8)}).astype('Int64')
    d['idiomas']=pd.to_numeric(d.IDIOMAS,errors='coerce').astype('Int64')
    for c,label in [('SEXO','sexo'),('EDAD','edad'),('RAMA','rama'),('T_UNIV','universidad'),('TRBPRN1','situacion'),('TR_SUELDO','sueldo'),('SIT_PRO','situacion_profesional'),('TRABOC','ocupacion'),('JORNADA','jornada')]:
        keys=[k for k in maps[c] if 'NS/NC' not in maps[c][k]]
        d[label]=pd.Categorical(d[c].map(maps[c]),categories=[maps[c][k] for k in keys],ordered=c in ['EDAD','TR_SUELDO'])
    return d
# Check range violations before correction, and identify outliers separately from errors.
for n,r in zip(ORDER,[G,M]):
    print(n)
    for c in ['DIAS18','DIAS19','FACTOR']:
        v=pd.to_numeric(r[c],errors='coerce'); bad=(~v.between(1,31)|v.mod(1).ne(0)) if c!='FACTOR' else (~np.isfinite(v)|v.le(0))
        print(c,'no convertibles:',int((r[c].notna()&v.isna()).sum()),'fuera de dominio:',int((v.notna()&bad).sum()))
df=pd.concat([prepare(G,mg,'Grado'),prepare(M,mm,'Máster')],ignore_index=True)
assert df.id_persona.is_unique and df.empleo.notna().all() and df.FACTOR.notna().all()
print(df[cols+['empleo','idiomas']].isna().groupby(df.nivel).sum().T)
print(pd.crosstab(df.empleo,df.TR_SUELDO.isna()))
# %% [markdown]
# ## 3. Outliers: límites de dominio e IQR por nivel
# Un IQR de cero en días cotizados es esperable por la concentración en 31; una cotización parcial válida no es un error. Los factores elevados reflejan el diseño y deben conservarse. No se recortan pesos, ni se inventan salarios continuos a partir de intervalos abiertos.
# %%
rows=[]
for n,g in df.groupby('nivel',sort=False):
    for c in ['DIAS18','DIAS19','FACTOR']:
        v=g[c].dropna().astype(float); q1,q3=v.quantile([.25,.75]); iqr=q3-q1
        rows.append([n,c,len(v),v.min(),q1,v.median(),q3,v.max(),int(((v<q1-1.5*iqr)|(v>q3+1.5*iqr)).sum())])
outliers=pd.DataFrame(rows,columns=['nivel','variable','n','min','q1','mediana','q3','max','atipicos_IQR']); print(outliers.to_string(index=False));outliers.to_csv(OUT/'outliers.csv',index=False)
# %% [markdown]
# ## 4. EDA univariante y bivariante
# Las tasas ponderadas se calculan como suma de pesos de éxitos / suma de pesos de casos válidos. Se presentan también las tasas muestrales. Las gráficas de distribuciones y correlaciones numéricas son muestrales; las comparaciones de tasas y salarios son ponderadas.
# %%
def wmean(g,c):
    v=g[[c,'FACTOR']].dropna(); return float(np.average(v[c].astype(float),weights=v.FACTOR)) if len(v) else np.nan

def save(fig,name):
    fig.tight_layout(); fig.savefig(FIG/f'{name}.png',dpi=150,bbox_inches='tight'); plt.show(); plt.close(fig)

summary=[]
for n,g in df.groupby('nivel',sort=False):
    for c in ['empleo','extranjero','movilidad','usa_conocimientos','area_relacionada','sueldo_1500']:
        h=g if c in ['empleo','extranjero','movilidad'] else g[g.empleo.eq(1)]
        summary.append([n,c,int(h[c].count()),float(h[c].mean()),wmean(h,c)])
summary=pd.DataFrame(summary,columns=['nivel','indicador','n_valido','proporcion_muestral','proporcion_ponderada']); print(summary.to_string(index=False));summary.to_csv(OUT/'indicadores.csv',index=False)
print('Población elevada:',df.groupby('nivel').FACTOR.sum())
# Nulos seleccionados por nivel
sel=['EST_M1','IDIOMAS','TR_SUELDO','TR_D21','TR_D20','DIAS18','DIAS19','TRBPRN1']
fig,ax=plt.subplots(figsize=(9,4)); sns.heatmap(df[sel].isna().groupby(df.nivel).mean().T*100,annot=True,fmt='.1f',cmap='Blues',ax=ax,cbar_kws={'label':'% ausente'});ax.set(title='Ausencia de datos en variables seleccionadas',xlabel='',ylabel='');save(fig,'01_nulos')
fig,ax=plt.subplots(figsize=(8,4));sns.countplot(data=df,x='idiomas',hue='nivel',hue_order=ORDER,ax=ax);ax.set(title='Idiomas no maternos (5 = 5 o más)',xlabel='Número de idiomas',ylabel='Personas');save(fig,'02_idiomas')
fig,ax=plt.subplots(figsize=(8,4));sns.boxplot(data=df,x='nivel',y='DIAS19',order=ORDER,ax=ax);ax.set(title='Días cotizados en marzo 2019 (solo valores válidos)',xlabel='',ylabel='Días');save(fig,'03_dias')
fig,ax=plt.subplots(figsize=(8,4));sns.boxplot(data=df,x='nivel',y='FACTOR',order=ORDER,ax=ax);ax.set(title='Distribución del factor de elevación (no es renta)',xlabel='',ylabel='Factor');save(fig,'04_pesos')
# Cat-cat: situación laboral por nivel, ponderada
status=df.pivot_table(index='nivel',columns='situacion',values='FACTOR',aggfunc='sum',observed=True).reindex(ORDER);status=status.div(status.sum(axis=1),axis=0)*100;print(status)
fig,ax=plt.subplots(figsize=(8,4));status.plot.barh(stacked=True,ax=ax,color=['#247B88','#DC8B40','#9CA9B3']);ax.set(xlabel='% ponderado',ylabel='',title='Situación laboral actual');ax.legend(loc='lower center',bbox_to_anchor=(.5,-.35),ncol=3);save(fig,'05_situacion')
# Cat-cat: rama y empleo
rama=df.groupby(['rama','nivel'],observed=True).apply(lambda g:wmean(g,'empleo'),include_groups=False).unstack()*100;print(rama);rama.to_csv(OUT/'empleo_rama.csv')
fig,ax=plt.subplots(figsize=(9,4.5));rama[ORDER].plot.barh(ax=ax,color=['#247B88','#DC8B40']);ax.set(title='Tasa de empleo por rama de conocimiento',xlabel='% ponderado',ylabel='',xlim=(0,100));save(fig,'06_rama')
# Ordinal-cat: tramos salariales, solo ocupados con respuesta
occ=df[df.empleo.eq(1)].copy(); pay=occ.pivot_table(index='sueldo',columns='nivel',values='FACTOR',aggfunc='sum',observed=True);pay=pay.div(pay.sum(axis=0),axis=1)*100; print(pay)
fig,ax=plt.subplots(figsize=(9,4.7));pay[ORDER].plot.barh(ax=ax,color=['#247B88','#DC8B40']);ax.set(title='Sueldo neto mensual entre ocupados con respuesta',xlabel='% ponderado',ylabel='');save(fig,'07_sueldo')
# Num-num: ambos meses válidos; Pearson lineal, Spearman rangos (empates frecuentes)
pair=df[['DIAS18','DIAS19']].dropna().astype(float); pear=stats.pearsonr(pair.DIAS18,pair.DIAS19); spear=stats.spearmanr(pair.DIAS18,pair.DIAS19);print('n pares:',len(pair),'Pearson:',pear.statistic,'Spearman:',spear.statistic)
fig,ax=plt.subplots(figsize=(6,5));counts=pd.crosstab(pair.DIAS18.astype(int),pair.DIAS19.astype(int));sns.heatmap(np.log1p(counts),cmap='mako',ax=ax,cbar_kws={'label':'log(1 + frecuencia)'});ax.set(title='Días cotizados: marzo 2018 vs. marzo 2019',xlabel='Días 2019',ylabel='Días 2018');save(fig,'08_correlacion')
# Num-cat: días de cotización según situación laboral actual; no son simultáneos necesariamente
fig,ax=plt.subplots(figsize=(9,4));sns.boxplot(data=df,x='situacion',y='DIAS19',hue='nivel',hue_order=ORDER,ax=ax);ax.set(title='Días cotizados por situación laboral actual',xlabel='',ylabel='Días (marzo 2019)');save(fig,'09_num_cat')
# Movilidad, ajuste y sueldo
fig,ax=plt.subplots(figsize=(9,4));a=summary[summary.indicador.ne('empleo')].pivot(index='indicador',columns='nivel',values='proporcion_ponderada')*100;a=a.rename(index={'extranjero':'Reside fuera de España','movilidad':'Estudió en el extranjero','usa_conocimientos':'Usa conocimientos*','area_relacionada':'Área relacionada*','sueldo_1500':'Sueldo ≥ 1.500 €*'});a[ORDER].plot.barh(ax=ax,color=['#247B88','#DC8B40']);ax.set(title='Movilidad y calidad del empleo (* solo ocupados)',xlabel='% ponderado de respuestas válidas',ylabel='',xlim=(0,100));save(fig,'10_indicadores')
idi=df.groupby(['idiomas','nivel'],observed=True).apply(lambda g:wmean(g,'empleo'),include_groups=False).unstack()*100
fig,ax=plt.subplots(figsize=(8,4));idi[ORDER].plot(marker='o',ax=ax,color=['#247B88','#DC8B40']);ax.set(title='Empleo según idiomas declarados (5 = 5 o más)',xlabel='Idiomas no maternos',ylabel='% ponderado',ylim=(0,100));save(fig,'11_idiomas_empleo')
# %% [markdown]
# ## 5. Hipótesis: diferencia de inserción laboral
# H0: p_máster = p_grado. H1: p_máster ≠ p_grado. Alfa = 0,05. Se usa chi-cuadrado de independencia de Pearson sin corrección de continuidad sobre los recuentos reales (no las sumas de factores). Intervalo Newcombe y V de Cramér. Se supone independencia de observaciones y se verifica que frecuencias esperadas >= 5; sin estratos/conglomerados no se puede obtener inferencia de diseño completa. Se reporta aparte la diferencia ponderada como estimación descriptiva. Una regresión logística no ponderada explora ajuste por sexo, edad agrupada y rama; no prueba causalidad.
# %%
ct=pd.crosstab(df.nivel,df.empleo).reindex(ORDER)[[0,1]]; chi,p,dof,expected=stats.chi2_contingency(ct,correction=False);assert expected.min()>=5
xg,xm=ct.loc['Grado',1],ct.loc['Máster',1];ng,nm=ct.sum(axis=1);diff=xm/nm-xg/ng;lo,hi=confint_proportions_2indep(xm,nm,xg,ng,method='newcomb',compare='diff');v=np.sqrt(chi/ct.to_numpy().sum());print(ct,'\nEsperados:\n',expected);print(f'chi2={chi:.6f}, gl={dof}, p={p:.8g}, diferencia={diff*100:.4f} pp, IC95%=[{lo*100:.4f}, {hi*100:.4f}] pp, V={v:.6f}')
reg=df[['empleo','nivel','sexo','edad','rama']].dropna().copy();reg['empleo']=reg.empleo.astype(int);reg['master']=(reg.nivel=='Máster').astype(int);model=smf.logit('empleo ~ master + C(sexo) + C(edad) + C(rama)',data=reg).fit(disp=False);print(model.summary());or_master=np.exp(model.params['master']);or_ci=np.exp(model.conf_int().loc['master']);print('OR ajustada:',or_master,or_ci.tolist(),'p=',model.pvalues['master'])
import json
result={'chi2':chi,'p':p,'dof':dof,'expected_min':float(expected.min()),'diff_pp':100*diff,'ci_low_pp':100*lo,'ci_high_pp':100*hi,'cramer_v':v,'or':or_master,'or_low':or_ci.iloc[0],'or_high':or_ci.iloc[1],'or_p':model.pvalues['master'],'reg_n':int(model.nobs),'pearson':pear.statistic,'spearman':spear.statistic,'pair_n':len(pair),'weighted_pop':df.groupby('nivel').FACTOR.sum().to_dict(),'counts':ct.rename(columns=str).to_dict(),'status':status.to_dict(),'pay':pay.to_dict()}
(OUT/'resultados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=float))
ct.to_csv(OUT/'contingencia.csv');pd.DataFrame(expected,index=ct.index,columns=ct.columns).to_csv(OUT/'esperados.csv')
# %% [markdown]
# ## 6. Exportación y limitaciones
# Las muestras son de dos poblaciones educativas distintas (no necesariamente niveles máximos alcanzados ni grupos mutuamente excluyentes de personas). La independencia entre encuestas no puede verificarse con identificadores locales. Hay posibles diferencias de edad, rama, experiencia, selección y respuestas; el ajuste es parcial. Los indicadores de calidad del empleo solo representan a ocupados que responden. Los resultados de cotización solo corresponden a registros válidos de marzo. No se generalizan al mercado laboral actual.
# %%
df.to_csv(PROCESSED/'eilu_analitico.csv.gz',index=False,compression='gzip')
print('Resultados:', RESULTS.resolve(), 'Dataset:', PROCESSED.resolve())
