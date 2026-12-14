# Arquitectura implementada

La aplicación es un nodo local de escritorio. `main.py` inicializa el modelo, la base SQLite y la interfaz Tkinter. La interfaz delega el análisis a `DetectionService`; el servicio coordina `heuristic_engine`, Trie, clasificador y repositorio. El parser usa la biblioteca `email` para archivos `.eml`. El trabajo de análisis se ejecuta en un hilo secundario y los resultados regresan a la interfaz mediante una cola de eventos.

```text
Tkinter UI -> DetectionService -> Parser/Preprocessing
                             |-> Heuristics + Trie
                             |-> TF-IDF + Logistic Regression
                             |-> Risk score / signals
                             -> SQLite Repository
Batch UI -> MaxHeap -> DetectionService
```

El procesamiento de correo no invoca servicios de red.

## Aprendizaje Federado (Educativo) — `app/federated/`

Implementación completa de FedAvg (McMahan et al., 2017) **in-process** para aprendizaje colaborativo sin compartir datos. Sin dependencias externas (no usa Flower/PySyft).

```text
┌─────────────────────────────────────────────────────────────────┐
│                    FEDERATED LEARNING LOOP                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   SERVER                                                         │
│   ┌─────────┐                                                    │
│   │ Global  │◄──────────┐                                        │
│   │ Model   │           │                                        │
│   └────┬────┘           │                                        │
│        │                │                                        │
│        ▼                │                                        │
│   ┌─────────┐    ┌──────┴──────┐    ┌─────────┐                 │
│   │ Select  │───►│  Clients    │───►│ Aggregate│                 │
│   │ Clients │    │  (Local     │    │ (FedAvg) │                 │
│   └─────────┘    │   Train)    │    └────┬────┘                 │
│                  └─────────────┘         │                      │
│                                           │                      │
│                                           ▼                      │
│                                      ┌─────────┐                │
│                                      │ Update  │                │
│                                      │ Global  │                │
│                                      └─────────┘                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Componentes

| Módulo | Responsabilidad |
|--------|-----------------|
| `fedavg.py` | Funciones puras de agregación: `compute_weighted_average`, `aggregate_updates`, `compute_model_delta`. Sin I/O, testeables aisladamente. |
| `messages.py` | Serialización JSON + **alineación de vocabulario** (unión global). Clave: `build_global_vocab`, `map_weights_to_global`, `map_global_to_local`. |
| `client.py` | `FLClient`: recibe modelo global, mapea a vocab local, entrena localmente, computa delta, mapea delta a espacio global, envía `ModelUpdate`. |
| `server.py` | `FLServer`: registra clientes, construye vocab global, inicializa modelo global, ejecuta rondas (selección → broadcast → collect → aggregate), guarda modelo final. |
| `simulation.py` | `run_simulation()`: crea shards no-IID, ejecuta bucle FL completo, guarda `global_model.json` y `history.json`. |

### Estrategia de alineación de vocabularios
Distintos clientes ven tokens distintos → **vocabulario global por unión** (union + orden alfabético determinístico). El cliente mapea sus pesos locales a índices globales (rellena con ceros lo que no tiene). El servidor agrega en espacio global y devuelve modelo global con vocab completo.

### Formato de actualización de modelo
```json
{
  "client_id": "client-1",
  "round": 3,
  "weights_delta": [[...], [...], [...], [...]],  // 4 x vocab_size
  "bias_delta": [...],                            // 4
  "num_samples": 128,
  "metrics": {"accuracy": 0.85}
}
```

### Integración con pipeline existente
El modelo global entrenado vía FL se guarda como `model.json` estándar (vocab, idf, weights, bias) y es **compatible directo** con `DetectionService` y `main.py --self-check`. No requiere cambios en el código de producción.

### Tests federados (16)
- `FedAvgMathTests`: matemática pura (weighted average, delta, validación de shapes)
- `MessageTests`: serialización, alineación vocab, round-trip local↔global
- `FederatedIntegrationTests`: ciclo completo train→split→clients→aggregate→verify

## Evaluación externa — `evaluation/`

Paquete independiente que mide el clasificador sobre correo público real sin tocar el
flujo de la aplicación.

```text
corpora.py   descarga + parseo (SpamAssassin, Enron, Nazario) -> Email[]
dataset.py   normalización, dedup exacto/plantilla, split por grupo, shards Dirichlet
metrics.py   matriz de confusión, P/R/F1 por clase, FP/FN
harness.py   esquemas centralizado / FedAvg / local aislado + evaluación hasheada
real_corpus_eval.py   CLI, agregación de semillas, JSON + reporte Markdown
```

El modelo global de FedAvg solo conoce tokens hasheados, así que la evaluación hashea
el texto de prueba con la sal de la sesión (`harness.hashed_vector`) en vez de exponer
vocabulario crudo al servidor. La ruta está cubierta por
`test_hashed_model_predicts_like_the_raw_model`.

Metodología y resultados: `docs/real-corpus-evaluation.md`.

---

La futura etapa federada en producción requeriría clientes independientes, transporte de red (HTTP/gRPC), TLS, autenticación, tolerancia a fallos y evaluación de filtraciones de actualizaciones; no está implementada aquí.