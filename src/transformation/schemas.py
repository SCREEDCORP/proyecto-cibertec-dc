"""Schemas Pydantic para validar la integridad de los datos.

Cada fuente tiene un schema estricto. La validación se aplica fila por fila
durante la transformación; las filas inválidas se reportan y se descartan.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ExchangeRateRow(BaseModel):
    """Tipo de cambio diario."""
    date: date
    base: str = Field(min_length=3, max_length=3)
    currency: str = Field(min_length=3, max_length=3)
    rate: float = Field(gt=0, lt=10000, description="Tipo de cambio positivo y razonable")


class TarifaRow(BaseModel):
    """Tarifa oficial de un circuito."""
    circuito: str = Field(min_length=3)
    categoria: str
    tipo_visitante: str
    tarifa_pen: float = Field(ge=0, le=500, description="Tarifa entre 0 y 500 PEN")
    vigencia_desde: date
    fuente: str

    @field_validator("tipo_visitante")
    @classmethod
    def validar_tipo(cls, v: str) -> str:
        permitidos = {"Adulto Extranjero", "Adulto Nacional/CAN", "Estudiante Extranjero",
                      "Estudiante Nacional", "Niño"}
        if v not in permitidos:
            raise ValueError(f"tipo_visitante no permitido: {v}")
        return v


class VisitanteRow(BaseModel):
    """Visitante mensual a Machu Picchu."""
    anio: int = Field(ge=2015, le=2030)
    mes: int = Field(ge=1, le=12)
    fecha: date
    nacionalidad: Literal["Nacional", "Extranjero"]
    visitantes: int = Field(ge=0, le=500_000, description="Aforo razonable mensual")
    fuente: str


class TurismoRow(BaseModel):
    """Turismo receptivo al Perú por país de origen."""
    anio: int = Field(ge=2015, le=2030)
    mes: int = Field(ge=1, le=12)
    pais_origen: str = Field(min_length=3)
    turistas: int = Field(ge=0)
