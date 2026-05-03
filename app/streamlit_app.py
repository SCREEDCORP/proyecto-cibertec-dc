"""Machu Picchu Analytics — Data App

Entry point de la aplicación Streamlit. Streamlit detecta automáticamente
los archivos en `pages/` y arma la navegación lateral.

Ejecutar localmente:
    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# Permitir imports relativos al ejecutar desde la raíz
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data_loader import (
    load_consolidado, load_turismo,
    get_filtros_globales, aplicar_filtros,
)
from app.components.ui import kpi_row, format_compact, format_currency, section_header


# =====================================================================
# Configuración de página
# =====================================================================
st.set_page_config(
    page_title="Machu Picchu Analytics",
    page_icon="🏔️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =====================================================================
# Header
# =====================================================================
col_titulo, col_badge = st.columns([5, 1])
with col_titulo:
    st.title("Machu Picchu Analytics")
    st.caption("Pipeline automatizado de visitantes, tarifas y mercado emisor · 2019–2026")
with col_badge:
    st.markdown(
        "<div style='text-align:right; margin-top:18px;'>"
        "<span style='background:#E1F5EE; color:#085041; padding:4px 12px; "
        "border-radius:8px; font-size:12px;'>● Datos al día</span></div>",
        unsafe_allow_html=True,
    )

st.divider()


# =====================================================================
# Carga de datos + filtros globales
# =====================================================================
df = load_consolidado()
turismo = load_turismo()
filtros = get_filtros_globales(df)
df_filtrado = aplicar_filtros(df, filtros)

if df_filtrado.empty:
    st.warning("No hay datos para los filtros seleccionados. Ajusta los filtros en el sidebar.")
    st.stop()


# =====================================================================
# KPIs principales
# =====================================================================
total_visitantes = df_filtrado["visitantes"].sum()
ingreso_total_pen = df_filtrado["ingreso_estimado_pen"].sum()
tc_promedio = df_filtrado["tc_pen_promedio"].mean()
captura_promedio = df_filtrado["captura_mercado_pct"].mean()

# Variación YoY: comparar último año completo con el anterior
df_anual = df_filtrado.groupby("anio")["visitantes"].sum().sort_index()
yoy = None
if len(df_anual) >= 2:
    delta_pct = (df_anual.iloc[-1] - df_anual.iloc[-2]) / df_anual.iloc[-2] * 100
    yoy = f"{delta_pct:+.1f}% YoY"

if filtros["moneda"] == "USD":
    ingreso_display = format_currency(ingreso_total_pen / tc_promedio, "USD")
else:
    ingreso_display = format_currency(ingreso_total_pen, "PEN")

kpi_row([
    {"label": "Visitantes acumulados", "value": format_compact(total_visitantes), "delta": yoy},
    {"label": "Ingreso estimado", "value": ingreso_display},
    {"label": "TC promedio (PEN/USD)", "value": f"{tc_promedio:.3f}"},
    {"label": "Captura de mercado", "value": f"{captura_promedio:.1f}%",
     "help": "Visitantes a Machu Picchu como % del turismo receptivo total al Perú"},
])

st.markdown("")


# =====================================================================
# Gráfico 1: Visitantes mensuales por nacionalidad (apilado)
# =====================================================================
section_header(
    "Visitantes mensuales por nacionalidad",
    "Serie histórica con desagregación entre turistas extranjeros y nacionales",
)

df_grafico = df_filtrado.copy()
df_grafico["periodo"] = df_grafico["fecha"].dt.to_period("M").dt.to_timestamp()
df_grafico = df_grafico.groupby(["periodo", "nacionalidad"], as_index=False)["visitantes"].sum()

fig_visitantes = px.bar(
    df_grafico,
    x="periodo",
    y="visitantes",
    color="nacionalidad",
    color_discrete_map={"Extranjero": "#7F77DD", "Nacional": "#AFA9EC"},
    labels={"periodo": "Mes", "visitantes": "Visitantes"},
    height=380,
)
fig_visitantes.update_layout(
    barmode="stack",
    legend_title_text="",
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    hovermode="x unified",
)
fig_visitantes.update_xaxes(showgrid=False)
fig_visitantes.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_visitantes, use_container_width=True)


# =====================================================================
# Fila inferior: 2 columnas
# =====================================================================
col_izq, col_der = st.columns(2)

# --- Tarifa Adulto Extranjero en USD a lo largo del tiempo ---
with col_izq:
    section_header("Tarifa Adulto Ext. en USD", "Sensibilidad de la tarifa al tipo de cambio")
    df_tarifa_usd = (
        df_filtrado.groupby("fecha", as_index=False)["tarifa_referencial_usd"].first()
        .sort_values("fecha")
    )
    fig_tarifa = px.line(
        df_tarifa_usd, x="fecha", y="tarifa_referencial_usd",
        labels={"fecha": "", "tarifa_referencial_usd": "USD"},
        height=260,
    )
    fig_tarifa.update_traces(line_color="#1D9E75", line_width=2)
    fig_tarifa.update_layout(
        margin=dict(l=0, r=0, t=10, b=0),
        plot_bgcolor="white",
    )
    fig_tarifa.update_xaxes(showgrid=False)
    fig_tarifa.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
    st.plotly_chart(fig_tarifa, use_container_width=True)

# --- Top 5 países emisores ---
with col_der:
    section_header("Top 5 países emisores hacia Perú", "Acumulado en el período seleccionado")
    anio_min, anio_max = filtros["anios"]
    turismo_filtrado = turismo[turismo["anio"].between(anio_min, anio_max)]
    top_paises = (
        turismo_filtrado.groupby("pais_origen")["turistas"].sum()
        .sort_values(ascending=True)
        .tail(5)
    )
    fig_paises = px.bar(
        x=top_paises.values, y=top_paises.index, orientation="h",
        labels={"x": "Turistas", "y": ""}, height=260,
    )
    fig_paises.update_traces(marker_color="#D85A30")
    fig_paises.update_layout(margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="white")
    fig_paises.update_xaxes(showgrid=True, gridcolor="#F5F5F5")
    st.plotly_chart(fig_paises, use_container_width=True)


# =====================================================================
# Tabla detalle
# =====================================================================
with st.expander("Ver datos en formato tabla"):
    st.dataframe(
        df_filtrado.sort_values("fecha", ascending=False).head(50),
        use_container_width=True,
        hide_index=True,
    )

# Footer
st.markdown("")
st.caption(
    "Proyecto académico — Lenguaje de Ciencia de Datos II · CIBERTEC 2026-1 · "
    "Datos: MINCUL, MINCETUR, INEI, BCRP."
)
