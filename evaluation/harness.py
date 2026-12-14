"""Training/evaluation harness for the real-corpus experiments.

Three schemes are compared on the same held-out rows, exactly as the previous
synthetic study did, so the numbers are comparable in design:

* ``centralized``    -- one classifier trained on every training row.
* ``federated``      -- FedAvg over N label-skewed clients (Dirichlet alpha).
* ``local_isolated`` -- each client trained alone, evaluated on the same test set.

The federated global model only knows hashed tokens, so it is evaluated by
hashing the held-out text with the session salt (see ``hashed_predict``).
"""

from __future__ import annotations

import contextlib
import csv
import io
import math
import tempfile
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Sequence

from app.federated.client import FLClient
from app.federated.messages import generate_session_salt, hash_token
from app.federated.server import FLServer
from app.ml.classifier import LABELS, LocalClassifier, softmax, tokenize
from evaluation.corpora import Email
from evaluation.dataset import dirichlet_shards
from evaluation.metrics import summarize


@dataclass
class EvalConfig:
    """Hyper-parameters for one evaluation run (kept in the JSON report)."""

    epochs: int = 15
    lr: float = 0.18
    min_df: int = 2
    max_features: int = 20000
    fl_clients: int = 3
    fl_clients_per_round: int = 3
    fl_rounds: int = 10
    fl_local_epochs: int = 5
    fl_alpha: float = 0.5
    test_ratio: float = 0.25
    max_per_class: int = 800

    def as_dict(self) -> Dict[str, object]:
        return asdict(self)


def fit_model(rows: Sequence[Email], config: EvalConfig, epochs: int | None = None) -> LocalClassifier:
    """Train one classifier on the given rows with the configured vocabulary caps."""
    prepared = [row.as_row() for row in rows]
    return LocalClassifier().fit(
        prepared,
        epochs=config.epochs if epochs is None else epochs,
        lr=config.lr,
        min_df=config.min_df,
        max_features=config.max_features,
    )


def _text_of(row: Email) -> str:
    return f'{row.subject} {row.body}'


def predict_raw(model: LocalClassifier, rows: Sequence[Email]) -> List[str]:
    return [model.predict(_text_of(row))[0] for row in rows]


def hashed_vector(model: LocalClassifier, text: str, salt: bytes) -> Dict[int, float]:
    """TF-IDF sparse vector of ``text`` in the model's hashed vocabulary.

    Depends only on the vocabulary and IDF, not on the weights, so the
    federated evaluator computes it once per test row and reuses it per round.
    """
    tokens = tokenize(text)
    counts = Counter(tokens + [f'{a}_{b}' for a, b in zip(tokens, tokens[1:])])
    vector: Dict[int, float] = {}
    for term, value in counts.items():
        hashed = hash_token(term, salt)
        index = model.vocab.get(hashed)
        if index is None:
            continue
        vector[index] = (1 + math.log(value)) * model.idf.get(hashed, 1.0)
    norm = math.sqrt(sum(v * v for v in vector.values())) or 1.0
    return {k: v / norm for k, v in vector.items()}


def score_vector(model: LocalClassifier, vector: Dict[int, float]) -> List[float]:
    """Class probabilities for a precomputed sparse vector."""
    scores = [
        model.bias[c] + sum(model.weights[c][j] * v for j, v in vector.items())
        for c in range(len(LABELS))
    ]
    return softmax(scores)


def hashed_probabilities(model: LocalClassifier, text: str, salt: bytes) -> List[float]:
    """Run the classifier whose vocabulary keys are token hashes."""
    return score_vector(model, hashed_vector(model, text, salt))


def hashed_predict(model: LocalClassifier, text: str, salt: bytes) -> str:
    probabilities = hashed_probabilities(model, text, salt)
    return LABELS[max(range(len(probabilities)), key=lambda i: probabilities[i])]


def evaluate_raw(model: LocalClassifier, rows: Sequence[Email], labels: Sequence[str] = LABELS) -> Dict[str, object]:
    truth = [row.label for row in rows]
    return summarize(truth, predict_raw(model, rows), labels)


def evaluate_hashed(
    model: LocalClassifier, rows: Sequence[Email], salt: bytes, labels: Sequence[str] = LABELS
) -> Dict[str, object]:
    truth = [row.label for row in rows]
    predicted = [hashed_predict(model, _text_of(row), salt) for row in rows]
    return summarize(truth, predicted, labels)


class EvaluatedServer(FLServer):
    """FLServer that also scores the global model on held-out rows after each round."""

    def __init__(self, *args, eval_rows: Sequence[Email], **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._eval_rows = list(eval_rows)
        self._vectors: List[Dict[int, float]] | None = None
        self._truth = [row.label for row in self._eval_rows]
        self.heldout_curve: List[Dict[str, object]] = []

    def _prepare_vectors(self) -> List[Dict[int, float]]:
        """Hash the test text once; only the weights change between rounds."""
        if self._vectors is None:
            self._vectors = [
                hashed_vector(self.global_model, _text_of(row), self.session_salt)
                for row in self._eval_rows
            ]
        return self._vectors

    def _evaluate_global_model(self, updates) -> Dict[str, float]:
        base = super()._evaluate_global_model(updates)
        if self.global_model is not None and self._eval_rows:
            vectors = self._prepare_vectors()
            predicted = [
                LABELS[max(range(len(p)), key=lambda i: p[i])]
                for p in (score_vector(self.global_model, vector) for vector in vectors)
            ]
            result = summarize(self._truth, predicted, LABELS)
            self.heldout_curve.append(result)
            base['heldout_accuracy'] = result['accuracy']
        return base


def _write_shards(shards: Sequence[Sequence[Email]], directory: Path) -> List[Path]:
    paths: List[Path] = []
    for index, shard in enumerate(shards):
        path = directory / f'client_{index}.csv'
        with path.open('w', newline='', encoding='utf8') as handle:
            writer = csv.DictWriter(handle, fieldnames=['subject', 'body', 'label'])
            writer.writeheader()
            for row in shard:
                writer.writerow(row.as_row())
        paths.append(path)
    return paths


def run_centralized(train: Sequence[Email], test: Sequence[Email], config: EvalConfig) -> Dict[str, object]:
    model = fit_model(train, config)
    return {
        'model': evaluate_raw(model, test),
        'train_rows': len(train),
        'vocab_size': len(model.vocab),
    }


def run_local_isolated(
    shards: Sequence[Sequence[Email]], test: Sequence[Email], config: EvalConfig
) -> Dict[str, object]:
    results = []
    for shard in shards:
        model = fit_model(shard, config)
        results.append(evaluate_raw(model, test))
    accuracies = [r['accuracy'] for r in results]
    f1s = [r['macro']['f1'] for r in results]
    return {
        'clients': results,
        'accuracy_mean': round(sum(accuracies) / len(accuracies), 4),
        'accuracy_min': round(min(accuracies), 4),
        'macro_f1_mean': round(sum(f1s) / len(f1s), 4),
    }


def run_federated(
    shards: Sequence[Sequence[Email]], test: Sequence[Email], config: EvalConfig, seed: int
) -> Dict[str, object]:
    if len(shards) < config.fl_clients:
        shards = dirichlet_shards(
            [row for shard in shards for row in shard],
            num_clients=config.fl_clients,
            alpha=config.fl_alpha,
            seed=seed,
        )
    with tempfile.TemporaryDirectory(prefix='shieldmail_eval_') as tmp:
        paths = _write_shards(shards, Path(tmp))
        salt = generate_session_salt()
        clients = [
            FLClient(client_id=f'client-{i}', data_path=path, local_epochs=config.fl_local_epochs)
            for i, path in enumerate(paths)
        ]
        for client in clients:
            # Same salt the server will use: FLServer.run() would otherwise retrain
            # every client from scratch to switch salts.
            client.initialize_local_model(salt)
        server = EvaluatedServer(
            clients,
            clients_per_round=config.fl_clients_per_round,
            seed=seed,
            session_salt=salt,
            eval_rows=test,
        )
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            server.run(config.fl_rounds)
        final = server.heldout_curve[-1] if server.heldout_curve else evaluate_hashed(
            server.get_global_model(), test, server.session_salt
        )
        return {
            'model': final,
            'curve': [round(float(step['accuracy']), 4) for step in server.heldout_curve],
            'global_vocab_size': len(server.global_vocab),
            'rounds': config.fl_rounds,
        }


def run_protocol(
    train: Sequence[Email],
    test: Sequence[Email],
    config: EvalConfig,
    seed: int,
) -> Dict[str, object]:
    """Run the three schemes on one protocol/seed and return their metrics."""
    shards = dirichlet_shards(train, num_clients=config.fl_clients, alpha=config.fl_alpha, seed=seed)
    return {
        'seed': seed,
        'train_rows': len(train),
        'test_rows': len(test),
        'shard_sizes': [len(shard) for shard in shards],
        'centralized': run_centralized(train, test, config),
        'federated': run_federated(shards, test, config, seed),
        'local_isolated': run_local_isolated(shards, test, config),
    }
