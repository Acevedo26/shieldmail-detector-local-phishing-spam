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
    hash_vocab,
    hash_token,
    DEFAULT_HASH_SALT,
    generate_session_salt,
    model_to_dict,
    dict_to_model,
    create_global_model_message,
    model_to_json_hashed,
    convert_hashed_model_to_raw,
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
        session_salt: bytes | None = None,
    ) -> None:
        """
        Args:
            clients: List of registered FLClient instances
            clients_per_round: Number of clients to select per round (K)
            seed: Random seed for client selection
            session_salt: Optional salt for this FL session. If None, generates a new random salt.
        """
        self.clients = {c.client_id: c for c in clients}
        self.clients_per_round = min(clients_per_round, len(clients))
        self.seed = seed

        # Session salt for token hashing (privacy)
        self.session_salt = session_salt or generate_session_salt()

        # Global state (hashed vocabulary)
        self.global_vocab: Dict[str, int] = {}
        self.global_model: Optional[LocalClassifier] = None
        self.global_idf: Dict[str, float] = {}

        # History
        self.round_history: List[Dict[str, Any]] = []
        self.current_round = 0

        # RNG for client selection
        import random
        self._rng = random.Random(seed)

    def get_session_salt(self) -> bytes:
        """Return the session salt for this FL round."""
        return self.session_salt

    def build_global_vocab(self) -> Dict[str, int]:
        """Collect vocabularies from all clients and build global union."""
        client_vocabs = [c.get_local_vocab() for c in self.clients.values()]
        self.global_vocab = build_global_vocab(client_vocabs)
        print(f"[Server] Built global vocab: {len(self.global_vocab)} tokens from {len(client_vocabs)} clients")
        return self.global_vocab

    def initialize_global_model(self) -> LocalClassifier:
        """
        Initialize global model with global HASHED vocabulary using session salt.

        Uses the first client's model as template, then expands to global hashed vocab.
        The global model contains ONLY hashed tokens - never raw tokens.
        """
        if not self.global_vocab:
            self.build_global_vocab()

        # Use first client's model as base
        first_client = next(iter(self.clients.values()))
        if first_client.local_model is None:
            first_client.initialize_local_model()

        base_model = first_client.local_model

        # Create global model with global HASHED vocab
        global_model = LocalClassifier()
        global_model.vocab = self.global_vocab.copy()  # already hashed

        # Initialize weights for global vocab size
        vocab_size = len(self.global_vocab)
        global_model.weights = [[0.0] * vocab_size for _ in range(4)]
        global_model.bias = [0.0] * 4
        global_model.trained = True

        # Map base model's weights to global HASHED vocab using session salt
        base_hashed_vocab = hash_vocab(base_model.vocab, self.session_salt)
        global_weights, global_bias = map_weights_to_global(
            base_model.weights,
            base_model.bias,
            base_hashed_vocab,
            self.global_vocab,
        )
        global_model.weights = global_weights
        global_model.bias = global_bias

        # Compute global IDF with hashed keys using session salt
        # Hash each client IDF once: doing it inside the per-token loop turned
        # this into O(V_global * clients * V_client) and hung on real vocabularies.
        client_hashed_idfs = [
            {hash_token(k, self.session_salt): v for k, v in client.local_model.idf.items()}
            for client in self.clients.values()
        ]
        self.global_idf = {}
        for token_hash in self.global_vocab:
            values = [hashed[token_hash] for hashed in client_hashed_idfs if token_hash in hashed]
            self.global_idf[token_hash] = sum(values) / len(values) if values else 1.0
        global_model.idf = self.global_idf

        self.global_model = global_model
        print(f"[Server] Initialized global model: vocab={vocab_size} (hashed), trained={global_model.trained}")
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

        # Initialize clients with session salt if not already initialized
        for client in self.clients.values():
            if client.local_model is None:
                client.initialize_local_model(self.session_salt)
            elif not hasattr(client, '_hash_salt') or client._hash_salt != self.session_salt:
                # Re-initialize with correct salt if salt mismatch
                client.initialize_local_model(self.session_salt)

        # Initialize
        self.build_global_vocab()
        self.initialize_global_model()

        for _ in range(num_rounds):
            self.run_round()

        print(f"\n{'='*50}")
        print("FL Simulation Complete")
        print(f"{'='*50}")
        return self.round_history

    def save_global_model(self, path: str | Path, hashed: bool = True) -> None:
        """Save final global model.

        Args:
            path: Output file path
            hashed: If True (default), saves with HASHED vocabulary for privacy using session salt.
                    If False, saves with raw vocabulary (legacy compatible).
        """
        if self.global_model is None:
            raise RuntimeError("No global model to save")

        import json
        if hashed:
            # Privacy-preserving: save with hashed vocabulary using session salt
            from app.federated.messages import model_to_json_hashed
            Path(path).write_text(model_to_json_hashed(self.global_model, self.session_salt), encoding='utf8')
            print(f"[Server] Global model (HASHED) saved to {path}")
        else:
            # Legacy: save with raw vocabulary (requires raw vocab mapping)
            # This is NOT privacy-preserving - only for compatibility
            save_dict = {
                'vocab': self.global_model.vocab,  # hashed tokens
                'idf': self.global_model.idf,      # hashed keys
                'weights': self.global_model.weights,
                'bias': self.global_model.bias,
            }
            Path(path).write_text(json.dumps(save_dict, ensure_ascii=False), encoding='utf8')
            print(f"[Server] Global model (legacy format, hashed tokens) saved to {path}")

    def export_production_model(self, client_id: str, path: str | Path) -> None:
        """
        Export a production-ready model for a specific client.

        Converts the global hashed model to the client's raw vocabulary space
        so it can be used for prediction on raw text.

        Args:
            client_id: ID of the client whose vocabulary to use
            path: Output file path
        """
        if self.global_model is None:
            raise RuntimeError("No global model to export")

        client = self.clients.get(client_id)
        if client is None:
            raise ValueError(f"Client {client_id} not found")

        # Ensure client has local model initialized
        if client.local_model is None:
            client.initialize_local_model()

        from app.federated.messages import convert_hashed_model_to_raw
        production_model = convert_hashed_model_to_raw(
            hashed_model=self.global_model,
            client_raw_vocab=client.local_vocab,
            client_raw_idf=client.local_model.idf,
            salt=self.session_salt,
        )
        production_model.save(path)
        print(f"[Server] Production model for {client_id} saved to {path}")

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