"""
Federated Learning Server.

The server orchestrates the FL process:
1. Registers clients
2. Builds global vocabulary from all clients
3. Initializes global model
4. Runs FL rounds:
   - Selects subset of clients
   - Broadcasts global model
   - Collects updates
   - Aggregates via FedAvg
   - Updates global model
5. Tracks metrics and history
"""

from __future__ import annotations
import copy
import time
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path

from app.ml.classifier import LocalClassifier
from app.ml.train_model import create_dataset
from app.federated.fedavg import aggregate_updates, ModelUpdate
from app.federated.messages import (
    build_global_vocab,
    map_weights_to_global,
    map_global_to_local,
    model_to_dict,
    dict_to_model,
    create_global_model_message,
)
from app.federated.client import FLClient


class FLServer:
    """
    Federated Learning Server.

    Manages the federated learning process across multiple clients.
    """

    def __init__(
        self,
        clients: List[FLClient],
        clients_per_round: int = 2,
        seed: int = 42,
    ) -> None:
        """
        Args:
            clients: List of registered FLClient instances
            clients_per_round: Number of clients to select per round (K)
            seed: Random seed for client selection
        """
        self.clients = {c.client_id: c for c in clients}
        self.clients_per_round = min(clients_per_round, len(clients))
        self.seed = seed

        # Global state
        self.global_vocab: Dict[str, int] = {}
        self.global_model: Optional[LocalClassifier] = None
        self.global_idf: Dict[str, float] = {}

        # History
        self.round_history: List[Dict[str, Any]] = []
        self.current_round = 0

        # RNG for client selection
        import random
        self._rng = random.Random(seed)

    def build_global_vocab(self) -> Dict[str, int]:
        """Collect vocabularies from all clients and build global union."""
        client_vocabs = [c.get_local_vocab() for c in self.clients.values()]
        self.global_vocab = build_global_vocab(client_vocabs)
        print(f"[Server] Built global vocab: {len(self.global_vocab)} tokens from {len(client_vocabs)} clients")
        return self.global_vocab

    def initialize_global_model(self) -> LocalClassifier:
        """
        Initialize global model with global vocabulary.

        Uses the first client's model as template, then expands to global vocab.
        """
        if not self.global_vocab:
            self.build_global_vocab()

        # Use first client's model as base
        first_client = next(iter(self.clients.values()))
        if first_client.local_model is None:
            first_client.initialize_local_model()

        base_model = first_client.local_model

        # Create global model with global vocab
        global_model = LocalClassifier()
        global_model.vocab = self.global_vocab.copy()
        global_model.idf = base_model.idf.copy()  # Will be incomplete for new tokens

        # Initialize weights for global vocab size
        vocab_size = len(self.global_vocab)
        global_model.weights = [[0.0] * vocab_size for _ in range(4)]
        global_model.bias = [0.0] * 4
        global_model.trained = True

        # Map base model's weights to global vocab
        global_weights, global_bias = map_weights_to_global(
            base_model.weights,
            base_model.bias,
            base_model.vocab,
            self.global_vocab,
        )
        global_model.weights = global_weights
        global_model.bias = global_bias

        # Compute global IDF (average of client IDFs for shared tokens, 1.0 for new)
        self.global_idf = {}
        for token in self.global_vocab:
            idf_sum = 0.0
            count = 0
            for client in self.clients.values():
                if token in client.local_model.idf:
                    idf_sum += client.local_model.idf[token]
                    count += 1
            self.global_idf[token] = idf_sum / count if count > 0 else 1.0
        global_model.idf = self.global_idf

        self.global_model = global_model
        print(f"[Server] Initialized global model: vocab={vocab_size}, trained={global_model.trained}")
        return global_model

    def select_clients(self) -> List[FLClient]:
        """Randomly select clients for this round."""
        all_clients = list(self.clients.values())
        selected = self._rng.sample(all_clients, self.clients_per_round)
        print(f"[Server] Round {self.current_round + 1}: Selected {[c.client_id for c in selected]}")
        return selected

    def broadcast_global_model(self, clients: List[FLClient]) -> None:
        """Send current global model to selected clients."""
        if self.global_model is None:
            raise RuntimeError("Global model not initialized")
        for client in clients:
            client.receive_global_model(self.global_model)

    def collect_updates(self, clients: List[FLClient]) -> List[ModelUpdate]:
        """Trigger local training on clients and collect their updates."""
        updates = []
        for client in clients:
            print(f"[Server] Client {client.client_id} training locally...")
            start = time.time()
            metrics = client.train_local()
            elapsed = time.time() - start
            print(f"[Server] Client {client.client_id} done in {elapsed:.2f}s, accuracy={metrics.get('accuracy', 0):.4f}")

            update = client.compute_update(self.current_round)
            updates.append(update)

        return updates

    def aggregate(self, updates: List[ModelUpdate]) -> None:
        """Aggregate client updates using FedAvg."""
        if self.global_model is None:
            raise RuntimeError("Global model not initialized")

        print(f"[Server] Aggregating {len(updates)} updates...")
        self.global_model = aggregate_updates(updates, self.global_model)

    def run_round(self) -> Dict[str, Any]:
        """
        Execute one complete FL round.

        Returns:
            Dict with round metrics.
        """
        self.current_round += 1
        print(f"\n{'='*50}")
        print(f"FL Round {self.current_round}")
        print(f"{'='*50}")

        start_time = time.time()

        # 1. Select clients
        selected = self.select_clients()

        # 2. Broadcast global model
        self.broadcast_global_model(selected)

        # 3. Collect updates (clients train locally)
        updates = self.collect_updates(selected)

        # 4. Aggregate
        self.aggregate(updates)

        # 5. Evaluate global model (on a sample)
        round_metrics = self._evaluate_global_model(updates)
        round_metrics['round'] = self.current_round
        round_metrics['duration_sec'] = time.time() - start_time
        round_metrics['selected_clients'] = [c.client_id for c in selected]
        round_metrics['num_updates'] = len(updates)

        self.round_history.append(round_metrics)

        print(f"[Server] Round {self.current_round} complete: {round_metrics}")
        return round_metrics

    def _evaluate_global_model(self, updates: List[ModelUpdate]) -> Dict[str, float]:
        """Evaluate global model on a held-out test set (simplified)."""
        # For now, just report weighted average of client accuracies
        total_samples = sum(u['num_samples'] for u in updates)
        weighted_acc = sum(u['metrics'].get('accuracy', 0) * u['num_samples'] for u in updates) / total_samples if total_samples > 0 else 0

        return {
            'weighted_client_accuracy': weighted_acc,
            'total_samples': total_samples,
        }

    def run(self, num_rounds: int) -> List[Dict[str, Any]]:
        """
        Run multiple FL rounds.

        Returns:
            List of round metrics.
        """
        print(f"\nStarting FL simulation: {num_rounds} rounds, {len(self.clients)} clients, {self.clients_per_round} per round")

        # Initialize
        self.build_global_vocab()
        self.initialize_global_model()

        for _ in range(num_rounds):
            self.run_round()

        print(f"\n{'='*50}")
        print("FL Simulation Complete")
        print(f"{'='*50}")
        return self.round_history

    def save_global_model(self, path: str | Path) -> None:
        """Save final global model for production use."""
        if self.global_model is None:
            raise RuntimeError("No global model to save")

        # Save in standard format (compatible with main.py)
        save_dict = {
            'vocab': self.global_model.vocab,
            'idf': self.global_model.idf,
            'weights': self.global_model.weights,
            'bias': self.global_model.bias,
        }
        import json
        Path(path).write_text(json.dumps(save_dict, ensure_ascii=False), encoding='utf8')
        print(f"[Server] Global model saved to {path}")

    def get_global_model(self) -> LocalClassifier:
        """Return the global model for direct use."""
        if self.global_model is None:
            raise RuntimeError("Global model not initialized")
        return self.global_model


# --- Demo ---

def demo_server() -> None:
    """Demonstrate server with multiple clients."""
    print("=" * 60)
    print("FLServer Demo")
    print("=" * 60)

    import tempfile
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)

        # Create 3 clients with different data shards
        clients = []
        for i in range(3):
            data_path = base / f'client{i}.csv'
            rows = create_dataset(data_path)  # 640 samples

            # Each client gets different shard
            import csv
            with open(data_path, newline='', encoding='utf8') as f:
                all_rows = list(csv.DictReader(f))
            client_rows = all_rows[i*150:(i+1)*150]  # 150 each, non-overlapping
            with open(data_path, 'w', newline='', encoding='utf8') as f:
                w = csv.DictWriter(f, fieldnames=['subject', 'body', 'label'])
                w.writeheader()
                w.writerows(client_rows)

            client = FLClient(f'client-{i}', data_path, local_epochs=1)
            client.initialize_local_model()
            clients.append(client)

        # Create server
        server = FLServer(clients, clients_per_round=2, seed=42)

        # Run 3 rounds
        history = server.run(num_rounds=3)

        # Save global model
        server.save_global_model(base / 'global_model.json')

        print("\nRound History:")
        for h in history:
            print(f"  Round {h['round']}: acc={h['weighted_client_accuracy']:.4f}, time={h['duration_sec']:.2f}s")

    print("=" * 60)


if __name__ == '__main__':
    demo_server()