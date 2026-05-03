"""Logger central del proyecto.

Usa loguru para tener logs estructurados y coloreados durante la ingesta
y la transformación. Los módulos importan `log` desde aquí.
"""
import sys
from pathlib import Path
from loguru import logger

LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
LOG_DIR.mkdir(exist_ok=True)

logger.remove()
logger.add(
    sys.stdout,
    level="INFO",
    format="<green>{time:HH:mm:ss}</green> | <level>{level:<8}</level> | <cyan>{module}</cyan> - {message}",
)
logger.add(
    LOG_DIR / "pipeline.log",
    level="DEBUG",
    rotation="5 MB",
    retention=3,
    encoding="utf-8",
)

log = logger
