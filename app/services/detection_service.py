"""Servicio de detección que coordina heurísticas, Trie y clasificador ML."""

from __future__ import annotations
from typing import Any, Dict, List, TYPE_CHECKING

from app.core.heuristic_engine import analyze_heuristics, Signal
from app.core.preprocessing import features_text
from app.structures.trie import Trie
from app.ml.classifier import LocalClassifier

if TYPE_CHECKING:
    from app.database.repository import Database


class DetectionService:
    """
    Orquesta el análisis completo: heurísticas + Trie + clasificador ML + persistencia.

    Incluye caché de Trie para evitar reconstrucción en cada análisis.
    """

    def __init__(self, db: Database, model: LocalClassifier) -> None:
        self.db = db
        self.model = model
        self._trie: Trie | None = None
        self._trie_version: int = -1
        self._refresh_trie()

    def _refresh_trie(self) -> None:
        """Reconstruye el Trie si los patrones han cambiado."""
        current_version = len(self.db.patterns())
        if current_version == self._trie_version and self._trie is not None:
            return
        trie = Trie()
        for p in self.db.patterns():
            trie.insert(p['pattern'])
        self._trie = trie
        self._trie_version = current_version

    def analyze(self, email: Dict[str, str]) -> Dict[str, Any]:
        """
        Analiza un correo y persiste el resultado.

        Args:
            email: Dict con claves 'sender', 'subject', 'body', 'received_at'.

        Returns:
            Dict con id, classification, confidence, risk, signals, urls, matches, probabilities.
        """
        self._refresh_trie()
        assert self._trie is not None
        subject = email.get('subject', '')
        body = email.get('body', '')
        h, signals, urls, matches = analyze_heuristics(subject, body, self._trie)
        label, confidence, probs = self.model.predict(features_text(subject, body))
        risk = max(h, round(100 * (1 - probs['safe'])))

        # Reglas explícitas de decisión para reforzar señales críticas.
        # credentials_legit: referencia a credenciales en contexto de confirmación legítima -> safe
        has_credentials_legit = any(s['type'] == 'credentials_legit' for s in signals)
        has_high_credentials = any(s['type'] == 'credentials' and s['severity'] == 'high' for s in signals)
        has_trie_match_high = any(s['type'] == 'trie_match' and s['severity'] == 'high' for s in signals)

        if has_credentials_legit and not has_high_credentials and not has_trie_match_high:
            # Confirmación legítima de credenciales: forzar safe si el modelo no está muy seguro de phishing
            if probs.get('phishing', 0) < 0.7:
                label = 'safe'
                risk = max(h, 10)  # riesgo bajo
        elif has_high_credentials or has_trie_match_high:
            if label == 'safe':
                label = 'suspicious'
        if label == 'safe' and risk >= 55:
            label = 'suspicious'
        if label == 'suspicious' and has_high_credentials:
            label = 'phishing'
        if not signals:
            signals = [{
                'type': 'model',
                'description': 'Clasificación basada en el modelo local; no se encontraron patrones heurísticos activos.',
                'score': 0,
                'severity': 'low',
            }]

        did = self.db.save_analysis(email, label, confidence, risk, signals)
        return {
            'id': did,
            'classification': label,
            'confidence': confidence,
            'risk': risk,
            'signals': signals,
            'urls': urls,
            'matches': matches,
            'probabilities': probs,
        }