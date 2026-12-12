# Federated Learning — Feature Document

## Objective
Implement a functional initial version of Federated Learning (FL) for the phishing/spam detector. Educational focus: understand FL concepts while building.

## Branch
`feat/federated-learning`

## Delivery Strategy
`ask-on-risk`

## Test Runner
`py -3 -m unittest discover -s tests -v`

## Background: What is Federated Learning?

### Core Concept
Instead of collecting all data in one place to train a model, **the model goes to the data**. Each client (device/node) trains locally on its own data, then sends only **model updates** (weights) to a central server. The server aggregates these updates into a global model.

### Why FL for Phishing Detection?
- **Privacy**: Emails never leave the user's device
- **Heterogeneity**: Different users see different phishing patterns
- **Scale**: Can leverage many devices without central data collection
- **Adaptability**: Global model learns from diverse attack patterns

### Key Components
```
┌─────────────────────────────────────────────────────────────┐
│                    FEDERATED LEARNING LOOP                   │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│   SERVER                                                    │
│   ┌─────────┐                                               │
│   │ Global  │◄──────────┐                                   │
│   │ Model   │           │                                   │
│   └────┬────┘           │                                   │
│        │                │                                   │
│        ▼                │                                   │
│   ┌─────────┐    ┌──────┴──────┐    ┌─────────┐            │
│   │ Select  │───►│  Clients    │───►│ Aggregate│            │
│   │ Clients │    │  (Local     │    │ (FedAvg) │            │
│   └─────────┘    │   Train)    │    └────┬────┘            │
│                  └─────────────┘         │                 │
│                                           │                 │
│                                           ▼                 │
│                                      ┌─────────┐           │
│                                      │ Update  │           │
│                                      │ Global  │           │
│                                      └─────────┘           │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### FedAvg Algorithm (McMahan et al., 2017)
```
For each round t = 1, 2, ...:
  1. Server selects subset of clients C_t
  2. Server sends global model w_t to selected clients
  3. Each client k ∈ C_t:
     - Computes local update: w_{t+1}^k = ClientUpdate(w_t, D_k)
       (runs E epochs of SGD on local data D_k)
     - Sends w_{t+1}^k back to server
  4. Server aggregates: w_{t+1} = Σ (n_k / n) * w_{t+1}^k
     (weighted average by data size n_k)
```

## Current State Analysis

### What We Have (Single Node)
- `LocalClassifier`: TF-IDF + Logistic Regression (softmax)
- Features: unigrams + bigrams, TF-IDF weighted, L2 normalized
- Training: SGD with LR decay + L2 regularization
- Serialization: JSON (vocab, idf, weights, bias)
- Data: Synthetic dataset (640 samples, 4 classes)

### What We Need for FL
| Component | Status | Notes |
|-----------|--------|-------|
| Client-side training | ✅ Exists | `LocalClassifier.fit()` |
| Model serialization | ✅ Exists | `save()` / `load()` |
| Server aggregation | ❌ Missing | Need FedAvg implementation |
| Client management | ❌ Missing | Need client registry, selection |
| Communication protocol | ❌ Missing | Need message format, transport |
| Round orchestration | ❌ Missing | Need FL loop coordinator |

## Design Decisions (Educational Focus)

### 1. Keep It Simple
- **No external dependencies** (like Flower, PySyft) — implement core FL ourselves
- **JSON over HTTP** for communication — human readable, debuggable
- **In-process simulation first** — run server + clients in same process for learning
- **Extend existing `LocalClassifier`** — don't rewrite, wrap

### 2. Architecture
```
app/
├── federated/
│   ├── __init__.py
│   ├── client.py          # Client logic: local train + send update
│   ├── server.py          # Server logic: aggregate + broadcast
│   ├── messages.py        # Serialization: ModelUpdate, GlobalModel
│   ├── fedavg.py          # Pure aggregation logic (testable in isolation)
│   └── simulation.py      # In-process simulation for learning
├── ml/
│   └── classifier.py      # UNCHANGED - core model
└── database/
    └── repository.py      # UNCHANGED - local persistence
```

### 3. Data Partitioning (Simulation)
- Split synthetic dataset into N client shards
- Each client gets disjoint subset (non-IID for realism)
- Labels distributed differently per client

### 4. Model Update Format
```json
{
  "client_id": "client-1",
  "round": 3,
  "weights_delta": [[...], [...], [...], [...]],  // 4 x vocab_size
  "bias_delta": [...],                            // 4
  "num_samples": 128,
  "metrics": {"accuracy": 0.85, "loss": 0.42}
}
```

## Specs

### S1: FedAvg Aggregation Logic (Core)
**Requirement**: Pure function `aggregate(updates: List[ModelUpdate], current_model: LocalClassifier) -> LocalClassifier` implementing weighted average by `num_samples`.
**Acceptance**: Unit test verifies mathematical correctness with known inputs.

### S2: Model Update Serialization
**Requirement**: Serialize/deserialize `LocalClassifier` weights + deltas to/from JSON. Handle vocab alignment (different clients may have different vocabularies).
**Acceptance**: Round-trip serialization preserves model behavior.

### S3: Client Simulator
**Requirement**: `FLClient` class that: receives global model, trains locally on its shard, computes delta, returns `ModelUpdate`.
**Acceptance**: Client can run 1 local epoch and produce valid update.

### S4: Server Orchestrator
**Requirement**: `FLServer` class that: manages client registry, runs rounds, selects clients, aggregates updates, tracks history.
**Acceptance**: Can run 3+ rounds with 3+ simulated clients.

### S5: In-Process Simulation
**Requirement**: `run_simulation(num_clients=3, num_rounds=5, clients_per_round=2)` function that demonstrates full FL loop with logging.
**Acceptance**: Runs end-to-end, prints round metrics, global model improves.

### S6: Vocabulary Alignment Strategy
**Requirement**: Handle case where clients have different vocabularies (different words seen). Strategy: **global vocab union** — server builds unified vocab, clients pad missing dims with zeros.
**Acceptance**: Simulation works with non-IID data shards having different tokens.

### S7: Integration with Existing Pipeline
**Requirement**: After FL simulation, global model can be saved as `model.json` and used by existing `DetectionService` without code changes.
**Acceptance**: `py -3 main.py --self-check` works with FL-trained model.

## Tasks

| ID | Specs | Route | Commit | Status |
|----|-------|-------|--------|--------|
| T1 | S1 | inline | feat(fl): implement FedAvg aggregation in fedavg.py + unit tests | ✅ Done |
| T2 | S2 | inline | feat(fl): model update serialization with vocab alignment | ✅ Done |
| T3 | S3 | inline | feat(fl): FLClient with local training on data shard | ✅ Done |
| T4 | S4 | inline | feat(fl): FLServer with round orchestration | ✅ Done |
| T5 | S5 | inline | feat(fl): in-process simulation demo | ✅ Done |
| T6 | S6 | inline | feat(fl): global vocab union strategy | ✅ Done |
| T7 | S7 | inline | feat(fl): integration — save global model for production use | ✅ Done |

## Log
L1: User requested initial functional FL implementation with educational focus.
L2: Created feature document with specs and task breakdown.
L3: Implemented FedAvg aggregation (fedavg.py) with unit tests — all math tests pass.
L4: Implemented model serialization & vocab alignment (messages.py) — round-trip tests pass.
L5: Implemented FLClient with local training, delta computation, global vocab mapping.
L6: Implemented FLServer with client selection, broadcasting, aggregation, history tracking.
L7: Implemented in-process simulation (simulation.py) with non-IID data shards.
L8: Verified integration: FL-trained global_model.json works with existing DetectionService.
L9: All 32 tests pass (16 original + 16 FL).