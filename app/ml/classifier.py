"""Clasificador multiclase TF-IDF + regresión logística (softmax) en Python puro."""

from __future__ import annotations
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

LABELS: List[str] = ['safe', 'spam', 'phishing', 'suspicious']


def tokenize(text: str) -> List[str]:
    """Tokeniza en minúsculas: alfanumérico + acentos + ñ."""
    return re.findall(r"[a-záéíóúñ0-9]+", (text or '').casefold())


def softmax(scores: List[float]) -> List[float]:
    """Softmax numéricamente estable."""
    m = max(scores)
    ex = [math.exp(max(-40, s - m)) for s in scores]
    z = sum(ex)
    return [v / z for v in ex]


class LocalClassifier:
    """
    Clasificador TF-IDF (unigramas + bigramas) + Regresión Logística Multiclase (Softmax).

    Entrenamiento: SGD con learning rate decay y regularización L2.
    Vectorización: dispersa (dict), normalización L2 por documento.
    """

    def __init__(self) -> None:
        self.vocab: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}
        self.weights: List[List[float]] = []
        self.bias: List[float] = [0.0] * 4
        self.trained: bool = False

    def fit(self, rows: List[Dict[str, str]], epochs: int = 180, lr: float = 0.18,
            warm_start: bool = False, min_df: int = 1,
            max_features: int | None = None) -> LocalClassifier:
        """
        Entrena el clasificador.

        Args:
            rows: Lista de dicts con claves 'subject', 'body', 'label'.
            epochs: Número de épocas de SGD.
            lr: Learning rate inicial.
            warm_start: Si True, continúa entrenando desde pesos/vocab/IDF existentes.
                        Si False (default), reinicializa todo desde cero.
            min_df: Frecuencia documental mínima para incluir un término (default 1 = todos).
            max_features: Tope de términos por frecuencia documental; None = sin tope.
                          Necesario para corpus reales, donde el vocabulario de bigramas
                          crece sin control.

        Returns:
            self (para encadenamiento).
        """
        docs = [tokenize(r['subject'] + ' ' + r['body']) for r in rows]
        
        # Build vocabulary from unigrams AND bigrams
        # Document frequency: count in how many documents each term appears
        doc_term_sets = []
        for d in docs:
            terms = set(d)
            terms.update(a + '_' + b for a, b in zip(d, d[1:]))
            doc_term_sets.append(terms)
        
        df = Counter()
        for terms in doc_term_sets:
            for t in terms:
                df[t] += 1
        n = len(docs)

        if not warm_start:
            candidates = [(t, k) for t, k in df.items() if k >= min_df]
            if max_features is not None and len(candidates) > max_features:
                top = {
                    t for t, _ in sorted(candidates, key=lambda kv: (-kv[1], kv[0]))[:max_features]
                }
                candidates = [(t, k) for t, k in candidates if t in top]
            self.vocab = {t: i for i, (t, k) in enumerate(candidates)}
            self.idf = {t: math.log((1 + n) / (1 + df[t])) + 1 for t in self.vocab}

        # TF-IDF sparse vectors con normalización L2
        xs: List[Dict[int, float]] = []
        for d in docs:
            c = Counter(d + [a + '_' + b for a, b in zip(d, d[1:])])
            x = {self.vocab[t]: (1 + math.log(v)) * self.idf[t] for t, v in c.items() if t in self.vocab}
            norm = math.sqrt(sum(v * v for v in x.values())) or 1
            xs.append({k: v / norm for k, v in x.items()})

        if not warm_start:
            self.weights = [[0.0] * len(self.vocab) for _ in LABELS]
            self.bias = [0.0] * 4
        rng = random.Random(17)

        for epoch in range(epochs):
            order = list(range(n))
            rng.shuffle(order)
            rate = lr / (1 + epoch * 0.012)
            for ix in order:
                x = xs[ix]
                scores = [self.bias[c] + sum(self.weights[c][j] * v for j, v in x.items()) for c in range(4)]
                probs = softmax(scores)
                y = LABELS.index(rows[ix]['label'])
                for c in range(4):
                    err = probs[c] - (1 if c == y else 0)
                    self.bias[c] -= rate * err
                    for j, v in x.items():
                        self.weights[c][j] -= rate * (err * v + 0.0008 * self.weights[c][j])

        self.trained = True
        return self

    def predict(self, text: str) -> Tuple[str, float, Dict[str, float]]:
        """
        Predice la clase de un texto.

        Returns:
            Tupla (label, confidence, probabilidades_por_clase).
        """
        if not self.trained:
            raise RuntimeError('Modelo no entrenado')
        ts = tokenize(text)
        c = Counter(ts + [a + '_' + b for a, b in zip(ts, ts[1:])])
        x = {self.vocab[t]: (1 + math.log(v)) * self.idf[t] for t, v in c.items() if t in self.vocab}
        norm = math.sqrt(sum(v * v for v in x.values())) or 1
        x = {k: v / norm for k, v in x.items()}
        scores = [self.bias[k] + sum(self.weights[k][j] * v for j, v in x.items()) for k in range(4)]
        probs = softmax(scores)
        ix = max(range(4), key=lambda i: probs[i])
        return LABELS[ix], probs[ix], dict(zip(LABELS, probs))

    def save(self, path: str | Path) -> None:
        """Serializa el modelo a JSON."""
        Path(path).write_text(
            json.dumps(
                {'vocab': self.vocab, 'idf': self.idf, 'weights': self.weights, 'bias': self.bias},
                ensure_ascii=False,
            ),
            encoding='utf8',
        )

    @classmethod
    def load(cls, path: str | Path) -> LocalClassifier:
        """Carga el modelo desde JSON."""
        d = json.loads(Path(path).read_text(encoding='utf8'))
        o = cls()
        o.vocab = {k: int(v) for k, v in d['vocab'].items()}
        o.idf = d['idf']
        o.weights = d['weights']
        o.bias = d['bias']
        o.trained = True
        return o