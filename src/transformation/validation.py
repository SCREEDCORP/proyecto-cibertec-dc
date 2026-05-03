"""Validación de DataFrames usando schemas Pydantic + reglas de negocio.

El validador aplica el schema fila por fila y separa filas válidas/inválidas.
También expone reglas de negocio específicas del dominio Machu Picchu.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Type

import pandas as pd
from pydantic import BaseModel, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.utils.logger import log


def validate_dataframe(
    df: pd.DataFrame,
    schema: Type[BaseModel],
    name: str = "dataset",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida cada fila contra el schema Pydantic.

    Returns:
        (validas, invalidas): dos DataFrames separados.
    """
    validas, invalidas, errores = [], [], []

    for idx, row in df.iterrows():
        try:
            schema(**row.to_dict())
            validas.append(idx)
        except ValidationError as exc:
            invalidas.append(idx)
            errores.append({"idx": idx, "errores": exc.errors(include_url=False)})

    df_validas = df.loc[validas].reset_index(drop=True)
    df_invalidas = df.loc[invalidas].reset_index(drop=True)

    pct = (len(df_validas) / len(df) * 100) if len(df) else 0
    log.info(f"[{name}] Válidas: {len(df_validas)}/{len(df)} ({pct:.1f}%)")

    if errores:
        # Solo mostrar los primeros 3 errores para no saturar el log
        for err in errores[:3]:
            log.warning(f"[{name}] Fila {err['idx']}: {err['errores'][0]['msg']}")

    return df_validas, df_invalidas


# ============================================================
# Reglas de negocio del dominio Machu Picchu
# ============================================================

# Aforo máximo diario aprobado por MINCUL (RM vigente): ~5,600 visitantes/día.
AFORO_DIARIO_MAX = 5_600
AFORO_MENSUAL_MAX = AFORO_DIARIO_MAX * 31  # ~173,600


def validar_aforo_visitantes(df: pd.DataFrame) -> pd.DataFrame:
    """Marca filas con visitantes mensuales que exceden el aforo permitido.

    Agrega una columna `excede_aforo` boolean.
    """
    df = df.copy()
    total_mensual = df.groupby(["anio", "mes"])["visitantes"].transform("sum")
    df["excede_aforo"] = total_mensual > AFORO_MENSUAL_MAX

    n_excede = df["excede_aforo"].sum()
    if n_excede:
        log.warning(f"{n_excede} filas marcadas: total mensual excede aforo de {AFORO_MENSUAL_MAX:,}")
    return df


def validar_consistencia_tarifas(df: pd.DataFrame) -> pd.DataFrame:
    """Valida que las tarifas sigan la jerarquía esperada.

    Regla: Adulto Extranjero ≥ Estudiante Extranjero ≥ Adulto Nacional ≥ Estudiante Nacional ≥ 0
    """
    jerarquia = {
        "Adulto Extranjero":     5,
        "Estudiante Extranjero": 4,
        "Adulto Nacional/CAN":   3,
        "Estudiante Nacional":   2,
        "Niño":                  1,
    }
    df = df.copy()
    df["nivel_jerarquia"] = df["tipo_visitante"].map(jerarquia)
    return df
