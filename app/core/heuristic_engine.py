"""Motor heurístico de detección de phishing/spam basado en reglas y Trie."""

from typing import List, Tuple
from app.core.preprocessing import tokens, extract_urls
from app.structures.trie import Trie

# Palabras clave por categoría de riesgo
URGENT = {
    'urgente', 'inmediatamente', 'suspendida', 'bloqueada',
    'hoy', 'ahora', '24 horas', 'último aviso',
}
# "confirmar" removido: palabra legítima común ("gracias por confirmar", "confirmar cita")
# "verificar" mantenido pero con word-boundary en analyze_heuristics
CREDENTIALS = {
    'contraseña', 'contrasena', 'credenciales', 'verificar',
    'iniciar sesión', 'inicio de sesión', 'datos bancarios',
}
# Palabras que indican confirmación legítima (acción completada, no solicitada)
# Si aparecen junto a CREDENTIALS, reducen la severidad
CREDENTIALS_CONFIRMATION = {
    'actualizado', 'actualizada', 'cambiado', 'cambiada', 'modificado', 'modificada',
    'completado', 'completada', 'realizado', 'realizada', 'confirmado', 'confirmada',
    'correctamente', 'exitosamente', 'con éxito',
}
PROMO = {
    'descuento', 'oferta', 'gratis', 'ganaste', 'premio',
    'promoción', 'promocion', 'compra ahora',
}
SHORTENERS = ('bit.ly', 'tinyurl.com', 't.co', 'is.gd', 'cutt.ly')


Signal = dict  # {'type', 'description', 'score', 'severity'}


import re


def _word_match(text: str, word: str) -> bool:
    """Verifica si word aparece como palabra completa en text (case-insensitive)."""
    # Word boundary regex: \b al inicio y final, escapando caracteres especiales
    pattern = r'\b' + re.escape(word) + r'\b'
    return re.search(pattern, text, re.IGNORECASE) is not None


def analyze_heuristics(subject: str, body: str, trie: Trie) -> Tuple[int, List[Signal], List[str], List[str]]:
    """
    Analiza el correo con reglas heurísticas y Trie.

    Args:
        subject: Asunto del correo.
        body: Cuerpo del correo.
        trie: Trie con patrones de amenaza activos.

    Returns:
        Tupla (puntuación_riesgo_0_100, lista_señales, lista_urls, coincidencias_trie).
    """
    text = (subject or '') + ' ' + (body or '')
    low = text.casefold()
    signals: List[Signal] = []
    points = 0

    # URGENT y PROMO: substring match (frases cortas como "24 horas")
    # CREDENTIALS: word-boundary match para evitar falsos positivos ("confirmar" en "revisaremos")
    # CREDENTIALS_CONFIRMATION: si hay palabras de confirmación legítima, reducir severidad
    has_urgent = any(x in low for x in URGENT)
    has_credentials = any(_word_match(text, x) for x in CREDENTIALS)
    has_confirmation = any(_word_match(text, x) for x in CREDENTIALS_CONFIRMATION)
    has_promo = any(x in low for x in PROMO)
    has_shortener = any(s in low for s in SHORTENERS)

    checks = [
        (has_urgent, 'urgency', 'Lenguaje de urgencia', 20, 'high'),
        (has_credentials and not has_confirmation, 'credentials', 'Solicitud o referencia a credenciales', 25, 'high'),
        (has_credentials and has_confirmation, 'credentials_legit', 'Referencia a credenciales en contexto de confirmación legítima', 5, 'low'),
        (has_promo, 'promotion', 'Lenguaje promocional', 10, 'low'),
        (has_shortener, 'short_url', 'Presencia de un acortador de URL', 20, 'medium'),
    ]

    for found, typ, desc, score, sev in checks:
        if found:
            signals.append({'type': typ, 'description': desc, 'score': score, 'severity': sev})
            points += score

    urls = extract_urls(text)
    if len(urls) >= 3:
        signals.append({'type': 'many_urls', 'description': 'El mensaje contiene tres o más enlaces', 'score': 10, 'severity': 'medium'})
        points += 10

    matches = []
    for token in tokens(text):
        if trie.search(token) and token not in matches:
            matches.append(token)
    if matches:
        signals.append({'type': 'trie_match', 'description': 'Coincidencias del diccionario: ' + ', '.join(matches[:8]), 'score': 25, 'severity': 'high'})
        points += 25

    return min(points, 100), signals, urls, matches