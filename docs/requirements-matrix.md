# Matriz de requerimientos

| ID | Requisito | Estado | Evidencia |
|---|---|---|---|
| RF-01 | Ingreso manual de correo | Implementado | Pestaña Analizar |
| RF-02 | Importación `.eml` | Implementado | Parser y muestras |
| RF-03 | Análisis local sin llamadas de red | Implementado | Código de servicios |
| RF-04 | Búsqueda de patrones Trie | Implementado | `app/structures/trie.py` |
| RF-05 | Cuatro clases | Implementado | Clasificador local |
| RF-06 | Riesgo y señales explicativas | Implementado | Motor heurístico |
| RF-07 | Persistencia de análisis | Implementado | SQLite |
| RF-08 | Historial | Implementado | Pestaña Historial |
| RF-09 | Retroalimentación humana | Implementado | Tabla feedback |
| RF-10 | Administración de patrones | Implementado | Pestaña Patrones |
| RF-11 | Priorización por Max-Heap | Implementado | Análisis por lotes `.eml` |
| RF-12 | Resumen de actividad | Implementado | Panel Resumen |
| RF-13 | Versión y métricas del modelo | Implementado | Tabla model_versions |

El alcance no incluye aprendizaje federado, cifrado en reposo, autenticación SPF/DKIM/DMARC ni integración con proveedores de correo.
