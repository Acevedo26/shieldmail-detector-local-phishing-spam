"""
Federated Learning Client.

Each client:
1. Receives global model from server
2. Maps global model to local vocabulary
3. Trains locally on its data shard
4. Computes model delta (local_after - local_before)
5. Maps delta back to global vocabulary space
6. Sends ModelUpdate to server
"""

from __future__ import annotations
import copy
from typing import Dict, List, Any, Tuple
from pathlib import Path

from app.ml.classifier import LocalClassifier
from app.ml.train_model import create_dataset, train
from app.federated.fedavg import compute_model_delta, ModelUpdate
from app.federated.messages import (
    map_global_to_local,
    map_weights_to_global,
    hash_vocab,
    hash_token,
    DEFAULT_HASH_SALT,
    dict_to_model,
    create_model_update,
)


class FLClient:
    """
    Federated Learning Client for local training.

    Attributes:
        client_id: Unique identifier
        data_path: Path to local training data (CSV)
        local_model: LocalClassifier trained on this client's data
        local_vocab: Vocabulary built from local data
        global_vocab: Global vocabulary from server (for delta mapping)
    """

    def __init__(
        self,
        client_id: str,
        data_path: str | Path,
        local_epochs: int = 1,
        lr: float = 0.18,
    ) -> None:
        self.client_id = client_id
        self.data_path = Path(data_path)
        self.local_epochs = local_epochs
        self.lr = lr
        self.local_model: LocalClassifier | None = None
        self.local_vocab: Dict[str, int] = {}
        self.global_vocab: Dict[str, int] = {}
        self._training_history: List[Dict[str, Any]] = []

    def load_data(self) -> List[Dict[str, str]]:
        """Load local training data from CSV."""
        import csv
        with open(self.data_path, newline='', encoding='utf8') as f:
            return list(csv.DictReader(f))

    def initialize_local_model(self, salt: bytes = DEFAULT_HASH_SALT) -> LocalClassifier:
        """
        Create and train a local model from scratch on local data.

        This builds the local vocabulary (raw) and its hashed version using the provided salt.
        Called once at startup.
        """
        rows = self.load_data()
        model = LocalClassifier().fit(rows, epochs=self.local_epochs, lr=self.lr)
        self.local_model = model
        self.local_vocab = model.vocab.copy()                    # raw tokens -> local_index
        self.local_hashed_vocab = hash_vocab(self.local_vocab, salt)  # token_hash -> local_index
        self._hash_salt = salt
        return model

    def receive_global_model(self, global_model: LocalClassifier) -> None:
        """
        Receive global model from server and map to local HASHED vocabulary.

        The global model contains HASHED vocabulary. We map its weights to our
        local HASHED vocabulary space. The local raw vocabulary is preserved.
        """
        if self.local_model is None:
            raise RuntimeError("Local model not initialized. Call initialize_local_model() first.")

        # Store global HASHED vocab for delta mapping
        self.global_hashed_vocab = global_model.vocab.copy()  # already hashed

        # Map global weights to local HASHED vocabulary
        local_weights, local_bias = map_global_to_local(
            global_weights=global_model.weights,
            global_bias=global_model.bias,
            global_hashed_vocab=self.global_hashed_vocab,
            local_hashed_vocab=self.local_hashed_vocab,
        )

        # Apply to local model (preserves local raw vocab, idf, etc.)
        # We keep local_model.vocab as RAW tokens for prediction
        # but weights are aligned to hashed vocab indices
        self.local_model.weights = local_weights
        self.local_model.bias = local_bias
        self.local_model.trained = True

    def train_local(self) -> Dict[str, float]:
        """
        Run local training on client's data.

        Returns:
            Dict with local training metrics (accuracy, loss, etc.)
        """
        if self.local_model is None:
            raise RuntimeError("Local model not initialized")

        rows = self.load_data()

        # Store weights before training for delta computation
        before_weights = copy.deepcopy(self.local_model.weights)
        before_bias = copy.deepcopy(self.local_model.bias)

        # Continue training (fine-tune) on local data
        # warm_start=True preserves vocab, idf, weights, bias from global model
        self.local_model.fit(rows, epochs=self.local_epochs, lr=self.lr, warm_start=True)

        # Compute metrics on local data
        correct = 0
        for r in rows:
            pred, _, _ = self.local_model.predict(r['subject'] + ' ' + r['body'])
            if pred == r['label']:
                correct += 1
        accuracy = correct / len(rows) if rows else 0.0

        metrics = {
            'accuracy': accuracy,
            'num_samples': len(rows),
        }
        self._training_history.append(metrics)

        # Compute delta in LOCAL HASHED space
        # Create temp model for "after" state with hashed vocab (local_model has raw vocab)
        after_model = LocalClassifier._from_weights(
            self.local_model.weights,
            self.local_model.bias,
            self.local_hashed_vocab,
        )
        local_delta_weights, local_delta_bias = compute_model_delta(
            LocalClassifier._from_weights(before_weights, before_bias, self.local_hashed_vocab),
            after_model,
        )

        # Map delta to GLOBAL HASHED vocabulary space for server
        if self.global_hashed_vocab:
            global_delta_weights, global_delta_bias = map_weights_to_global(
                local_delta_weights,
                local_delta_bias,
                self.local_hashed_vocab,
                self.global_hashed_vocab,
            )
        else:
            # Fallback: no global vocab yet (first round)
            global_delta_weights, global_delta_bias = local_delta_weights, local_delta_bias

        # Store both for debugging
        self._last_local_delta = (local_delta_weights, local_delta_bias)
        self._last_global_delta = (global_delta_weights, global_delta_bias)

        return metrics

    def compute_update(self, round_num: int) -> ModelUpdate:
        """
        Compute ModelUpdate to send to server.

        Must be called after train_local().
        Sends delta in GLOBAL vocabulary space.
        """
        if not hasattr(self, '_last_global_delta'):
            raise RuntimeError("Must call train_local() before compute_update()")

        weights_delta, bias_delta = self._last_global_delta
        return create_model_update(
            client_id=self.client_id,
            round_num=round_num,
            weights_delta=weights_delta,
            bias_delta=bias_delta,
            num_samples=len(self.load_data()),
            metrics=self._training_history[-1] if self._training_history else {},
        )

    def get_local_vocab(self) -> Dict[str, int]:
        """Return local HASHED vocabulary for server's global vocab building.

        Returns hashed vocabulary for privacy - server never sees raw tokens.
        """
        return self.local_hashed_vocab.copy()

    def get_num_samples(self) -> int:
        """Return number of local training samples."""
        return len(self.load_data())


# Helper for creating a temporary LocalClassifier from weights (for delta computation)
def _make_temp_classifier(
    weights: List[List[float]],
    bias: List[float],
    vocab: Dict[str, int],
) -> LocalClassifier:
    """Create a LocalClassifier with given weights (for delta computation)."""
    model = LocalClassifier()
    model.vocab = vocab.copy()
    model.weights = weights
    model.bias = bias
    model.trained = True
    return model


# Monkey-patch for delta computation
LocalClassifier._from_weights = staticmethod(_make_temp_classifier)


# --- Demo ---

def demo_client() -> None:
    """Demonstrate client workflow."""
    print("=" * 60)
    print("FLClient Demo")
    print("=" * 60)

    import tempfile
    with tempfile.TemporaryDirectory() as d:
        # Create client data shard
        data_path = Path(d) / 'client1.csv'
        rows = create_dataset(data_path)  # 640 samples

        # Take first 200 as client 1's shard
        import csv
        with open(data_path, newline='', encoding='utf8') as f:
            all_rows = list(csv.DictReader(f))
        client_rows = all_rows[:200]
        with open(data_path, 'w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, fieldnames=['subject', 'body', 'label'])
            w.writeheader()
            w.writerows(client_rows)

        # Create and initialize client
        client = FLClient('client-1', data_path, local_epochs=1)
        client.initialize_local_model()
        print(f"Local vocab size: {len(client.local_vocab)}")
        print(f"Local samples: {client.get_num_samples()}")

        # Simulate receiving global model (same as local for demo)
        client.receive_global_model(client.local_model)

        # Train locally
        metrics = client.train_local()
        print(f"Local accuracy: {metrics['accuracy']:.4f}")

        # Compute update
        update = client.compute_update(round_num=1)
        print(f"Update: client={update['client_id']}, round={update['round']}, samples={update['num_samples']}")
        print(f"Delta shape: {len(update['weights_delta'])}x{len(update['weights_delta'][0])}")

    print("=" * 60)


if __name__ == '__main__':
    demo_client()