"""Capa de datos compartida para la Data App."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st


def _find_processed_dir() -> Path:
    """Busca la carpeta data/processed/ probando varias ubicaciones.

    Streamlit Cloud y entornos locales pueden resolver __file__ y CWD
    distinto, así que probamos hasta encontrar el dataset principal.
    """
    candidatos = [
        Path(__file__).resolve().parents[1] / "data" / "processed",
        Path.cwd() / "data" / "processed",
        Path("/mount/src/proyecto-cibertec-dc/data/processed"),
        Path(__file__).resolve().parent.parent / "data" / "processed",
    ]
    for ruta in candidatos:
        if (ruta / "mapi_consolidado.parquet").exists():
            return ruta
    # Si nada funcionó, mostramos qué se intentó para depurar
    intentos = "\n".join([f"  - {c} (existe: {c.exists()})" for c in candidatos])
    raise FileNotFoundError(
        f"No se encontró data/processed/. Intentos:\n{intentos}\n"
        f"CWD: {Path.cwd()}\n__file__: {Path(__file__).resolve()}"
    )


PROCESSED_DIR = _find_processed_dir()


@st.cache_data(ttl=3600, show_spinner=False)
def load_consolidado() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED_DIR / "mapi_consolidado.parquet")
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def load_tarifas() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED_DIR / "tarifas_oficiales.parquet")


@st.cache_data(ttl=3600, show_spinner=False)
def load_exchange() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED_DIR / "exchange_rates.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def load_turismo() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED_DIR / "turismo_receptivo.parquet")


def get_filtros_globales(df: pd.DataFrame) -> dict:
    with st.sidebar:
        st.markdown("### Filtros")

        anios = sorted(df["anio"].unique())
        rango = st.select_slider(
            "Rango de años", options=anios, value=(anios[0], anios[-1]),
        )
        nacionalidad = st.multiselect(
            "Nacionalidad",
            options=df["nacionalidad"].unique().tolist(),
            default=df["nacionalidad"].unique().tolist(),
        )
        moneda = st.radio(
            "Moneda de visualización", options=["PEN", "USD"], horizontal=True,
        )

        st.markdown("---")
        st.caption(f"Última actualización: {df['fecha'].max().strftime('%Y-%m-%d')}")
        st.caption(f"Total registros: {len(df):,}")

    return {"anios": rango, "nacionalidad": nacionalidad, "moneda": moneda}


def aplicar_filtros(df: pd.DataFrame, filtros: dict) -> pd.DataFrame:
    anio_min, anio_max = filtros["anios"]
    return df[
        (df["anio"].between(anio_min, anio_max)) &
        (df["nacionalidad"].isin(filtros["nacionalidad"]))
    ].copy()
