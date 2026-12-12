"""Preprocesamiento de texto para el clasificador y motor heurístico."""

import re
from typing import List

URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.I)


def normalize(text: str) -> str:
    """Normaliza el texto: minúsculas, colapsa espacios, recorta."""
    return re.sub(r"\s+", " ", (text or "").casefold()).strip()


def tokens(text: str) -> List[str]:
    """Tokeniza el texto en palabras alfanuméricas (incluye acentos y ñ)."""
    return re.findall(r"[a-záéíóúñ0-9]+", normalize(text))


def extract_urls(text: str) -> List[str]:
    """Extrae URLs del texto (http/https/www)."""
    return URL_RE.findall(text or "")


def features_text(subject: str, body: str) -> str:
    """Combina asunto y cuerpo en un solo texto normalizado para el clasificador."""
    return normalize((subject or "") + " " + (body or ""))