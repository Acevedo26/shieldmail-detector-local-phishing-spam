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

El procesamiento de correo no invoca servicios de red. La futura etapa federada requerirá clientes independientes, servidor agregador, FedAvg y evaluación de filtraciones de actualizaciones; no está implementada aquí.
