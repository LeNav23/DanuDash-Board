"""DanuStore · dos tableros en Streamlit.

Tablero 1: Ventas e inventario (descriptivo, datos de 2024 y 2025).
Tablero 2: Plan de inventario por región (resultado del modelo Random Forest).

Correr: streamlit run app.py
"""
# ===================== 1. LIBRERÍAS =====================
from __future__ import annotations
import calendar
from hashlib import sha256          # revisa si el archivo de datos es el mismo
from html import escape             # limpia texto antes de ponerlo en HTML
from io import BytesIO              # lee el Excel subido desde la memoria
from pathlib import Path
import re

import math
import pandas as pd                          # tablas de datos
import plotly.graph_objects as go            # gráficas interactivas
import streamlit as st                       # la página web
import streamlit.components.v1 as components # para meter JavaScript
from modo_presentacion import SPOTLIGHT_JS

import importlib
import data_utils   # aquí viven las fórmulas de los KPIs
# En Streamlit Cloud, data_utils se queda viejo después de un cambio. Así se vuelve a cargar.
importlib.reload(data_utils)
from data_utils import (prepare_data,sales_window,subset,region_rotation,sold_out_products,
                        low_rotation_products,build_purchase_plan,
                        action_for_product,MONTH_NAMES,next_month,cut_history,REGION_SHORT,REGION_ORDER,
                        kpi_cards,rotation_status,STATUS_LABELS,prepare_plan,plan_kpis,forecast_vs_last_year,ACTION_ORDER)

# ===================== 2. CONFIGURACIÓN Y DISEÑO =====================
# Página ancha y con la barra lateral abierta.
st.set_page_config(page_title='DanuStore · Inventario y compras',page_icon='📦',layout='wide',initial_sidebar_state='expanded')
BASE=Path(__file__).resolve().parent
DEFAULT_BOOKS=('Base_final_v2.xlsx', 'Base_final.xlsx')
# Plan del modelo: ene–mar 2026 es el pronóstico; oct–dic 2025 fue la prueba.
PLAN_BOOKS=('Plan_ene_mar_2026.xlsx','Plan_RF_oct_dic_2025.xlsx')
BOOK_SNAPSHOT_HASHES={
    'Base_final_v2.xlsx': '75860ab833a29cccc68cf9ed8dc50c4f4f67f6e2ea0d415ef3eb3f5762013853',
    'Base_final.xlsx': '0825dd11fb572fb36a566f2a16343c3d2761017861b44e66260a5fb7751a687a',
}
# Colores: se ven bien en tema claro y oscuro.
BLUE='#6F9CF2'; MUTED='#8A97AB'; PURPLE='#A98BEB'
# Semáforo: rojo = sobra stock, verde = bien, amarillo = se queda corto.
STATUS_COLORS={'sobra':'#D9826F','ok':'#7FB38A','corto':'#D4A762'}
# Textos que se usan varias veces.
PAGE_SALES='Ventas e inventario'
UNIT_PCT_UNITS='% unidades'
COL_REGION='Región'
COL_SOLD='Vendidas'
COL_SUBCAT='Subcategoría'
COL_ACTION='Acción'
COL_FORECAST='Forecast de ventas'
COL_IDEAL='Stock ideal'
COL_OVERSTOCK='% Sobrestock'
COL_EXCESS='Excedente estimado'

# CSS: estilo de tarjetas, pestañas, filtros y tablas.
st.markdown('''<style>
/* Colores del tema oscuro y del tema claro. */
:root {--card:#172235;--line:#2B3B54;--grid:#4A5F80;--thead:#22304A;--muted:#A9B7CC;--good:#86BF8F;--bad:#E3836F;}
html.theme-light {--card:#FFFFFF;--line:#D3DBE7;--grid:#A9B6CA;--thead:#E8ECF2;--muted:#5A6880;--good:#3F8A55;--bad:#C0533D;}
[data-testid="stHeader"] {background:transparent;}
/* El header es invisible pero queda encima de las pestañas: deja pasar los clics, menos en sus botones. */
[data-testid="stHeader"], [data-testid="stHeader"] * {pointer-events:none;}
[data-testid="stHeader"] :is(button,a,[role="button"]), [data-testid="stHeader"] :is(button,a,[role="button"]) * {pointer-events:auto;}
/* Con la barra lateral cerrada, deja lugar al botón para abrirla. */
body:has([data-testid="stExpandSidebarButton"]) .st-key-page_tabs {padding-left:2.75rem;}
[data-testid="stSidebar"] {border-right:1px solid var(--line);}
.block-container {padding:.35rem 1rem 1.4rem;max-width:100%;}
/* Barra lateral: se quita casi todo el espacio vacío de arriba (franja del botón para cerrarla). */
[data-testid="stSidebarHeader"] {height:2rem;min-height:2rem;padding-top:.3rem;padding-bottom:0;}
[data-testid="stSidebarUserContent"] {padding-top:0;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:.5rem;}
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {gap:.5rem;}
h1 {font-size:2rem !important;font-weight:800 !important;letter-spacing:-0.025em;}
h2 {font-size:1.23rem !important;font-weight:700 !important;}
h3 {font-size:1.05rem !important;font-weight:700 !important;}
[data-testid="stMetric"] {background:var(--card);padding:10px 14px;border-radius:9px;border:1px solid var(--line);min-height:88px;}
[data-testid="stMetricLabel"] p {font-size:0.74rem;color:var(--muted);letter-spacing:0.055em;font-weight:700;text-transform:uppercase;}
[data-testid="stMetricValue"] {font-weight:800;}
[data-testid="stMetricDelta"] {font-size:0.72rem;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:var(--line);}
[data-testid="stTabs"] button {font-weight:700;}
.stDownloadButton button {border-radius:8px;}
[data-testid="stSelectbox"] label,[data-testid="stMultiSelect"] label {font-size:.75rem;font-weight:700;letter-spacing:.025em;}
[data-testid="stRadio"] label {font-size:.75rem;font-weight:700;}
/* Pestañas de tablero, tipo hojas de Excel: se esconde el círculo del radio. */
.st-key-page_tabs, .st-key-page_tabs [data-testid="stRadio"] {width:100% !important;}
.st-key-page_tabs [role="radiogroup"] {gap:4px;width:100%;border-bottom:1px solid var(--line);flex-wrap:wrap;}
.st-key-page_tabs [role="radiogroup"] label {margin:0 0 -1px;padding:7px 18px;background:transparent;border:1px solid transparent;border-top:3px solid transparent;border-radius:8px 8px 0 0;cursor:pointer;}
/* Dos selectores: Streamlit viejo y nuevo acomodan el círculo distinto. */
.st-key-page_tabs label > div:first-child, .st-key-page_tabs label div:has(+ [data-testid="stMarkdownContainer"]) {display:none;}
.st-key-page_tabs [role="radiogroup"] label p {font-size:.9rem;font-weight:700;color:var(--muted);}
.st-key-page_tabs [role="radiogroup"] label:hover {background:var(--card);}
.st-key-page_tabs [role="radiogroup"] label:has(input:checked) {background:var(--card);border-color:var(--line);border-top-color:#6F9CF2;border-bottom-color:var(--card);}
.st-key-page_tabs [role="radiogroup"] label:has(input:checked) p {color:inherit;}
.st-key-page_tabs [role="radiogroup"] label:has(input:focus-visible) p {text-decoration:underline;text-underline-offset:4px;}
footer {visibility:hidden;}
/* Tarjetas KPI. Colores cálidos y suaves: verde salvia = bueno, terracota = malo. */
.kpi-row {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.5rem;margin-bottom:16px;} /* compensa el -16px que Streamlit le pone al bloque */
.kpi {background:var(--card);border:1px solid var(--line);border-radius:9px;padding:9px 14px;}
.kpi-compare,.kpi-note {white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.kpi-label {font-size:.72rem;color:var(--muted);letter-spacing:.055em;font-weight:700;text-transform:uppercase;}
.kpi-unit {display:block;font-weight:500;text-transform:none;letter-spacing:0;opacity:.8;}
.kpi-value {font-size:1.9rem;font-weight:800;line-height:1.25;margin:2px 0;}
.kpi-compare {font-size:.84rem;}
.kpi-note {font-size:.74rem;color:var(--muted);margin-top:2px;}
.kpi-good {color:var(--good);font-weight:700;}
.kpi-bad {color:var(--bad);font-weight:700;}
.kpi-muted {color:var(--muted);}
@media (max-width:900px){.kpi-row{grid-template-columns:repeat(2,minmax(0,1fr));}}
/* Ventanitas de filtros: lista vertical angosta, como un menú, en vez de una fila larga. */
[data-testid="stPopoverBody"]:has([data-testid="stButtonGroup"]) {width:230px !important;min-width:230px !important;max-height:70vh;overflow-y:auto;}
[data-testid="stPopoverBody"] [data-testid="stElementContainer"]:has([data-testid="stButtonGroup"]),
[data-testid="stPopoverBody"] [data-testid="stButtonGroup"] {width:100% !important;}
[data-testid="stPopoverBody"] [data-testid="stButtonGroup"] [role="toolbar"] {flex-direction:column;flex-wrap:nowrap;align-items:stretch;gap:4px;width:100%;max-width:none !important;}
/* El script de abajo (SIDE_POPOVER_JS) pone la clase side-pop y la posición junto al botón. */
html.side-pop [data-testid="stPopoverBody"] {transform:translate(var(--pop-x),var(--pop-y)) !important;}
[data-testid="stPopoverBody"] [data-testid="stButtonGroup"] [role="toolbar"] button {width:100%;justify-content:flex-start;min-height:30px;padding:2px 12px;}
.notice{padding:0.55rem .8rem;background:var(--card);border:1px solid var(--line);border-radius:8px;color:var(--muted);font-size:.84rem;}
.sidebrand{font-size:1.1rem;font-weight:800;border-bottom:1px solid var(--line);padding:0 0 10px;margin:-1.75rem 2.5rem 8px 0;} /* sube a la fila del botón «« (que está a la derecha) */
.small-caption{font-size:.92rem;color:var(--muted);margin:0 0 18px;}
/* Tabla del plan (HTML): líneas más marcadas que las de st.dataframe y títulos en dos líneas. */
.plan-wrap {max-height:520px;overflow:auto;border:1px solid var(--grid);border-radius:8px;}
.plan-table {width:100%;border-collapse:separate;border-spacing:0;font-size:.86rem;}
.plan-table th {position:sticky;top:0;z-index:1;background:var(--thead);color:var(--muted);font-weight:600;
  text-align:center;vertical-align:bottom;line-height:1.2;padding:7px 8px;border-bottom:2px solid var(--grid);border-right:1px solid var(--grid);}
.plan-table td {padding:6px 8px;border-bottom:1px solid var(--grid);border-right:1px solid var(--grid);white-space:nowrap;}
.plan-table th:last-child, .plan-table td:last-child {border-right:none;}
.plan-table td.c {text-align:center;}
.plan-table td.good {color:var(--good);font-weight:700;} .plan-table td.bad {color:var(--bad);font-weight:700;}
.plan-table td.muted {color:var(--muted);}
/* Pedido y Sobrante en negritas: es lo que hay que hacer. */
.plan-table td.key {font-weight:700;font-size:.95rem;}
.plan-table th {cursor:pointer;user-select:none;} .plan-table th:hover {background:rgba(111,156,242,.18);}
.sort-arrow {display:inline-block;margin-left:3px;font-size:1em;color:#6F9CF2;}
.bar-cell {display:flex;align-items:center;gap:6px;} .bar-cell > span {font-size:.8rem;min-width:30px;text-align:right;}
.bar {flex:1;height:7px;border-radius:4px;background:var(--line);overflow:hidden;min-width:34px;}
.bar span {display:block;height:100%;background:#4F7BE0;border-radius:4px;}
.plan-table tbody tr:hover td {background:rgba(111,156,242,.10);}
/* Traslado: verbo con color (sale = naranja, llega = verde), unidades y regiones en negritas. */
.tr-out, .tr-in {font-weight:700;} .tr-out {color:#E0884A;} .tr-in {color:var(--good);}
.tr-n {font-weight:700;font-size:.95rem;} .tr-reg {font-weight:700;}
.plan-table td.wrap {white-space:normal;min-width:190px;max-width:240px;line-height:1.45;} .tr-part {white-space:nowrap;}
</style>''',unsafe_allow_html=True)


# JavaScript extra (se mete una sola vez):
# 1) detecta tema claro u oscuro, 2) abre los filtros a la derecha del botón,
# 3) ordena las tablas con clic en el encabezado.
SIDE_POPOVER_JS='''<script>
const doc = window.parent.document;
if (!doc.getElementById('side-pop-script-v2')) {
  const s = doc.createElement('script');
  s.id = 'side-pop-script-v2';
  s.textContent = `
    (function(){
      const root = document.documentElement;
      // Tema: si el fondo de la app es claro, se pone html.theme-light (el CSS cambia sus colores).
      function detectTheme(){
        const app = document.querySelector('.stApp') || document.body;
        const m = getComputedStyle(app).backgroundColor.match(/[0-9]+/g);
        if (!m) return;
        const lum = (0.299*m[0] + 0.587*m[1] + 0.114*m[2]) / 255;
        root.classList.toggle('theme-light', lum > 0.5);
      }
      detectTheme();
      setInterval(detectTheme, 500);
      function place(){
        const btn = document.querySelector('[data-testid="stPopover"] button[aria-expanded="true"]');
        const body = document.querySelector('[data-testid="stPopoverBody"]');
        if (!btn || !body) { root.classList.remove('side-pop'); return; }
        const r = btn.getBoundingClientRect();
        const h = body.offsetHeight;
        const y = Math.max(8, Math.min(r.top, window.innerHeight - h - 8));
        root.style.setProperty('--pop-x', (r.right + 12) + 'px');
        root.style.setProperty('--pop-y', y + 'px');
        root.classList.add('side-pop');
      }
      new MutationObserver(place).observe(document.body, {subtree:true, childList:true, attributes:true, attributeFilter:['aria-expanded']});
      window.addEventListener('resize', place);
      document.addEventListener('scroll', place, true);
    })();`;
  doc.head.appendChild(s);
}
// Ordenar tablas: 1er clic = menor a mayor, 2o clic = mayor a menor.
if (!doc.getElementById('table-sort-script-v1')) {
  const t = doc.createElement('script');
  t.id = 'table-sort-script-v1';
  t.textContent = `
    document.addEventListener('click', function(e){
      const th = e.target.closest('.plan-table th');
      if (!th) return;
      const table = th.closest('table'), tbody = table.tBodies[0];
      const col = [...th.parentNode.children].indexOf(th);
      const asc = th.dataset.dir !== 'asc';
      table.querySelectorAll('th').forEach(h => { h.dataset.dir=''; h.querySelector('.sort-arrow').textContent=''; });
      th.dataset.dir = asc ? 'asc' : 'desc';
      th.querySelector('.sort-arrow').textContent = asc ? '▲' : '▼';
      const key = td => td.dataset.v !== undefined ? td.dataset.v : td.innerText.trim();
      const rows = [...tbody.rows];
      const numeric = rows.every(r => r.cells[col].dataset.v !== undefined);
      rows.sort((a,b) => {
        const x = key(a.cells[col]), y = key(b.cells[col]);
        if (x === '' || y === '') return (x === '') - (y === '');
        const d = numeric ? parseFloat(x) - parseFloat(y) : x.localeCompare(y, 'es', {numeric:true});
        return asc ? d : -d;
      });
      rows.forEach(r => tbody.appendChild(r));
    });`;
  doc.head.appendChild(t);
}
</script>'''


# ===================== 3. FUNCIONES DE APOYO (formato) =====================
def compact(num, money=False):
    # Número corto: 5,380,000 → "5.38 M"
    if pd.isna(num): return '—'
    num=float(num); sign='$' if money else ''
    if abs(num)>=1_000_000_000:return f'{sign}{num/1_000_000_000:,.2f} mil M'
    if abs(num)>=1_000_000:return f'{sign}{num/1_000_000:,.2f} M'
    if abs(num)>=10_000:return f'{sign}{num/1_000:,.1f} mil'
    return f'{sign}{num:,.0f}'

def nice_ticks(lo, hi, min_ticks=3):
    """Marcas redondas para el eje Y (100k, 200k...). Siempre deja al menos 3."""
    top=10**math.ceil(math.log10(max(hi-lo,1)))
    steps=[m*10**e for e in range(int(math.log10(top)),-1,-1) for m in (5,2,1)]
    for step in steps:
        ticks=list(range(math.ceil(lo/step)*step,math.floor(hi/step)*step+1,step))
        if len(ticks)>=min_ticks: return ticks
    return ticks


def units_k(v):
    """Unidades en miles con "k": 900k, 1000k, 2.4k."""
    if abs(v)>=10_000: return f'{v/1000:.0f}k'
    if abs(v)>=1_000: return f'{v/1000:.1f}'.rstrip('0').rstrip('.')+'k'
    return f'{v:.0f}'


# ===================== 4. LECTURA Y CARGA DE DATOS =====================
# @st.cache_data guarda el resultado: el Excel se lee una vez, no en cada clic.
@st.cache_data(show_spinner=False)
def read_book(buf:bytes):
    return prepare_data(pd.read_excel(BytesIO(buf)))

@st.cache_data(show_spinner=False)
def load_default(book_path: Path, book_version: tuple[int, int]):
    workbook = book_path.read_bytes()
    # Si hay una copia .parquet del mismo archivo, se usa porque carga más rápido.
    snapshot = book_path.with_suffix('.parquet')
    if snapshot.is_file() and sha256(workbook).hexdigest() == BOOK_SNAPSHOT_HASHES.get(book_path.name):
        return prepare_data(pd.read_parquet(snapshot))
    return read_book(workbook)


@st.cache_data(show_spinner=False)
def read_plan(buf:bytes):
    return pd.read_excel(BytesIO(buf))


def load_plan(base):
    """Carga el Excel del plan que sale del modelo (Random Forest en Colab).
    Primero el archivo subido; si no hay, el de la carpeta data/."""
    if 'plan_upload' in st.session_state:
        name,buf=st.session_state['plan_upload']
        return name,prepare_plan(read_plan(buf),base)
    path=next((BASE/'data'/n for n in PLAN_BOOKS if (BASE/'data'/n).is_file()),None)
    return (path.name,prepare_plan(read_plan(path.read_bytes()),base)) if path else (None,None)


def html_table(d, spec):
    """Arma una tabla en HTML (permite títulos en dos líneas y números con coma).
    spec = lista de columnas: (columna, nombre, título, ayuda, tipo).
    El tipo dice cómo se ve la celda: texto, número, barra, color, etc."""
    def cell(v,kind):
        if kind=='delta':
            if pd.isna(v): return '<td class="c muted" data-v="">—</td>'
            cls='muted' if abs(v)<0.05 else ('good' if v>0 else 'bad')  # verde = subió, rojo = bajó
            return f'<td class="c {cls}" data-v="{v}">{v:+.1f} pts</td>'
        if kind=='bar':
            w=0 if pd.isna(v) else max(0,min(100,v))
            return (f'<td data-v="{w}"><div class="bar-cell"><div class="bar"><span style="width:{w:.0f}%"></span></div>'
                    f'<span>{w:.0f}%</span></div></td>')
        if kind=='key':  # negritas si hay algo que hacer, gris si es 0
            if pd.isna(v) or v==0: return '<td class="c muted" data-v="0">0</td>'
            return f'<td class="c key" data-v="{v}">{v:,.0f}</td>'
        if kind in ('num','signed'):
            if pd.isna(v): return '<td class="c" data-v="">—</td>'
            return f'<td class="c" data-v="{v}">{v:+,.0f}</td>' if kind=='signed' else f'<td class="c" data-v="{v}">{v:,.0f}</td>'
        if kind=='html':
            return f'<td class="wrap" data-v="{v[1]}">{v[0]}</td>'
        return f'<td class="{"c" if kind=="center" else ""}">{escape(str(v)) if pd.notna(v) else ""}</td>'
    # data-v = valor que usa el JavaScript para ordenar la columna.
    head=''.join(f'<th title="{escape((tip+" · " if tip else "")+"Clic para ordenar")}">{label}<span class="sort-arrow"></span></th>'
                 for _,_,label,tip,_ in spec)
    rows=''.join('<tr>'+''.join(cell(r[c],kind) for c,_,_,_,kind in spec)+'</tr>'
                 for r in d[[c for c,*_ in spec]].to_dict('records'))
    return f'<div class="plan-wrap"><table class="plan-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def _transfer_parts(txt):
    """'Ciudad de México (258); Sureste (88)' → [('CDMX',258),('Sureste',88)]."""
    out=[]
    for name,n in re.findall(r'([^;()]+?)\s*\((\d+)\)',txt or ''):
        out.append((REGION_SHORT.get(name.strip(),name.strip()),int(n)))
    return sorted(out,key=lambda x:-x[1])  # la región que más mueve primero


def transfer_html(envia,envia_a,recibe,recibe_de):
    """Traslado en palabras: 'Manda 900 uds a CDMX' o 'Recibe 346 uds de Sur'."""
    reg=lambda r:f'<span class="tr-reg">{escape(r)}</span>'
    num=lambda n:f'<span class="tr-n">{n:,.0f} uds</span>'
    if envia>0:
        parts=_transfer_parts(envia_a)
        if len(parts)==1: return f'<span class="tr-out">↗ Manda</span> {num(envia)} a {reg(parts[0][0])}'
        return f'<span class="tr-out">↗ Manda</span> {num(envia)}<br>'+' · '.join(f'<span class="tr-part">{n:,} a {reg(r)}</span>' for r,n in parts)
    if recibe>0:
        parts=_transfer_parts(recibe_de)
        if len(parts)==1: return f'<span class="tr-in">↘ Recibe</span> {num(recibe)} de {reg(parts[0][0])}'
        return f'<span class="tr-in">↘ Recibe</span> {num(recibe)}<br>'+' · '.join(f'<span class="tr-part">{n:,} de {reg(r)}</span>' for r,n in parts)
    return ''


# ===================== 5. GRÁFICAS =====================
def empty_fig(title=None):
    # Si el filtro deja todo vacío, se muestra un aviso en vez de una gráfica rota.
    fig=go.Figure()
    fig.add_annotation(text='Sin información para los filtros seleccionados',xref='paper',yref='paper',x=.5,y=.5,showarrow=False,font_color=MUTED)
    fig.update_layout(height=295,xaxis_visible=False,yaxis_visible=False)
    return style_fig(fig)


def style_fig(fig,height=285,margins=None):
    # Mismo estilo para todas las gráficas: fondo transparente, leyenda arriba, cuadrícula gris.
    fig.update_layout(height=height,margin=margins or dict(l=12,r=10,t=18,b=16),
      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
      font=dict(size=12),
      legend=dict(orientation='h',yanchor='bottom',y=1.01,xanchor='right',x=1,font=dict(size=11)),
      hovermode='closest')
    fig.update_xaxes(showgrid=False,zeroline=False)
    fig.update_yaxes(zeroline=False,gridcolor='rgba(120,135,160,0.45)',gridwidth=1)
    return fig


def chart_region(d):
    # Barras: % de rotación por región, con color de semáforo.
    r=region_rotation(d)
    if r.empty:return empty_fig()
    r=r.assign(short=r.region.map(lambda x:REGION_SHORT.get(x,x)),status=r.rotation.map(rotation_status))
    fig=go.Figure()
    # Una serie por color, así la leyenda explica el semáforo.
    for status in ('corto','ok','sobra'):
        s=r[r.status==status]
        fig.add_trace(go.Bar(x=s.short,y=s.rotation,name=STATUS_LABELS[status],marker_color=STATUS_COLORS[status],
            text=[f'{v:.1f}%' for v in s.rotation],textposition='outside',customdata=s.region,
            hovertemplate='%{customdata}: %{y:.1f}% de su stock se vendió<extra></extra>'))
    fig.update_xaxes(categoryorder='array',categoryarray=r.short.tolist())
    fig.update_yaxes(title='Rotación (%)',range=[0,max(55,r.rotation.max()*1.2)],ticksuffix='%')
    fig=style_fig(fig,height=330)
    fig.update_layout(barmode='overlay',legend=dict(font=dict(size=10),x=-0.1,xanchor='left',itemwidth=30,entrywidth=0))
    return fig


def chart_months(d):
    # Líneas: stock contra unidades vendidas, mes por mes.
    if d.empty:return empty_fig()
    # Se agrupa por fecha (año + mes) para no juntar enero 2024 con enero 2025.
    m=d.groupby('date',as_index=False)[['stock','units_sold']].sum().sort_values('date')
    many_years=m.date.dt.year.nunique()>1
    labels=[f'{MONTH_NAMES[t.month]}<br>{t.year}' if many_years and (i==0 or t.month==1 or len(m)<=12) else MONTH_NAMES[t.month]
            for i,t in enumerate(m.date)]
    hover=[f'{MONTH_NAMES[t.month]} {t.year}' for t in m.date]
    pos=list(range(len(m)))
    fig=go.Figure()
    for col,name,color in (('stock','Stock',BLUE),('units_sold','Unidades vendidas',PURPLE)):
        fig.add_trace(go.Scatter(x=pos,y=m[col],mode='lines+markers',name=name,line=dict(color=color,width=3),marker=dict(size=6),
            customdata=hover,hovertemplate='%{customdata}: %{y:,.0f} uds<extra>'+name+'</extra>'))
    # Con más de 12 meses solo se escribe cada 3 meses (si no, no caben).
    show=[i for i,t in enumerate(m.date) if len(m)<=12 or t.month%3==1]
    fig.update_xaxes(tickmode='array',tickvals=show,ticktext=[labels[i] for i in show],range=[-0.5,len(m)-0.5],title=None)
    fig.update_yaxes(title='Unidades',tickformat='~s')
    return style_fig(fig,height=330)


# ===================== 6. TARJETAS KPI =====================
def delta_html(value, unit='%', good_when_up=True, suffix=''):
    """Flecha + número con color: verde si es bueno para el negocio, rojo si es malo."""
    if value is None: return f'<span class="kpi-muted">Sin dato para comparar</span>'
    if abs(value)<0.05: return f'<span class="kpi-muted">● Sin cambio {suffix}</span>'
    up=value>0
    cls='kpi-good' if up==good_when_up else 'kpi-bad'
    arrow='▲' if up else '▼'
    return f'<span class="{cls}">{arrow} {abs(value):.1f}{unit}</span> <span class="kpi-muted">{suffix}</span>'


def big_delta(v, good_when_up=True):
    """Número grande de cambio con flecha y color (verde = bueno para el negocio)."""
    if v is None: return '<span class="kpi-muted">—</span>'
    cls='kpi-good' if (v>0)==good_when_up else 'kpi-bad'
    return f'<span class="{cls}">{"▲" if v>0 else "▼"} {abs(v):.1f}%</span>'


def kpi_card(label, unit, value_html, compare_html, note, tip):
    return (f'<div class="kpi" title="{tip}"><div class="kpi-label">{label}<span class="kpi-unit">{unit}</span></div>'
            f'<div class="kpi-value">{value_html}</div><div class="kpi-compare">{compare_html}</div></div>')


def render_kpi_cards(k):
    """Las 4 tarjetas del tablero descriptivo. Los números vienen de kpi_cards() en data_utils."""
    if k is None:
        st.warning('No hay datos para el año y los meses elegidos.'); return
    y,last=k['year'],k['last']
    mlast,mprev=MONTH_NAMES[last],MONTH_NAMES[k['prev_m']]
    period='todo el año' if len(k['months'])==12 else ', '.join(MONTH_NAMES[m] for m in k['months']) if len(k['months'])<=3 else f'{len(k["months"])} meses'

    def uds(n):  # arriba de 1 millón se abrevia para que quepa
        return f'{n/1e6:.2f} M' if n>=1e6 else f'{n:,.0f}'

    cards=[
        kpi_card('Ventas vs año anterior',UNIT_PCT_UNITS,big_delta(k['yoy']),
                 f'{uds(k["sales"])} vs {uds(k["sales_ly"])} uds ({y-1})' if k['sales_ly'] else f'{uds(k["sales"])} uds',
                 period.capitalize() if k['yoy'] is not None else f'Sin datos de {y-1}',
                 'Unidades vendidas del periodo contra los mismos meses del año anterior. Verde = vendimos más.'),
        kpi_card('Ventas vs mes anterior',UNIT_PCT_UNITS,big_delta(k['mom']),
                 f'{mlast}: {uds(k["sales_last"])} vs {mprev}: {uds(k["sales_prev_month"])} uds' if k['sales_prev_month'] else f'{mlast}: {uds(k["sales_last"])} uds',
                 f'{mlast} {y} vs {mprev} {k["prev_y"]}' if k['mom'] is not None else 'Sin mes anterior en la base',
                 'Unidades vendidas del último mes elegido contra el mes inmediato anterior. Verde = vendimos más.'),
        kpi_card('Rotación de inventario','% vendido',f'{k["rotation"]:.1f}%',
                 delta_html(k['rotation_delta'],' pts',True,f'vs {y-1}'),
                 f'De cada 100 piezas se vendieron {k["rotation"]:.0f}',
                 'Unidades vendidas ÷ stock del periodo. Más alto = el inventario se mueve más rápido.'),
        kpi_card('Valor del inventario disponible','$ precio de lista',compact(k['unsold'],True),
                 delta_html(k['unsold_change'],'%',False,f'vs {mlast} {y-1}'),
                 f'Foto de {mlast} {y}',
                 'Lo que queda disponible al cierre del último mes elegido: (stock − vendidas) × precio de lista. No es costo. Más alto = más dinero parado (rojo si sube).'),
    ]
    st.markdown('<div class="kpi-row">'+''.join(cards)+'</div>',unsafe_allow_html=True)


def title_bar(title,subtitle):
    st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:flex-end">'
                f'<div><h1 style="margin:0;padding:0;line-height:1.15">{title}</h1>'
                f'<div class="small-caption">{subtitle}</div></div></div>',unsafe_allow_html=True)


# ===================== 4b. CARGA DE LA BASE (sigue de la sección 4) =====================
def remember_upload(widget_key, state_key):
    """Guarda el archivo subido en session_state para no volver a pedirlo."""
    f=st.session_state.get(widget_key)
    if f is not None:
        st.session_state[state_key]=(f.name,f.getvalue())


def load_base():
    """Orden: archivo subido en esta sesión > copia local en data/ > pedirlo una sola vez."""
    if 'base_upload' in st.session_state:
        name,buf=st.session_state['base_upload']
        return name,read_book(buf)
    data_dir=BASE/'data'
    book_path=next((data_dir/name for name in DEFAULT_BOOKS if (data_dir/name).is_file()), None)
    if book_path is None:
        return None,None
    book_stat=book_path.stat()
    return book_path.name,load_default(book_path,(book_stat.st_mtime_ns,book_stat.st_size))


# Aquí empieza la página. Si algo falla al leer, se muestra el error y se detiene.
try:
    source_name,df=load_base()
except Exception as exc:
    st.error(f'No se pudo cargar la base: {exc}')
    st.session_state.pop('base_upload',None)
    st.stop()

try:
    plan_name,plan_df=load_plan(df) if df is not None else (None,None)
except Exception as exc:
    st.error(f'No se pudo cargar el plan: {exc}')
    st.session_state.pop('plan_upload',None)
    plan_name,plan_df=None,None

if df is None:
    # Sin base: se pide subir el Excel (solo la primera vez).
    _,mid,_=st.columns([1,1.4,1])
    with mid:
        st.markdown('<h2 style="margin-top:12vh">DanuStore</h2>',unsafe_allow_html=True)
        st.file_uploader('Sube la base de ventas e inventario (Base_final_v2.xlsx)',type=['xlsx'],
                         key='base_first',on_change=remember_upload,args=('base_first','base_upload'))
        st.caption('Solo se pide una vez. Después puedes cambiarla desde la barra lateral.')
    st.stop()
if df.empty:
    st.warning('La base de datos no contiene registros válidos.')
    st.stop()

# ===================== 7. LAYOUT: PESTAÑAS Y FILTROS =====================
# Pestañas para cambiar de tablero. Es un st.radio; el CSS le da forma de pestaña.
page=st.radio('Tablero',[PAGE_SALES,'Plan de inventario por región'],key='page_tabs',
              horizontal=True,label_visibility='collapsed')

with st.sidebar:
    st.markdown('<div class="sidebrand">DanuStore</div>',unsafe_allow_html=True)

    # Cada filtro es un botón que abre una ventanita (popover) con opciones (pills).
    # Lo elegido se guarda en st.session_state. Cada clic vuelve a correr el script
    # y las gráficas se actualizan con los filtros nuevos.
    # filter_gen: "Quitar filtros" cambia este número y así todos los filtros quedan vacíos.
    st.session_state.setdefault('filter_gen',0)
    def fkey(name):
        return f'{name}_{st.session_state.filter_gen}'
    FILTER_NAMES=('region','cat','subcat','month_des','act','fc_years','year','plan_month')
    # Así un filtro no se pierde al cambiar de pestaña.
    for name in FILTER_NAMES:
        if fkey(name) in st.session_state:
            st.session_state[fkey(name)]=st.session_state[fkey(name)]

    def picked(key, fmt=str, todos='Todas'):
        # Texto del botón: "Todas", "CDMX, MTY" o "3 elegidas".
        sel=st.session_state.get(fkey(key)) or []
        if not sel: return todos
        if len(sel)<=2: return ', '.join(fmt(s) for s in sel)
        return f'{len(sel)} elegidas'

    def multi_filter(title, options, key, fmt=str, todos='Todas'):
        # Varias opciones. Si no eliges nada = sin filtro.
        with st.popover(f'{title}: {picked(key,fmt,todos)}',use_container_width=True):
            return st.pills(title,options,selection_mode='multi',key=fkey(key),format_func=fmt,label_visibility='collapsed')

    def single_filter(title, options, key, default, fmt=str):
        # Solo UNA opción. Si se quita, regresa al valor por defecto.
        k=fkey(key)
        if st.session_state.get(k) not in options: st.session_state[k]=default
        with st.popover(f'{title}: {fmt(st.session_state[k])}',use_container_width=True):
            value=st.pills(title,options,selection_mode='single',key=k,format_func=fmt,label_visibility='collapsed')
        return default if value is None else value

    all_years=sorted(df.year.unique().tolist())
    year_options=[str(y) for y in all_years]+['Ambos']
    st.session_state.setdefault(fkey('year'),year_options[-2])
    if page==PAGE_SALES:
        with st.popover(f'Año: {st.session_state[fkey("year")] or year_options[-2]}',use_container_width=True):
            year_choice=st.segmented_control('Año',year_options,key=fkey('year'),label_visibility='collapsed') or year_options[-2]
    else:
        year_choice=year_options[-2]  # el plan no tiene filtro de año
    sel_years=all_years if year_choice=='Ambos' else [int(year_choice)]
    region_options=sorted(df.region.unique().tolist(),key=lambda r:REGION_ORDER.index(r) if r in REGION_ORDER else 99)
    sel_regions=multi_filter(COL_REGION,region_options,'region',fmt=lambda r:REGION_SHORT.get(r,r))
    categories=sorted(df.category_es.unique().tolist())
    sel_cats=multi_filter('Categoría',categories,'cat')
    visible_subcats=sorted(df[df.category_es.isin(sel_cats)].subcategory.unique().tolist() if sel_cats else df.subcategory.unique().tolist())
    # Filtros conectados: solo se ven las subcategorías de la categoría elegida.
    if fkey('subcat') in st.session_state:
        st.session_state[fkey('subcat')]=[s for s in (st.session_state[fkey('subcat')] or []) if s in visible_subcats]
    sel_subcats=multi_filter(COL_SUBCAT,visible_subcats,'subcat')
    if page==PAGE_SALES:
        sel_months=multi_filter('Mes',list(range(1,13)),'month_des',fmt=lambda m:MONTH_NAMES[m],todos='Todos')
    else:
        # Meses que predijo el modelo (ene–mar 2026).
        plan_months=sorted(plan_df.mes_num.unique().astype(int).tolist()) if plan_df is not None else [1,2,3]
        plan_month=single_filter('Mes del plan',plan_months,'plan_month',plan_months[0],fmt=lambda m:MONTH_NAMES[m])
        sel_actions=multi_filter(COL_ACTION,ACTION_ORDER,'act',todos='Todas')
        # "Comparar con": pone en gris los mismos 12 meses de años anteriores.
        if plan_df is not None:
            end_y,end_m=plan_df[['year','mes_num']].astype(int).sort_values(['year','mes_num']).iloc[-1]
        else:
            end_y,end_m=all_years[-1]+1,3
        def window_label(k):
            first=pd.Period(year=end_y-k,month=end_m,freq='M')-11
            return f'{MONTH_NAMES[first.month]} {first.year} – {MONTH_NAMES[end_m]} {end_y-k}'
        past_windows=[k for k in range(1,end_y-all_years[0]+1)
                      if (pd.Period(year=end_y-k,month=end_m,freq='M')-11).year>=all_years[0]]
        comp_years=multi_filter('Comparar con',past_windows,'fc_years',fmt=window_label,todos='Ninguno')
    def reset_filters():
        # Botón "Quitar filtros": borra lo elegido y cambia filter_gen.
        old=st.session_state.filter_gen
        for k in FILTER_NAMES:
            st.session_state.pop(f'{k}_{old}',None)
        st.session_state.filter_gen=old+1
    st.button('Quitar filtros',use_container_width=True,on_click=reset_filters)
    st.divider()
    # Botón para subir otra base u otro plan.
    with st.popover('⚙ Cambiar archivos',use_container_width=True):
        st.file_uploader('Base de ventas e inventario (.xlsx)',type=['xlsx'],key='base_new',
                         on_change=remember_upload,args=('base_new','base_upload'))
        st.file_uploader('Plan del modelo (.xlsx)',type=['xlsx'],key='plan_new',
                         on_change=remember_upload,args=('plan_new','plan_upload'))
    st.caption(f'Fuente: {source_name}'+(f' · {plan_name}' if page!=PAGE_SALES and plan_name else ''))
    components.html(SIDE_POPOVER_JS,height=0)
    # Modo presentación: solo si la liga trae ?presentar=1 (se avanza con las flechas).
    if st.query_params.get('presentar')=='1':
        components.html(SPOTLIGHT_JS,height=0)

# Lista vacía = sin filtro (None).
regions=sel_regions or None
cats=sel_cats or None
subs=sel_subcats or None

# ===================== 8. TABLERO 1: VENTAS E INVENTARIO (descriptivo) =====================
if page==PAGE_SALES:
    months=sorted(sel_months) or None
    # subset() aplica todos los filtros; todas las gráficas usan este mismo "data".
    data=subset(df,sel_years,regions,cats,subs,months)
    title_bar(PAGE_SALES,'Análisis descriptivo de ventas, inventario y rotación por región y producto')
    if data.empty:st.warning('No hay registros para los filtros seleccionados.');st.stop()
    k=kpi_cards(subset(df,None,regions,cats,subs),max(sel_years),months)
    render_kpi_cards(k)
    # Layout: 2 columnas arriba (gráficas) y 2 abajo (tablas).
    a,b=st.columns([1,1.05],gap='small')
    with a:
        with st.container(border=True):
            st.subheader('Rotación por región')
            st.plotly_chart(chart_region(data),use_container_width=True,config={'displayModeBar':False})
    with b:
        with st.container(border=True):
            st.subheader('Comparación ventas contra stock por mes')
            st.plotly_chart(chart_months(data),use_container_width=True,config={'displayModeBar':False})
    a,b=st.columns(2,gap='small')
    with a:
        with st.container(border=True):
            st.subheader('Top 10 que vendieron todo su stock')
            # Los 10 con más meses vendiendo todo, de más a menos vendidas.
            sold=sold_out_products(data).head(10).sort_values('units_sold',ascending=False)
            sold=sold.assign(Región=sold.region.map(lambda r:REGION_SHORT.get(r,r)))
            sold=sold.rename(columns={'product_name':'Producto','months_sold_out':'Meses con todo vendido','units_sold':COL_SOLD})
            st.markdown(html_table(sold,[('Producto','Producto','Producto','','text'),
                                         (COL_REGION,COL_REGION,COL_REGION,'','center'),
                                         (COL_SOLD,'Vendidas (uds)','Vendidas<br>(uds)','','num')]),unsafe_allow_html=True)
    with b:
        with st.container(border=True):
            st.subheader('Top 10 menor rotación y bajas ventas')
            low=low_rotation_products(data,n=10,base=subset(df,sel_years,regions,cats,subs))
            last_d=data.date.max()
            prev_lbl=MONTH_NAMES[last_d.month-1] if last_d.month>1 else None
            delta_help=(f'Puntos de rotación de {MONTH_NAMES[last_d.month]} contra {prev_lbl} {last_d.year}' if prev_lbl
                        else 'Enero no tiene mes anterior en el mismo año')
            low=low.rename(columns={'product_name':'Producto','subcategory':COL_SUBCAT,'rotation':'% de rotación','delta':'Cambio (pts)','units_sold':COL_SOLD})
            # Ordenada de menor a mayor rotación.
            st.markdown(html_table(low,[('Producto','Producto','Producto','De los 20 que menos rotan, los 10 que menos venden','text'),
                                        (COL_SUBCAT,COL_SUBCAT,COL_SUBCAT,'','center'),
                                        (COL_SOLD,'Vendidas (uds)','Vendidas<br>(uds)','','num'),
                                        ('Cambio (pts)','Δ mes anterior','Δ mes<br>anterior',delta_help,'delta'),
                                        ('% de rotación','Rotación','Rotación','','bar')]),unsafe_allow_html=True)
    
# ===================== 9. TABLERO 2: PLAN DE INVENTARIO (modelo ML) =====================
# El Random Forest se entrena en Colab y guarda sus resultados en un Excel (el "plan").
# Aquí se lee ese Excel, se filtra y se muestra: KPIs, gráfica de forecast y tabla de acciones.
else:
    title_bar('Plan de inventario por región','Plan de inventario para cada producto en cada región, de acuerdo con el pronóstico de ventas')
    if plan_df is None:
        _,mid,_=st.columns([1,1.4,1])
        with mid:
            st.file_uploader('Sube el plan del modelo (Plan_ene_mar_2026.xlsx)',type=['xlsx'],key='plan_first',
                             on_change=remember_upload,args=('plan_first','plan_upload'))
            st.caption('Es el Excel que genera el notebook del Random Forest. Solo se pide una vez.')
        st.stop()
    # Filtros sobre el plan: mes, región, categoría y subcategoría.
    p=plan_df[plan_df.mes_num==plan_month]
    if regions: p=p[p.region.isin(regions)]
    if cats: p=p[p.category_es.isin(cats)]
    if subs: p=p[p.subcategory.isin(subs)]
    if p.empty:
        st.warning('No hay registros para los filtros seleccionados.');st.stop()
    k=plan_kpis(p)
    is_forecast='disponible' in plan_df  # True = plan de meses futuros (2026)
    fy=forecast_vs_last_year(p,subset(df,None,regions,cats,subs))
    mname=f'{MONTH_NAMES[plan_month]} {int(p.year.iloc[0])}'
    # 4 KPIs del plan: forecast vs año anterior, trasladar, descuento, pedido sugerido.
    cards=[
        kpi_card('Forecast vs año anterior',UNIT_PCT_UNITS,big_delta(fy['change']),
                 f'{fy["forecast"]:,.0f} vs {fy["last_year"]:,.0f} uds ({MONTH_NAMES[fy["month"]]} {fy["year"]-1})' if fy['last_year']
                 else f'{fy["forecast"]:,.0f} uds',
                 '','Forecast del modelo para '+mname+' contra las ventas reales del mismo mes del año anterior. Verde = se espera vender más.'),
        kpi_card('Trasladar a otra región','producto-región',f'{k["Trasladar a otra región"]["n"]:,}',
                 (f'{compact(k["traslado_uds"])} uds · {compact(k["Trasladar a otra región"]["valor"],True)} inmovilizados'
                  if k['traslado_uds'] else f'{compact(k["Trasladar a otra región"]["valor"],True)} inmovilizados'),
                 '','Sobra stock aquí y al mismo producto le falta en otra región: se manda allá antes de pedir a China. Valor a precio de lista.'),
        kpi_card('Descuento','producto-región',f'{k["Aplicar descuento a la prenda"]["n"]:,}',
                 f'{compact(k["Aplicar descuento a la prenda"]["valor"],True)} inmovilizados',
                 '','Sobra stock y ninguna otra región lo necesita: promover o dar descuento para recuperar el dinero. Valor a precio de lista.'),
        kpi_card('Pedido sugerido','unidades',compact(k['pedido']),
                 (f'{compact(k["traslado_uds"])} uds menos gracias a traslados' if k['traslado_uds']
                  else f'{k["Reabastecer stock"]["n"]:,} producto-región por pedir'),
                 '','Unidades a pedir a China para llegar al stock recomendado en '+mname+', después de los traslados. El disponible es estimado: '
                 'enero parte de lo que sobró en diciembre 2025 y cada mes de lo que sobra del anterior.')
        if is_forecast else
        kpi_card('Reabastecer','producto-región',f'{k["Reabastecer stock"]["n"]:,}',
                 'Riesgo de agotado',
                 '','Producto-región con stock por debajo de lo recomendado.'),
    ]
    st.markdown('<div class="kpi-row">'+''.join(cards)+'</div>',unsafe_allow_html=True)

    with st.container(border=True):
        st.subheader('Comparación ventas contra forecast por mes')
        # 12 meses (abr 2025 – mar 2026): línea azul = ventas reales, línea morada = forecast del modelo.
        hist=subset(df,None,regions,cats,subs)
        pf=plan_df
        if regions: pf=pf[pf.region.isin(regions)]
        if cats: pf=pf[pf.category_es.isin(cats)]
        if subs: pf=pf[pf.subcategory.isin(subs)]
        periods=pd.period_range(end=pd.Period(year=int(end_y),month=int(end_m),freq='M'),periods=12,freq='M')
        pos_of={pr:i for i,pr in enumerate(periods)}
        fc=pf.groupby(['year','mes_num'],as_index=False)['ventas_esperadas'].sum()
        fc['pos']=[pos_of.get(pd.Period(year=int(y),month=int(m),freq='M')) for y,m in zip(fc.year,fc.mes_num)]
        fc=fc.dropna(subset=['pos']).sort_values('pos')
        fc_start=int(fc.pos.min()) if len(fc) else 12
        fc_lbl=lambda y,m:f'{MONTH_NAMES[m]} {y}'
        fig=go.Figure()
        shown_y=[]
        for i,kk in enumerate(sorted(comp_years or [])):  # líneas grises de "Comparar con"
            h=sales_window(hist,int(end_y)-kk,int(end_m)); shown_y+=h.units_sold.tolist()
            fig.add_trace(go.Scatter(x=h.pos,y=h.units_sold,mode='lines+markers',name=f'Ventas reales {window_label(kk)}',
                customdata=[fc_lbl(y,m) for y,m in zip(h.year,h.mes_num)],
                line=dict(color=MUTED,width=2),marker=dict(size=5),opacity=max(0.85-0.25*i,0.35),
                hovertemplate='%{customdata}: %{y:,.0f} uds<extra></extra>'))
        # Ventas reales solo antes del forecast.
        cur=sales_window(hist,int(end_y),int(end_m)); cur=cur[cur.pos<fc_start]; shown_y+=cur.units_sold.tolist()
        real_lbl=f'{fc_lbl(cur.year.iloc[0],cur.mes_num.iloc[0])} – {fc_lbl(cur.year.iloc[-1],cur.mes_num.iloc[-1])}' if len(cur) else ''
        fig.add_trace(go.Scatter(x=cur.pos,y=cur.units_sold,mode='lines+markers',name=f'Ventas reales {real_lbl}',
            customdata=[fc_lbl(y,m) for y,m in zip(cur.year,cur.mes_num)],
            line=dict(color=BLUE,width=3),hovertemplate='%{customdata}: %{y:,.0f} uds<extra></extra>'))
        if len(fc):
            shown_y+=fc.ventas_esperadas.tolist()
            if len(cur):  # une el último mes real con el primer mes pronosticado
                fig.add_trace(go.Scatter(x=[cur.pos.iloc[-1],fc.pos.iloc[0]],y=[cur.units_sold.iloc[-1],fc.ventas_esperadas.iloc[0]],
                    mode='lines',line=dict(color=PURPLE,width=3,dash='dot'),showlegend=False,hoverinfo='skip'))
            fc_name=f'{fc_lbl(int(fc.year.iloc[0]),int(fc.mes_num.iloc[0]))} – {fc_lbl(int(fc.year.iloc[-1]),int(fc.mes_num.iloc[-1]))}'
            fig.add_trace(go.Scatter(x=fc.pos,y=fc.ventas_esperadas,mode='lines+markers+text',name=f'Forecast del modelo {fc_name}',
                customdata=[fc_lbl(int(y),int(m)) for y,m in zip(fc.year,fc.mes_num)],
                line=dict(color=PURPLE,width=3,dash='dot'),marker=dict(color=PURPLE,size=11,symbol='diamond'),
                text=[units_k(v) for v in fc.ventas_esperadas],textfont=dict(size=14),
                textposition=['bottom center' if i==0 else 'top center' for i in range(len(fc))],
                hovertemplate='%{customdata}: %{y:,.0f} uds (forecast)<extra></extra>'))
            # Línea roja: aquí termina lo real y empieza el pronóstico.
            fig.add_vline(x=fc_start-0.5,line_color='#F16363',line_dash='dash',line_width=1.6)
        fig=style_fig(fig,height=300)
        # Ejes grandes y en negritas para que se lean bien.
        ticks=[f'{MONTH_NAMES[pr.month]}<br>{pr.year}' if i==0 or pr.month==1 else MONTH_NAMES[pr.month] for i,pr in enumerate(periods)]
        fig.update_xaxes(title=dict(text='<b>Mes</b>',font=dict(size=18)),tickfont=dict(size=16),
                         tickmode='array',tickvals=list(range(12)),ticktext=ticks,range=[-0.4,11.6])
        # Eje Y en miles: 800k, 900k, 1000k.
        y_lo,y_hi=min(shown_y)*0.93,max(shown_y)*1.07
        if y_hi-y_lo<1: y_lo,y_hi=y_lo-1,y_hi+1
        y_ticks=nice_ticks(y_lo,y_hi)
        fig.update_yaxes(title=dict(text='<b>Unidades</b>',font=dict(size=18)),tickfont=dict(size=16),range=[y_lo,y_hi],
                         tickmode='array',tickvals=y_ticks,ticktext=[units_k(v) for v in y_ticks])
        st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})

    # Tabla de acciones: primero los traslados más grandes, luego por acción y dinero parado.
    shown=p if not sel_actions else p[p.accion.isin(sel_actions)]
    shown=(shown.assign(_vol=shown[['envia','recibe']].max(axis=1))
                .sort_values(['_vol','accion','valor_inmovilizado'],ascending=[False,True,False]).drop(columns='_vol'))
    shown=shown.assign(Región=shown.region.map(lambda r:REGION_SHORT.get(r,r)),
                       traslado_html=[(transfer_html(e,ea,r,rd),max(e,r)) for e,ea,r,rd in zip(shown.envia,shown.envia_a,shown.recibe,shown.recibe_de)])
    # Columnas de la tabla. Plan 2026: con pedido y traslado. Plan de prueba 2025: con stock real.
    if is_forecast:
        spec=[('product_name','Producto','Producto','', 'text'),
              ('Región',COL_REGION,COL_REGION,'', 'center'),
              ('stock','Stock disponible','Stock<br>disponible','Estimado: lo que sobró del mes anterior (enero: sobrante de diciembre 2025).','num'),
              ('ventas_esperadas','Ventas esperadas','Ventas<br>esperadas','Forecast del modelo para este mes.','num'),
              ('stock_recomendado','Stock ideal','Stock<br>ideal','Ventas esperadas + colchón de seguridad de la región.','num'),
              ('sobra','Sobrante','Sobrante','Lo que sigue sobrando después del traslado: va a descuento.','key'),
              ('pedido','Pedido','Pedido','Lo que hay que pedir a China para este mes, después de los traslados.','key'),
              ('accion',COL_ACTION,COL_ACTION,'', 'text'),
              ('traslado_html','Traslado entre regiones','Traslado entre<br>regiones','Manda = esta región le pasa lo que le sobra a otra. Recibe = le llega lo que le sobra a otra región (así se pide menos a China).','html')]
    else:
        spec=[('product_name','Producto','Producto','', 'text'),
              ('Región',COL_REGION,COL_REGION,'', 'center'),
              ('stock','Stock actual','Stock<br>actual','','num'),
              ('ventas_esperadas','Ventas esperadas','Ventas<br>esperadas','Forecast del modelo para este mes.','num'),
              ('stock_recomendado','Stock ideal','Stock<br>ideal','Ventas esperadas + colchón de seguridad de la región.','num'),
              ('diferencia','Sobra (+) / Falta (−)','Sobra (+) /<br>Falta (−)','','signed'),
              ('accion',COL_ACTION,COL_ACTION,'', 'text')]
    with st.container(border=True):
        coltitle,download=st.columns([3,1],vertical_alignment='center')
        with coltitle:st.subheader('Plan de acciones por producto y región')
        with download:  # botón para bajar el plan en CSV
            csv=shown.assign(traslado_html=shown.traslado)[[c for c,*_ in spec]].rename(columns={c:full for c,full,*_ in spec})
            st.download_button('Descargar plan CSV',data=csv.to_csv(index=False).encode('utf-8-sig'),
                               file_name=f'DanuStore_plan_{int(p.year.iloc[0])}_{plan_month:02d}.csv',mime='text/csv',use_container_width=True)
        if shown.empty:  # sin filas: se avisa en vez de dejar la tabla vacía
            st.info(f'No hay productos con la acción «{" / ".join(sel_actions)}» en {mname} con estos filtros.')
        else:
            st.markdown(html_table(shown,spec),unsafe_allow_html=True)
