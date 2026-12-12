# Matriz de requerimientos

## Núcleo local (implementado)

| ID | Requisito | Estado | Evidencia |
|---|---|---|---|
| RF-01 | Ingreso manual de correo | Implementado | Pestaña Analizar |
| RF-02 | Importación `.eml` | Implementado | Parser y muestras |
| RF-03 | Análisis local sin llamadas de red | Implementado | Código de servicios |
| RF-04 | Búsqueda de patrones Trie | Implementado | `app/structures/trie.py` |
| RF-05 | Cuatro clases (safe, spam, phishing, suspicious) | Implementado | Clasificador local |
| RF-06 | Riesgo y señales explicativas | Implementado | Motor heurístico |
| RF-07 | Persistencia de análisis | Implementado | SQLite |
| RF-08 | Historial | Implementado | Pestaña Historial |
| RF-09 | Retroalimentación humana | Implementado | Tabla feedback |
| RF-10 | Administración de patrones (CRUD + activar/desactivar) | Implementado | Pestaña Patrones + soft-delete |
| RF-11 | Priorización por Max-Heap | Implementado | Análisis por lotes `.eml` |
| RF-12 | Resumen de actividad (dashboard) | Implementado | Panel Resumen |
| RF-13 | Versión y métricas del modelo | Implementado | Tabla model_versions |

## Aprendizaje Federado — Educativo (implementado en `app/federated/`)

| ID | Requisito | Estado | Evidencia |
|---|---|---|---|
| FL-01 | Agregación FedAvg (promedio ponderado por muestras) | Implementado | `fedavg.py` + tests |
| FL-02 | Serialización de actualizaciones de modelo (JSON) | Implementado | `messages.py` + tests |
| FL-03 | Alineación de vocabularios (unión global determinística) | Implementado | `messages.py` + tests |
| FL-04 | Cliente FL: entrenamiento local + cómputo de delta | Implementado | `client.py` + tests |
| FL-05 | Servidor FL: selección, broadcast, agregación, historial | Implementado | `server.py` + tests |
| FL-06 | Simulación in-process con shards no-IID | Implementado | `simulation.py` |
| FL-07 | Modelo global exportable a `model.json` estándar | Implementado | `server.save_global_model()` |
| FL-08 | Tests unitarios de matemática FedAvg | Implementado | `test_federated.py` (8 tests) |
| FL-09 | Tests de serialización y alineación vocab | Implementado | `test_federated.py` (5 tests) |
| FL-10 | Tests de integración end-to-end | Implementado | `test_federated.py` (3 tests) |

## Alcance no incluido

- Aprendizaje federado en producción (transporte de red, TLS, autenticación, tolerancia a fallos, evaluación de privacidad)
- Cifrado en reposo (SQLite)
- Autenticación SPF/DKIM/DMARC
- Integración con proveedores de correo
- Inspección de adjuntos o análisis de enlaces activos

## Métricas del modelo actual (sintético)

| Métrica | Valor |
|---|---|
| Accuracy | 1.000 |
| Precision (macro) | 1.000 |
| Recall (macro) | 1.000 |
| F1 (macro) | 1.000 |
| Test samples | 128 |
| Train samples | 512 |
| Vocabulario | 199 tokens |

*Dataset 100% sintético; métricas no generalizan a correo real.*