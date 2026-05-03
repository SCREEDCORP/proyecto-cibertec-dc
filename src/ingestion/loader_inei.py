"""Ingesta de turismo receptivo (INEI / Migraciones).

Fuente original: INEI - Estadísticas de Turismo Receptivo
(https://www.inei.gob.pe/estadisticas/indice-tematico/tourism/)
y Superintendencia Nacional de Migraciones.

Este loader procesa un archivo CSV con la cantidad de turistas
internacionales que ingresaron al Perú por país de origen y mes.
Como demostración del componente "ingesta desde archivos" del pipeline,
se genera un CSV semilla en data/raw/ que luego se procesa.

Salida: data/raw/turismo_receptivo.parquet
Esquema: anio (int), mes (int), pais_origen (str), turistas (int)
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.utils.logger import log

CSV_SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "turismo_receptivo_inei.csv"
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "turismo_receptivo.parquet"

# Top mercados emisores hacia Perú (porcentaje aproximado, fuente MINCETUR)
PAISES_ORIGEN = {
    "Chile":          0.20,
    "Estados Unidos": 0.18,
    "Ecuador":        0.10,
    "Colombia":       0.08,
    "España":         0.07,
    "Argentina":      0.06,
    "Brasil":         0.05,
    "México":         0.04,
    "Francia":        0.04,
    "Alemania":       0.03,
    "Reino Unido":    0.03,
    "Otros":          0.12,
}

# Volumen anual total de turistas internacionales al Perú (orden de magnitud
# coherente con cifras públicas: ~4.4M en 2019, fuerte caída 2020, recuperación).
VOLUMEN_TOTAL_ANUAL = {
    2019: 4_372_000, 2020:   897_000, 2021:   444_000, 2022: 2_009_000,
    2023: 2_530_000, 2024: 3_189_000, 2025: 3_540_000, 2026: 3_600_000,
}

# Estacionalidad mensual (turistas suelen llegar más en jul-ago y nov-dic)
ESTACIONALIDAD_PERU = {
    1: 0.95, 2: 0.85, 3: 0.85, 4: 0.95, 5: 0.95, 6: 1.00,
    7: 1.30, 8: 1.20, 9: 0.95, 10: 1.00, 11: 1.05, 12: 0.95,
}


def generate_seed_csv(path: Path = CSV_SEED_PATH, seed: int = 7) -> Path:
    """Genera un CSV semilla con datos de turismo receptivo.

    Esto simula el output de exportación del portal del INEI.
    En producción este archivo se reemplazaría por el CSV oficial descargado.
    """
    rng = np.random.default_rng(seed)
    rows = []

    for anio, total_anual in VOLUMEN_TOTAL_ANUAL.items():
        for mes in range(1, 13):
            if anio == date.today().year and mes > date.today().month:
                continue

            estac = ESTACIONALIDAD_PERU[mes]
            total_mes = (total_anual / 12) * estac

            for pais, share in PAISES_ORIGEN.items():
                ruido = rng.uniform(-0.10, 0.10)
                turistas = int(total_mes * share * (1 + ruido))
                rows.append({"anio": anio, "mes": mes, "pais_origen": pais, "turistas": turistas})

    df = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    log.info(f"CSV semilla generado: {path.relative_to(path.parents[2])} ({len(df)} filas)")
    return path


def load_csv(path: Path = CSV_SEED_PATH) -> pd.DataFrame:
    """Carga el CSV de turismo receptivo, validando esquema básico."""
    if not path.exists():
        log.warning(f"{path.name} no existe; generando semilla.")
        generate_seed_csv(path)

    df = pd.read_csv(path)
    expected = {"anio", "mes", "pais_origen", "turistas"}
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"Columnas faltantes en CSV: {missing}")

    log.info(f"CSV cargado: {len(df):,} filas | {df['anio'].min()}-{df['anio'].max()}")
    return df


def save_raw(df: pd.DataFrame, path: Path = OUTPUT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", compression="snappy", index=False)
    log.info(f"Guardado en {path.relative_to(path.parents[2])}")
    return path


def main() -> None:
    df = load_csv()
    save_raw(df)
    top = df.groupby("pais_origen")["turistas"].sum().sort_values(ascending=False).head(5)
    log.info(f"Top 5 países emisores (acumulado):\n{top}")


if __name__ == "__main__":
    main()
