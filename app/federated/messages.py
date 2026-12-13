"""
Federated Learning message serialization.

Handles serialization/deserialization of models and updates for transport
between clients and server. Includes vocabulary alignment strategy.

Privacy: Uses **token hashing (SHA256)** so server never sees raw tokens.
Clients hash tokens locally with shared salt; server only sees hashes.

Key challenge: Different clients may have different vocabularies (different
words seen in their local data). We use a **hashed global vocabulary union**:

1. Clients hash tokens locally: hash = SHA256(salt + token)[:16]
2. Server collects all unique hashes from all clients
3. Builds global vocabulary {hash: global_index}
4. Clients map local weights to global hash indices
5. Server aggregates in global hash space
6. Global model distributed back (contains only hashes, not raw tokens)
"""

from __future__ import annotations
import hashlib
import json
from typing import Dict, List, Any, Tuple, Set
from pathlib import Path

from app.ml.classifier import LocalClassifier
from app.federated.fedavg import ModelUpdate, Weights, Bias

# Shared salt for deterministic token hashing (in production, distribute securely)
DEFAULT_HASH_SALT = b'federated-phishing-salt-v1'
HASH_TRUNCATE = 32  # bytes (256 bits) - full SHA256, collision resistant

# Heuristic to detect if a vocab key is already hashed (32-byte hex = 64 chars)
HASHED_KEY_LENGTH = 64  # 32 bytes * 2 hex chars


def _looks_like_hash(key: str) -> bool:
    """Check if a key looks like a SHA256 hash (64 hex chars)."""
    return len(key) == HASHED_KEY_LENGTH and all(c in '0123456789abcdef' for c in key.lower())


def generate_session_salt() -> bytes:
    """Generate a random salt for a FL session."""
    import secrets
    return secrets.token_bytes(32)


def hash_token(token: str, salt: bytes = DEFAULT_HASH_SALT) -> str:
    """
    Hash a token deterministically for privacy-preserving FL.

    Args:
        token: Raw token string
        salt: Shared salt (bytes)

    Returns:
        Hex string of SHA256(salt + token) - full 32 bytes
    """
    h = hashlib.sha256(salt + token.encode('utf-8')).digest()
    return h.hex()  # full 64-char hex string


def hash_vocab(vocab: Dict[str, int], salt: bytes = DEFAULT_HASH_SALT) -> Dict[str, int]:
    """
    Convert raw vocabulary to hashed vocabulary.

    If vocab keys already look like hashes, return as-is (idempotent).

    Args:
        vocab: {token: local_index} or {token_hash: local_index}
        salt: Hashing salt

    Returns:
        {token_hash: local_index}
    """
    # Check if already hashed (idempotent)
    if vocab and _looks_like_hash(next(iter(vocab))):
        return vocab.copy()
    return {hash_token(token, salt): idx for token, idx in vocab.items()}


def build_global_vocab(
    client_hashed_vocabs: List[Dict[str, int]],
    salt: bytes = DEFAULT_HASH_SALT,
) -> Dict[str, int]:
    """
    Build global vocabulary from CLIENT-HASHED vocabularies.

    Server NEVER sees raw tokens, only hashes.

    Args:
        client_hashed_vocabs: List of {token_hash: local_index} from each client
        salt: Hashing salt (must match client salt)

    Returns:
        Global vocabulary {token_hash: global_index} with deterministic ordering
    """
    all_hashes: Set[str] = set()
    for vocab in client_hashed_vocabs:
        all_hashes.update(vocab.keys())

    # Deterministic ordering: sort hashes alphabetically
    sorted_hashes = sorted(all_hashes)
    return {h: idx for idx, h in enumerate(sorted_hashes)}


# --- Vocabulary Alignment (Hashed) ---

def map_weights_to_global(
    local_weights: Weights,
    local_bias: Bias,
    local_hashed_vocab: Dict[str, int],
    global_hashed_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """
    Map client's local weights to global HASHED vocabulary space.

    Missing tokens get zero weights (no contribution). Bias is unchanged.

    Args:
        local_weights: 4 x local_vocab_size
        local_bias: 4
        local_hashed_vocab: {token_hash: local_index}
        global_hashed_vocab: {token_hash: global_index}

    Returns:
        Tuple (global_weights: 4 x global_vocab_size, global_bias: 4)
    """
    global_size = len(global_hashed_vocab)
    num_classes = 4

    global_weights = [[0.0] * global_size for _ in range(num_classes)]
    global_bias = list(local_bias)

    # Reverse mapping: local_index -> token_hash
    local_idx_to_hash = {idx: h for h, idx in local_hashed_vocab.items()}

    for local_idx, token_hash in local_idx_to_hash.items():
        if token_hash in global_hashed_vocab:
            global_idx = global_hashed_vocab[token_hash]
            for c in range(num_classes):
                global_weights[c][global_idx] = local_weights[c][local_idx]

    return global_weights, global_bias


def map_global_to_local(
    global_weights: Weights,
    global_bias: Bias,
    global_hashed_vocab: Dict[str, int],
    local_hashed_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """
    Map global model weights back to client's local HASHED vocabulary space.

    Used when server sends global model to client for next round.

    Args:
        global_weights: 4 x global_vocab_size
        global_bias: 4
        global_hashed_vocab: {token_hash: global_index}
        local_hashed_vocab: {token_hash: local_index}

    Returns:
        Tuple (local_weights: 4 x local_vocab_size, local_bias: 4)
    """
    local_size = len(local_hashed_vocab)
    num_classes = 4

    local_weights = [[0.0] * local_size for _ in range(num_classes)]
    local_bias = list(global_bias)

    for token_hash, local_idx in local_hashed_vocab.items():
        if token_hash in global_hashed_vocab:
            global_idx = global_hashed_vocab[token_hash]
            for c in range(num_classes):
                local_weights[c][local_idx] = global_weights[c][global_idx]

    return local_weights, local_bias


# --- Legacy compatibility (raw token vocab) ---

def build_global_vocab_legacy(client_vocabs: List[Dict[str, int]]) -> Dict[str, int]:
    """Legacy: build global vocab from raw tokens (NOT privacy-preserving)."""
    all_tokens: Set[str] = set()
    for vocab in client_vocabs:
        all_tokens.update(vocab.keys())
    sorted_tokens = sorted(all_tokens)
    return {token: idx for idx, token in enumerate(sorted_tokens)}


def map_weights_to_global_legacy(
    local_weights: Weights,
    local_bias: Bias,
    local_vocab: Dict[str, int],
    global_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """Legacy: map weights using raw token vocabularies."""
    global_size = len(global_vocab)
    num_classes = 4
    global_weights = [[0.0] * global_size for _ in range(num_classes)]
    global_bias = list(local_bias)
    local_idx_to_token = {idx: token for token, idx in local_vocab.items()}
    for local_idx, token in local_idx_to_token.items():
        if token in global_vocab:
            global_idx = global_vocab[token]
            for c in range(num_classes):
                global_weights[c][global_idx] = local_weights[c][local_idx]
    return global_weights, global_bias


def map_global_to_local_legacy(
    global_weights: Weights,
    global_bias: Bias,
    global_vocab: Dict[str, int],
    local_vocab: Dict[str, int],
) -> Tuple[Weights, Bias]:
    """Legacy: map global to local using raw token vocabularies."""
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


# --- Model Serialization (Hashed) ---

def model_to_dict_hashed(model: LocalClassifier, salt: bytes = DEFAULT_HASH_SALT) -> Dict[str, Any]:
    """Serialize LocalClassifier with HASHED vocabulary for privacy.

    Idempotent: if model.vocab is already hashed, it won't be hashed again.
    """
    return {
        'hashed_vocab': hash_vocab(model.vocab, salt),
        'idf': {hash_token(k, salt): v for k, v in model.idf.items()} if model.idf and not _looks_like_hash(next(iter(model.idf))) else model.idf,
        'weights': model.weights,
        'bias': model.bias,
        'trained': model.trained,
    }


def dict_to_model_hashed(data: Dict[str, Any], salt: bytes = DEFAULT_HASH_SALT) -> LocalClassifier:
    """Deserialize LocalClassifier from hashed dict (vocab remains hashed)."""
    model = LocalClassifier()
    model.vocab = data['hashed_vocab']  # already hashed
    model.idf = data['idf']  # already hashed keys
    model.weights = data['weights']
    model.bias = data['bias']
    model.trained = data.get('trained', True)
    return model


def model_to_json_hashed(model: LocalClassifier, salt: bytes = DEFAULT_HASH_SALT) -> str:
    return json.dumps(model_to_dict_hashed(model, salt), ensure_ascii=False)


def json_to_model_hashed(json_str: str, salt: bytes = DEFAULT_HASH_SALT) -> LocalClassifier:
    return dict_to_model_hashed(json.loads(json_str), salt)


def convert_hashed_model_to_raw(
    hashed_model: LocalClassifier,
    client_raw_vocab: Dict[str, int],
    client_raw_idf: Dict[str, float],
    salt: bytes = DEFAULT_HASH_SALT,
) -> LocalClassifier:
    """
    Convert a global hashed model to a client's raw vocabulary space for production prediction.

    The global model has hashed vocab/IDF keys. We map weights back to the client's raw vocab
    using the hash function, so the resulting model can predict on raw text.

    Args:
        hashed_model: Global model with hashed vocabulary
        client_raw_vocab: Client's raw vocabulary {token: local_index}
        client_raw_idf: Client's raw IDF {token: float}
        salt: Hashing salt (must match the one used for hashing)

    Returns:
        LocalClassifier with raw vocabulary ready for prediction
    """
    # Build client's hashed vocab for mapping
    client_hashed_vocab = hash_vocab(client_raw_vocab, salt)

    # Map global hashed weights to client's hashed vocab space
    local_weights, local_bias = map_global_to_local(
        global_weights=hashed_model.weights,
        global_bias=hashed_model.bias,
        global_hashed_vocab=hashed_model.vocab,
        local_hashed_vocab=client_hashed_vocab,
    )

    # Create model with client's RAW vocab for prediction
    model = LocalClassifier()
    model.vocab = client_raw_vocab.copy()
    model.idf = client_raw_idf.copy()
    model.weights = local_weights
    model.bias = local_bias
    model.trained = True
    return model


# --- Legacy Model Serialization (raw vocab) ---

def model_to_dict(model: LocalClassifier) -> Dict[str, Any]:
    """Serialize LocalClassifier to transportable dict (raw vocab)."""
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
    return json.dumps(model_to_dict(model), ensure_ascii=False)


def json_to_model(json_str: str) -> LocalClassifier:
    return dict_to_model(json.loads(json_str))


def save_model(model: LocalClassifier, path: str | Path) -> None:
    Path(path).write_text(model_to_json(model), encoding='utf8')


def load_model(path: str | Path) -> LocalClassifier:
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
    return {
        'client_id': client_id,
        'round': round_num,
        'weights_delta': weights_delta,
        'bias_delta': bias_delta,
        'num_samples': num_samples,
        'metrics': metrics or {},
    }


def serialize_update(update: ModelUpdate) -> str:
    return json.dumps(update, ensure_ascii=False)


def deserialize_update(json_str: str) -> ModelUpdate:
    return json.loads(json_str)


# --- Global Model Message (Hashed) ---

def create_global_model_message(
    round_num: int,
    global_hashed_vocab: Dict[str, int],
    global_weights: Weights,
    global_bias: Bias,
    global_hashed_idf: Dict[str, float],
    metrics: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    """
    Create message containing global model for broadcast to clients.

    Uses HASHED vocabulary for privacy - server never sees raw tokens.
    """
    return {
        'round': round_num,
        'global_hashed_vocab': global_hashed_vocab,
        'global_weights': global_weights,
        'global_bias': global_bias,
        'global_hashed_idf': global_hashed_idf,
        'metrics': metrics or {},
    }


def create_global_model_message_legacy(
    round_num: int,
    global_vocab: Dict[str, int],
    global_weights: Weights,
    global_bias: Bias,
    global_idf: Dict[str, float],
    metrics: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    """Legacy: global model message with raw vocabulary."""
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
    """Demonstrate PRIVACY-PRESERVING vocabulary alignment with hashing."""
    print("=" * 60)
    print("Vocabulary Alignment Demo (Hashed - Privacy Preserving)")
    print("=" * 60)

    # Client 1 sees: "phishing", "password", "verify"
    # Client 2 sees: "spam", "offer", "discount", "verify"
    vocab1 = {'phishing': 0, 'password': 1, 'verify': 2}
    vocab2 = {'spam': 0, 'offer': 1, 'discount': 2, 'verify': 3}

    print(f"Client 1 raw vocab: {vocab1}")
    print(f"Client 2 raw vocab: {vocab2}")

    # Clients hash locally before sending to server
    hashed1 = hash_vocab(vocab1)
    hashed2 = hash_vocab(vocab2)
    print(f"\nClient 1 hashed vocab: {hashed1}")
    print(f"Client 2 hashed vocab: {hashed2}")

    # Server builds global vocab from HASHES only (never sees raw tokens)
    global_hashed_vocab = build_global_vocab([hashed1, hashed2])
    print(f"\nGlobal hashed vocab (server sees this): {global_hashed_vocab}")
    # Server only knows hashes, not actual words!

    # Client 1 local weights (4 classes x 3 tokens)
    local_w1 = [
        [0.1, 0.2, 0.3],  # class 0
        [0.4, 0.5, 0.6],  # class 1
        [0.7, 0.8, 0.9],  # class 2
        [1.0, 1.1, 1.2],  # class 3
    ]
    local_b1 = [0.01, 0.02, 0.03, 0.04]

    # Map to global (using hashed vocabularies)
    global_w1, global_b1 = map_weights_to_global(local_w1, local_b1, hashed1, global_hashed_vocab)

    print(f"\nClient 1 local weights shape: {len(local_w1)}x{len(local_w1[0])}")
    print(f"Client 1 global weights shape: {len(global_w1)}x{len(global_w1[0])}")
    print(f"Global weights (class 0): {global_w1[0]}")

    # Map back
    local_w1_back, local_b1_back = map_global_to_local(global_w1, global_b1, global_hashed_vocab, hashed1)
    print(f"\nRound-trip class 0: {local_w1_back[0]}")
    print(f"Original class 0:   {local_w1[0]}")
    print(f"Match: {local_w1_back[0] == local_w1[0]}")

    print("\n✅ Server never saw raw tokens - only hashes!")
    print("=" * 60)


if __name__ == '__main__':
    demo_vocab_alignment()