"""Página 3: Análisis temporal.

Profundiza la dimensión tiempo: serie histórica, estacionalidad mensual
(heatmap año × mes) y comparación de años pre y post pandemia.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.data_loader import load_consolidado, get_filtros_globales, aplicar_filtros
from app.components.ui import section_header

st.set_page_config(page_title="Análisis temporal", page_icon="📈", layout="wide")

st.title("Análisis temporal")
st.caption("Serie histórica, estacionalidad y comparativos año a año")
st.divider()

# Datos + filtros
df = load_consolidado()
filtros = get_filtros_globales(df)
df_filtrado = aplicar_filtros(df, filtros)

if df_filtrado.empty:
    st.warning("No hay datos para los filtros seleccionados.")
    st.stop()


# =====================================================================
# Serie histórica con media móvil
# =====================================================================
section_header(
    "Evolución mensual de visitantes",
    "Línea con suavizado de media móvil de 3 meses para resaltar tendencia",
)

mensual = (
    df_filtrado.groupby("fecha", as_index=False)["visitantes"].sum()
    .sort_values("fecha")
)
mensual["media_movil"] = mensual["visitantes"].rolling(window=3, min_periods=1).mean()

fig_serie = go.Figure()
fig_serie.add_trace(go.Bar(
    x=mensual["fecha"], y=mensual["visitantes"],
    name="Visitantes", marker_color="#AFA9EC",
))
fig_serie.add_trace(go.Scatter(
    x=mensual["fecha"], y=mensual["media_movil"],
    name="Media móvil (3m)", mode="lines",
    line=dict(color="#534AB7", width=2.5),
))
fig_serie.update_layout(
    height=380,
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    hovermode="x unified",
    legend=dict(orientation="h", y=1.05, x=0.7),
)
fig_serie.update_xaxes(showgrid=False)
fig_serie.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_serie, use_container_width=True)


# =====================================================================
# Heatmap de estacionalidad
# =====================================================================
section_header(
    "Heatmap de estacionalidad",
    "Identifica meses pico y meses de baja temporada de un vistazo",
)

heatmap_data = (
    df_filtrado.groupby(["anio", "mes"])["visitantes"].sum()
    .reset_index()
    .pivot(index="anio", columns="mes", values="visitantes")
)
nombres_mes = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
               "Jul", "Ago", "Set", "Oct", "Nov", "Dic"]
heatmap_data.columns = [nombres_mes[m - 1] for m in heatmap_data.columns]

fig_heat = px.imshow(
    heatmap_data,
    color_continuous_scale=["#FBEAF0", "#ED93B1", "#993556"],
    aspect="auto",
    labels=dict(x="Mes", y="Año", color="Visitantes"),
    height=320,
)
fig_heat.update_layout(margin=dict(l=0, r=0, t=10, b=0))
st.plotly_chart(fig_heat, use_container_width=True)


# =====================================================================
# Comparativo año a año (líneas superpuestas)
# =====================================================================
section_header(
    "Comparativo año a año",
    "Cada línea es un año; permite identificar patrones estacionales y rupturas",
)

df_comp = df_filtrado.groupby(["anio", "mes"], as_index=False)["visitantes"].sum()

fig_comp = px.line(
    df_comp, x="mes", y="visitantes", color="anio",
    labels={"mes": "Mes", "visitantes": "Visitantes", "anio": "Año"},
    height=380,
    color_discrete_sequence=px.colors.sequential.Plasma_r,
)
fig_comp.update_layout(
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    hovermode="x unified",
)
fig_comp.update_xaxes(
    tickmode="array",
    tickvals=list(range(1, 13)),
    ticktext=nombres_mes,
    showgrid=False,
)
fig_comp.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_comp, use_container_width=True)


# =====================================================================
# Insights cuantitativos automáticos
# =====================================================================
section_header("Insights detectados automáticamente", "Hallazgos derivados del dataset")

mes_pico = mensual.loc[mensual["visitantes"].idxmax()]
mes_valle = mensual.loc[mensual["visitantes"].idxmin()]

# Tasa de crecimiento anual compuesta (CAGR)
df_anual = df_filtrado.groupby("anio")["visitantes"].sum().sort_index()
cagr = None
if len(df_anual) >= 2 and df_anual.iloc[0] > 0:
    n_anios = len(df_anual) - 1
    cagr = ((df_anual.iloc[-1] / df_anual.iloc[0]) ** (1 / n_anios) - 1) * 100

col_a, col_b, col_c = st.columns(3)
with col_a:
    st.info(
        f"**Mes pico**\n\n"
        f"{mes_pico['fecha'].strftime('%B %Y')} con "
        f"{int(mes_pico['visitantes']):,} visitantes."
    )
with col_b:
    st.info(
        f"**Mes valle**\n\n"
        f"{mes_valle['fecha'].strftime('%B %Y')} con "
        f"{int(mes_valle['visitantes']):,} visitantes."
    )
with col_c:
    if cagr is not None:
        st.info(
            f"**Crecimiento anual compuesto**\n\n"
            f"{cagr:+.2f}% CAGR en el rango {df_anual.index.min()}–{df_anual.index.max()}."
        )
    else:
        st.info("**Crecimiento anual**\n\nDatos insuficientes en el rango actual.")
