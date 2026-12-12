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
        if any(s['type'] in ('credentials', 'trie_match') and s['severity'] == 'high' for s in signals) and label == 'safe':
            label = 'suspicious'
        if label == 'safe' and risk >= 55:
            label = 'suspicious'
        if label == 'suspicious' and any(s['type'] == 'credentials' for s in signals):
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