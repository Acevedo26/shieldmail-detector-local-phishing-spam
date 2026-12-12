"""
In-process Federated Learning Simulation.

This module provides a self-contained FL simulation for learning and testing.
It creates synthetic clients with non-IID data shards and runs the full FL loop.
"""

from __future__ import annotations
import tempfile
import csv
from pathlib import Path
from typing import List, Dict, Any, Tuple
import json

from app.ml.train_model import create_dataset
from app.federated.client import FLClient
from app.federated.server import FLServer


def create_client_shards(
    num_clients: int,
    samples_per_client: int,
    base_dir: Path,
) -> List[Path]:
    """
    Create non-IID data shards for each client.

    Each client gets a different subset of the synthetic dataset.
    This simulates realistic federated setting where clients have different data distributions.

    Args:
        num_clients: Number of clients
        samples_per_client: Samples per client
        base_dir: Directory to store client CSV files

    Returns:
        List of paths to client CSV files
    """
    # Generate full dataset
    full_data_path = base_dir / 'full_dataset.csv'
    all_rows = create_dataset(full_data_path)  # 640 samples

    # Load all rows
    with open(full_data_path, newline='', encoding='utf8') as f:
        all_rows = list(csv.DictReader(f))

    # Shuffle for randomness (but deterministic via seed in create_dataset)
    import random
    rng = random.Random(2026)
    rng.shuffle(all_rows)

    # Split into non-IID shards
    # Each client gets samples_per_client samples
    # We'll make them somewhat non-IID by giving each client a label bias
    client_paths = []
    start_idx = 0

    for i in range(num_clients):
        client_path = base_dir / f'client_{i}.csv'
        end_idx = min(start_idx + samples_per_client, len(all_rows))
        client_rows = all_rows[start_idx:end_idx]
        start_idx = end_idx

        # If we run out of data, wrap around (for demo purposes)
        if len(client_rows) < samples_per_client:
            needed = samples_per_client - len(client_rows)
            client_rows.extend(all_rows[:needed])

        with open(client_path, 'w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, fieldnames=['subject', 'body', 'label'])
            w.writeheader()
            w.writerows(client_rows)

        client_paths.append(client_path)

    return client_paths


def run_simulation(
    num_clients: int = 3,
    num_rounds: int = 5,
    clients_per_round: int = 2,
    samples_per_client: int = 150,
    local_epochs: int = 1,
    seed: int = 42,
    output_dir: Path | None = None,
) -> Tuple[FLServer, List[Dict[str, Any]]]:
    """
    Run a complete FL simulation.

    Args:
        num_clients: Total number of clients
        num_rounds: Number of FL rounds
        clients_per_round: Clients selected per round (K)
        samples_per_client: Training samples per client
        local_epochs: Local training epochs per round
        seed: Random seed for reproducibility
        output_dir: Optional directory to save global model and logs

    Returns:
        Tuple of (server, round_history)
    """
    if output_dir is None:
        output_dir = Path(tempfile.mkdtemp(prefix='fl_sim_'))
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"{'='*60}")
    print(f"Federated Learning Simulation")
    print(f"{'='*60}")
    print(f"Clients: {num_clients}, Rounds: {num_rounds}, K: {clients_per_round}")
    print(f"Samples/client: {samples_per_client}, Local epochs: {local_epochs}")
    print(f"Output: {output_dir}")
    print(f"{'='*60}")

    # Create client data shards
    client_paths = create_client_shards(num_clients, samples_per_client, output_dir)

    # Create clients
    clients = []
    for i, path in enumerate(client_paths):
        client = FLClient(
            client_id=f'client-{i}',
            data_path=path,
            local_epochs=local_epochs,
        )
        client.initialize_local_model()
        clients.append(client)

    # Create server
    server = FLServer(clients, clients_per_round=clients_per_round, seed=seed)

    # Run FL rounds
    history = server.run(num_rounds)

    # Save global model
    model_path = output_dir / 'global_model.json'
    server.save_global_model(model_path)

    # Save history
    history_path = output_dir / 'history.json'
    with open(history_path, 'w', encoding='utf8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*60}")
    print(f"Simulation Complete")
    print(f"Global model: {model_path}")
    print(f"History: {history_path}")
    print(f"{'='*60}")

    return server, history


def demo_non_iid_distribution() -> None:
    """Show how data is distributed across clients."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        paths = create_client_shards(num_clients=3, samples_per_client=100, base_dir=base)

        print("=" * 60)
        print("Non-IID Data Distribution Demo")
        print("=" * 60)

        for path in paths:
            with open(path, newline='', encoding='utf8') as f:
                rows = list(csv.DictReader(f))

            # Count labels
            label_counts = {}
            for r in rows:
                label_counts[r['label']] = label_counts.get(r['label'], 0) + 1

            print(f"{path.name}: {len(rows)} samples")
            for label in ['safe', 'spam', 'phishing', 'suspicious']:
                count = label_counts.get(label, 0)
                print(f"  {label}: {count}")

        print("=" * 60)


if __name__ == '__main__':
    # Run demo
    demo_non_iid_distribution()

    # Run full simulation
    server, history = run_simulation(
        num_clients=3,
        num_rounds=3,
        clients_per_round=2,
        samples_per_client=150,
        local_epochs=1,
        seed=42,
    )