"""
FedAvg (Federated Averaging) aggregation logic.

This module contains PURE FUNCTIONS for model aggregation — no I/O, no network,
no state. Designed to be testable in isolation and understandable mathematically.

Reference: McMahan et al., "Communication-Efficient Learning of Deep Networks
from Decentralized Data" (AISTATS 2017)
"""

from __future__ import annotations
from typing import List, Dict, Any, Tuple
import copy
import math

from app.ml.classifier import LocalClassifier, LABELS


# Type aliases for clarity
Weights = List[List[float]]      # 4 classes x vocab_size
Bias = List[float]               # 4 classes
ModelUpdate = Dict[str, Any]     # Serialized client update


def _zeros_like(weights: Weights) -> Weights:
    """Create zero-filled weights with same shape."""
    return [[0.0 for _ in row] for row in weights]


def _add_weights(a: Weights, b: Weights) -> Weights:
    """Element-wise addition of two weight matrices."""
    return [[a[i][j] + b[i][j] for j in range(len(a[i]))] for i in range(len(a))]


def _scale_weights(weights: Weights, scalar: float) -> Weights:
    """Multiply weights by scalar."""
    return [[w * scalar for w in row] for row in weights]


def _add_bias(a: Bias, b: Bias) -> Bias:
    """Element-wise addition of bias vectors."""
    return [a[i] + b[i] for i in range(len(a))]


def _scale_bias(bias: Bias, scalar: float) -> Bias:
    """Multiply bias by scalar."""
    return [b * scalar for b in bias]


def compute_weighted_average(
    updates: List[ModelUpdate],
    global_vocab_size: int,
) -> Tuple[Weights, Bias]:
    """
    Compute FedAvg weighted average of client updates.

    FedAvg formula: w_global = Σ (n_k / n_total) * w_k
    where n_k = number of samples client k trained on.

    Args:
        updates: List of client updates, each containing:
            - 'weights_delta': List[List[float]] (4 x vocab_size)
            - 'bias_delta': List[float] (4)
            - 'num_samples': int
        global_vocab_size: Size of the global vocabulary (for validation)

    Returns:
        Tuple of (aggregated_weights, aggregated_bias) — the GLOBAL model weights
        (not deltas), ready to be applied to a fresh LocalClassifier.

    Raises:
        ValueError: If updates list is empty or shapes don't match.
    """
    if not updates:
        raise ValueError("Cannot aggregate empty updates list")

    # Validate all updates have correct shape
    for i, u in enumerate(updates):
        w = u['weights_delta']
        b = u['bias_delta']
        if len(w) != 4 or any(len(row) != global_vocab_size for row in w):
            raise ValueError(f"Update {i} weights shape mismatch: expected 4x{global_vocab_size}, got {len(w)}x{len(w[0]) if w else 0}")
        if len(b) != 4:
            raise ValueError(f"Update {i} bias shape mismatch: expected 4, got {len(b)}")

    total_samples = sum(u['num_samples'] for u in updates)
    if total_samples == 0:
        raise ValueError("Total samples across updates is zero")

    # Initialize accumulators
    num_classes = 4
    agg_weights = _zeros_like(updates[0]['weights_delta'])
    agg_bias = [0.0] * num_classes

    # Weighted sum: Σ (n_k / n_total) * w_k
    for u in updates:
        weight = u['num_samples'] / total_samples
        scaled_w = _scale_weights(u['weights_delta'], weight)
        scaled_b = _scale_bias(u['bias_delta'], weight)
        agg_weights = _add_weights(agg_weights, scaled_w)
        agg_bias = _add_bias(agg_bias, scaled_b)

    return agg_weights, agg_bias


def apply_updates_to_model(
    model: LocalClassifier,
    weights: Weights,
    bias: Bias,
) -> LocalClassifier:
    """
    Apply aggregated weights/bias to a LocalClassifier instance.

    This REPLACES the model's weights entirely (FedAvg computes the new global
    model directly, not a delta to add).

    Args:
        model: LocalClassifier instance (must have vocab built)
        weights: Aggregated weights (4 x vocab_size)
        bias: Aggregated bias (4)

    Returns:
        The same model instance with updated weights (for chaining).
    """
    # Validate shape matches model's vocab
    if len(weights) != 4 or any(len(row) != len(model.vocab) for row in weights):
        raise ValueError(
            f"Weight shape mismatch: model vocab={len(model.vocab)}, "
            f"weights={len(weights)}x{len(weights[0]) if weights else 0}"
        )
    if len(bias) != 4:
        raise ValueError(f"Bias shape mismatch: expected 4, got {len(bias)}")

    model.weights = weights
    model.bias = bias
    model.trained = True
    return model


def aggregate_updates(
    updates: List[ModelUpdate],
    global_model: LocalClassifier,
) -> LocalClassifier:
    """
    High-level aggregation: compute weighted average and apply to global model.

    This is the main entry point for the FL server.

    Args:
        updates: List of client ModelUpdate dicts
        global_model: Current global LocalClassifier (must have vocab)

    Returns:
        Updated global_model (same instance, mutated).
    """
    vocab_size = len(global_model.vocab)
    agg_weights, agg_bias = compute_weighted_average(updates, vocab_size)
    # FedAvg with deltas: new_global = global + avg_delta (additive update)
    return apply_updates_to_model(
        global_model,
        _add_weights(global_model.weights, agg_weights),
        _add_bias(global_model.bias, agg_bias),
    )


def compute_model_delta(
    before: LocalClassifier,
    after: LocalClassifier,
) -> Tuple[Weights, Bias]:
    """
    Compute the delta (after - before) between two models.

    Used by clients to send only the change, not full weights.
    Assumes both models share the SAME vocabulary.

    Args:
        before: Model state before local training
        after: Model state after local training

    Returns:
        Tuple (weights_delta, bias_delta)
    """
    if before.vocab != after.vocab:
        raise ValueError("Cannot compute delta: models have different vocabularies")

    weights_delta = [
        [after.weights[c][j] - before.weights[c][j] for j in range(len(before.vocab))]
        for c in range(4)
    ]
    bias_delta = [after.bias[c] - before.bias[c] for c in range(4)]
    return weights_delta, bias_delta


def serialize_weights(weights: Weights) -> List[List[float]]:
    """Serialize weights for JSON transport (identity for now)."""
    return weights


def deserialize_weights(data: List[List[float]]) -> Weights:
    """Deserialize weights from JSON transport (identity for now)."""
    return data


# --- Educational helper: demonstrate the math ---

def demo_fedavg_math() -> None:
    """
    Demonstrate FedAvg math with a simple numerical example.

    Run this to understand the aggregation without any ML complexity.
    """
    print("=" * 60)
    print("FedAvg Math Demo")
    print("=" * 60)

    # Simulate 3 clients with 4-class models (1 vocab feature each)
    # Client 1: 100 samples, weights = [0.5, 0.5, 0.5, 0.5]
    # Client 2: 200 samples, weights = [1.0, 1.0, 1.0, 1.0]
    # Client 3: 300 samples, weights = [1.5, 1.5, 1.5, 1.5]
    updates = [
        {'weights_delta': [[0.5], [0.5], [0.5], [0.5]], 'bias_delta': [0.0, 0.0, 0.0, 0.0], 'num_samples': 100},
        {'weights_delta': [[1.0], [1.0], [1.0], [1.0]], 'bias_delta': [0.0, 0.0, 0.0, 0.0], 'num_samples': 200},
        {'weights_delta': [[1.5], [1.5], [1.5], [1.5]], 'bias_delta': [0.0, 0.0, 0.0, 0.0], 'num_samples': 300},
    ]

    # Manual calculation:
    # total = 600
    # weighted_avg = (100/600)*0.5 + (200/600)*1.0 + (300/600)*1.5
    #              = 0.0833 + 0.3333 + 0.75 = 1.1667
    agg_w, _ = compute_weighted_average(updates, global_vocab_size=1)
    print(f"Client updates: {[u['weights_delta'][0][0] for u in updates]}")
    print(f"Sample counts:  {[u['num_samples'] for u in updates]}")
    print(f"FedAvg result:  {agg_w[0][0]:.4f}")
    print(f"Expected:       1.1667")
    print()
    print("Key insight: Clients with MORE DATA have MORE INFLUENCE")
    print("on the global model. This is the 'weighted' in FedAvg.")
    print("=" * 60)


if __name__ == '__main__':
    demo_fedavg_math()