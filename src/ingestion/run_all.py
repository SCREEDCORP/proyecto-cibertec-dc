"""Orquestador de la fase de ingesta.

Ejecuta todas las fuentes en orden y reporta éxito/fracaso de cada una.
Uso: python -m src.ingestion.run_all
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.utils.logger import log
from src.ingestion import api_exchange, scraper_tuboleto, loader_visitantes, loader_inei

PIPELINE = [
    ("Tipo de cambio (Frankfurter API)",   api_exchange.main),
    ("Tarifas oficiales (tuboleto.cultura.pe)", scraper_tuboleto.main),
    ("Visitantes Machu Picchu (MINCUL)",   loader_visitantes.main),
    ("Turismo receptivo (INEI)",           loader_inei.main),
]


def run_all() -> int:
    """Ejecuta todas las fuentes. Retorna número de fuentes exitosas."""
    log.info("=" * 60)
    log.info("INICIANDO PIPELINE DE INGESTA")
    log.info("=" * 60)

    exitosas = 0
    inicio_total = time.time()

    for nombre, fn in PIPELINE:
        log.info(f"▶ Ejecutando: {nombre}")
        inicio = time.time()
        try:
            fn()
            elapsed = time.time() - inicio
            log.info(f"✓ {nombre} OK ({elapsed:.2f}s)")
            exitosas += 1
        except Exception as exc:
            log.error(f"✗ {nombre} FALLÓ: {exc}")

    elapsed_total = time.time() - inicio_total
    log.info("=" * 60)
    log.info(f"INGESTA COMPLETA: {exitosas}/{len(PIPELINE)} fuentes | {elapsed_total:.2f}s")
    log.info("=" * 60)
    return exitosas


if __name__ == "__main__":
    n = run_all()
    sys.exit(0 if n == len(PIPELINE) else 1)
