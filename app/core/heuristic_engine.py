"""Motor heurístico de detección de phishing/spam basado en reglas y Trie."""

from typing import List, Tuple
from app.core.preprocessing import tokens, extract_urls
from app.structures.trie import Trie

# Palabras clave por categoría de riesgo
URGENT = {
    'urgente', 'inmediatamente', 'suspendida', 'bloqueada',
    'hoy', 'ahora', '24 horas', 'último aviso',
}
CREDENTIALS = {
    'contraseña', 'contrasena', 'credenciales', 'verificar',
    'confirmar', 'iniciar sesión', 'inicio de sesión', 'datos bancarios',
}
PROMO = {
    'descuento', 'oferta', 'gratis', 'ganaste', 'premio',
    'promoción', 'promocion', 'compra ahora',
}
SHORTENERS = ('bit.ly', 'tinyurl.com', 't.co', 'is.gd', 'cutt.ly')


Signal = dict  # {'type', 'description', 'score', 'severity'}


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

    checks = [
        (any(x in low for x in URGENT), 'urgency', 'Lenguaje de urgencia', 20, 'high'),
        (any(x in low for x in CREDENTIALS), 'credentials', 'Solicitud o referencia a credenciales', 25, 'high'),
        (any(x in low for x in PROMO), 'promotion', 'Lenguaje promocional', 10, 'low'),
        (any(s in low for s in SHORTENERS), 'short_url', 'Presencia de un acortador de URL', 20, 'medium'),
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