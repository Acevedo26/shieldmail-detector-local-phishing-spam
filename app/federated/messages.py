"""
Federated Learning message serialization.

Handles serialization/deserialization of models and updates for transport
between clients and server. Includes vocabulary alignment strategy.

Key challenge: Different clients may have different vocabularies (different
words seen in their local data). We use a **global vocabulary union** strategy:

1. Server collects all unique tokens from all clients
2. Builds global vocabulary (token -> global_index)
3. Clients map their local weights to global indices (pad missing with zeros)
4. Server aggregates in global space
5. Global model distributed back to clients
"""

from __future__ import annotations
import json
from typing import Dict, List, Any, Tuple, Set
from pathlib import Path

from app.ml.classifier import LocalClassifier
from app.federated.fedavg import ModelUpdate, Weights, Bias


# --- Vocabulary Alignment ---

def build_global_vocab(client_vocabs: List[Dict[str, int]]) -> Dict[str, int]:
    """
    Build global vocabulary as union of all client vocabularies.

    Args:
        client_vocabs: List of {token: local_index} dicts from each client

    Returns:
        Global vocabulary {token: global_index} with deterministic ordering
    """
    all_tokens: Set[str] = set()
    for vocab in client_vocabs:
        all_tokens.update(vocab.keys())

    # Deterministic ordering: sort tokens alphabetically
    sorted_tokens = sorted(all_tokens)
    return {token: idx for idx, token in enumerate(sorted_tokens)}


def map_weights_to_global(
    local_weights: Weights,
    local_bias: Bias,
    local_vocab: Dict[str, int],
    global_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """
    Map client's local weights to global vocabulary space.

    Missing tokens get zero weights (no contribution). Bias is unchanged.

    Args:
        local_weights: 4 x local_vocab_size
        local_bias: 4
        local_vocab: {token: local_index}
        global_vocab: {token: global_index}

    Returns:
        Tuple (global_weights: 4 x global_vocab_size, global_bias: 4)
    """
    global_size = len(global_vocab)
    num_classes = 4

    # Initialize global weights with zeros
    global_weights = [[0.0] * global_size for _ in range(num_classes)]
    global_bias = list(local_bias)  # bias doesn't depend on vocab

    # Reverse mapping: local_index -> token
    local_idx_to_token = {idx: token for token, idx in local_vocab.items()}

    for local_idx, token in local_idx_to_token.items():
        if token in global_vocab:
            global_idx = global_vocab[token]
            for c in range(num_classes):
                global_weights[c][global_idx] = local_weights[c][local_idx]

    return global_weights, global_bias


def map_global_to_local(
    global_weights: Weights,
    global_bias: Bias,
    global_vocab: Dict[str, int],
    local_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """
    Map global model weights back to client's local vocabulary space.

    Used when server sends global model to client for next round.

    Args:
        global_weights: 4 x global_vocab_size
        global_bias: 4
        global_vocab: {token: global_index}
        local_vocab: {token: local_index}

    Returns:
        Tuple (local_weights: 4 x local_vocab_size, local_bias: 4)
    """
    local_size = len(local_vocab)
    num_classes = 4

    local_weights = [[0.0] * local_size for _ in range(num_classes)]
    local_bias = list(global_bias)

    for token, local_idx in local_vocab.items():
        if token in global_vocab:
            global_idx = global_vocab[token]
            for c in range(num_classes):
                local_weights[c][local_idx] = global_weights[c][global_idx]

    return local_weights, local_bias


# --- Model Serialization ---

def model_to_dict(model: LocalClassifier) -> Dict[str, Any]:
    """Serialize LocalClassifier to transportable dict."""
    return {
        'vocab': model.vocab,
        'idf': model.idf,
        'weights': model.weights,
        'bias': model.bias,
        'trained': model.trained,
    }


def dict_to_model(data: Dict[str, Any]) -> LocalClassifier:
    """Deserialize LocalClassifier from dict."""
    model = LocalClassifier()
    model.vocab = {k: int(v) for k, v in data['vocab'].items()}
    model.idf = data['idf']
    model.weights = data['weights']
    model.bias = data['bias']
    model.trained = data.get('trained', True)
    return model


def model_to_json(model: LocalClassifier) -> str:
    """Serialize model to JSON string."""
    return json.dumps(model_to_dict(model), ensure_ascii=False)


def json_to_model(json_str: str) -> LocalClassifier:
    """Deserialize model from JSON string."""
    return dict_to_model(json.loads(json_str))


def save_model(model: LocalClassifier, path: str | Path) -> None:
    """Save model to file."""
    Path(path).write_text(model_to_json(model), encoding='utf8')


def load_model(path: str | Path) -> LocalClassifier:
    """Load model from file."""
    return json_to_model(Path(path).read_text(encoding='utf8'))


# --- Update Serialization ---

def create_model_update(
    client_id: str,
    round_num: int,
    weights_delta: Weights,
    bias_delta: Bias,
    num_samples: int,
    metrics: Dict[str, float] | None = None,
) -> ModelUpdate:
    """Create a standardized ModelUpdate dict for transport."""
    return {
        'client_id': client_id,
        'round': round_num,
        'weights_delta': weights_delta,
        'bias_delta': bias_delta,
        'num_samples': num_samples,
        'metrics': metrics or {},
    }


def serialize_update(update: ModelUpdate) -> str:
    """Serialize ModelUpdate to JSON string."""
    return json.dumps(update, ensure_ascii=False)


def deserialize_update(json_str: str) -> ModelUpdate:
    """Deserialize ModelUpdate from JSON string."""
    return json.loads(json_str)


# --- Global Model Message ---

def create_global_model_message(
    round_num: int,
    global_vocab: Dict[str, int],
    global_weights: Weights,
    global_bias: Bias,
    global_idf: Dict[str, float],
    metrics: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    """
    Create message containing global model for broadcast to clients.

    Includes global vocabulary so clients can map to their local space.
    """
    return {
        'round': round_num,
        'global_vocab': global_vocab,
        'global_weights': global_weights,
        'global_bias': global_bias,
        'global_idf': global_idf,
        'metrics': metrics or {},
    }


def serialize_global_model(msg: Dict[str, Any]) -> str:
    return json.dumps(msg, ensure_ascii=False)


def deserialize_global_model(json_str: str) -> Dict[str, Any]:
    return json.loads(json_str)


# --- Demo ---

def demo_vocab_alignment() -> None:
    """Demonstrate vocabulary alignment with a concrete example."""
    print("=" * 60)
    print("Vocabulary Alignment Demo")
    print("=" * 60)

    # Client 1 sees: "phishing", "password", "verify"
    # Client 2 sees: "spam", "offer", "discount", "verify"
    vocab1 = {'phishing': 0, 'password': 1, 'verify': 2}
    vocab2 = {'spam': 0, 'offer': 1, 'discount': 2, 'verify': 3}

    print(f"Client 1 vocab: {vocab1}")
    print(f"Client 2 vocab: {vocab2}")

    global_vocab = build_global_vocab([vocab1, vocab2])
    print(f"Global vocab:   {global_vocab}")
    # {'discount': 0, 'offer': 1, 'password': 2, 'phishing': 3, 'spam': 4, 'verify': 5}

    # Client 1 local weights (4 classes x 3 tokens)
    local_w1 = [
        [0.1, 0.2, 0.3],  # class 0
        [0.4, 0.5, 0.6],  # class 1
        [0.7, 0.8, 0.9],  # class 2
        [1.0, 1.1, 1.2],  # class 3
    ]
    local_b1 = [0.01, 0.02, 0.03, 0.04]

    # Map to global
    global_w1, global_b1 = map_weights_to_global(local_w1, local_b1, vocab1, global_vocab)

    print(f"\nClient 1 local weights shape: {len(local_w1)}x{len(local_w1[0])}")
    print(f"Client 1 global weights shape: {len(global_w1)}x{len(global_w1[0])}")
    print(f"Global weights (class 0): {global_w1[0]}")
    # verify=global_idx=5 -> 0.3, phishing=3 -> 0.1, password=2 -> 0.2
    # others zero

    # Map back
    local_w1_back, local_b1_back = map_global_to_local(global_w1, global_b1, global_vocab, vocab1)
    print(f"\nRound-trip class 0: {local_w1_back[0]}")
    print(f"Original class 0:   {local_w1[0]}")
    print(f"Match: {local_w1_back[0] == local_w1[0]}")

    print("=" * 60)


if __name__ == '__main__':
    demo_vocab_alignment()