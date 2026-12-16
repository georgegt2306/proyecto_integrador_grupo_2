# Inserción laboral de titulados universitarios — EILU 2019

Análisis académico de grado y máster (cohorte 2013–2014), 43.134 observaciones. Limpieza con diccionarios del INE, EDA, chi-cuadrado y regresión logística.

## Resultados

Tasa de empleo ponderada: grado 86,09 %, máster 87,31 %. Diferencia aproximada de 1,21 puntos porcentuales. Contraste convencional no ponderado: p ≈ 1,59 × 10⁻⁸; V de Cramér ≈ 0,027. Asociación pequeña, no causal.

![Situación laboral](results/figures/05_situacion.png)

## Reproducción

Usar Python 3.11–3.13. Descargar los archivos de [EILU 2019, INE](https://www.ine.es/dyngs/INEbase/es/operacion.htm?c=Estadistica_C&cid=1254736176991&idp=1254735573113&menu=resultados&secc=1254736195339), apartado Microdatos, año 2019, fichero de microdatos y diseño de registro. También puedes utilizar los cuatro archivos originales del trabajo. Colocarlos así:

```
data/raw/EILU_GRAD_2019.csv
data/raw/EILU_MAST_2019.csv
data/dictionary/dr_EILU_GRAD_2019.xlsx
data/dictionary/dr_EILU_MAST_2019.xlsx
```

El código espera CSV separados por tabulaciones. Los cuatro archivos de entrada y los microdatos derivados se excluyen de Git por defecto.

Desde la raíz del repositorio:

```bash
python -m venv .venv
```

Activar en Windows PowerShell: `.venv\Scripts\Activate.ps1`; en macOS/Linux: `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python src/analisis_eilu.py
```

Alternativa: `python -m jupyter notebook` y abrir `notebooks/analisis_eilu.ipynb`, ejecutar todas las celdas. Las salidas existentes del notebook corresponden al análisis original (se ha actualizado la última celda de exportación).

## Estructura

- `src/`: script completo.
- `notebooks/`: notebook con resultados.
- `data/raw/`, `data/dictionary/`: archivos originales locales.
- `data/processed/`: dataset limpio generado.
- `results/figures/`: 11 gráficos.
- `results/tables/`: tablas y estadísticas.
- `docs/`: informe y presentación.

## Fuente y limitaciones

Fuente: INE, www.ine.es — Encuesta de Inserción Laboral de Titulados Universitarios, 2019. Elaboración propia; la exactitud de los resultados derivados es responsabilidad de los autores. Las estimaciones descriptivas usan FACTOR; la inferencia convencional no incorpora el diseño muestral complejo. Encuesta observacional, sin causalidad ni extrapolación al mercado actual.

Completar los nombres de los integrantes del equipo antes de entregar.
