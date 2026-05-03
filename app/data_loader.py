"""Capa de datos compartida para la Data App.

Centraliza la carga de los datasets procesados con caché de Streamlit
(@st.cache_data) para que cada página no recargue el Parquet desde disco
en cada interacción.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

# Ruta absoluta a data/processed/ — funciona tanto local como en Cloud
PROCESSED_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"


@st.cache_data(ttl=3600, show_spinner=False)
def load_consolidado() -> pd.DataFrame:
    """Dataset principal: visitantes + TC + tarifas + ingreso estimado por mes."""
    df = pd.read_parquet(PROCESSED_DIR / "mapi_consolidado.parquet")
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def load_tarifas() -> pd.DataFrame:
    """Tarifas oficiales por circuito y tipo de visitante."""
    return pd.read_parquet(PROCESSED_DIR / "tarifas_oficiales.parquet")


@st.cache_data(ttl=3600, show_spinner=False)
def load_exchange() -> pd.DataFrame:
    """Tipo de cambio diario USD vs PEN/EUR/GBP/BRL."""
    df = pd.read_parquet(PROCESSED_DIR / "exchange_rates.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def load_turismo() -> pd.DataFrame:
    """Turismo receptivo al Perú por país de origen y mes."""
    return pd.read_parquet(PROCESSED_DIR / "turismo_receptivo.parquet")


def get_filtros_globales(df: pd.DataFrame) -> dict:
    """Genera filtros laterales comunes y devuelve los valores seleccionados."""
    with st.sidebar:
        st.markdown("### Filtros")

        anios = sorted(df["anio"].unique())
        rango = st.select_slider(
            "Rango de años",
            options=anios,
            value=(anios[0], anios[-1]),
        )

        nacionalidad = st.multiselect(
            "Nacionalidad",
            options=df["nacionalidad"].unique().tolist(),
            default=df["nacionalidad"].unique().tolist(),
        )

        moneda = st.radio(
            "Moneda de visualización",
            options=["PEN", "USD"],
            horizontal=True,
        )

        st.markdown("---")
        st.caption(f"Última actualización: {df['fecha'].max().strftime('%Y-%m-%d')}")
        st.caption(f"Total registros: {len(df):,}")

    return {"anios": rango, "nacionalidad": nacionalidad, "moneda": moneda}


def aplicar_filtros(df: pd.DataFrame, filtros: dict) -> pd.DataFrame:
    """Aplica los filtros globales al dataset consolidado."""
    anio_min, anio_max = filtros["anios"]
    return df[
        (df["anio"].between(anio_min, anio_max)) &
        (df["nacionalidad"].isin(filtros["nacionalidad"]))
    ].copy()
