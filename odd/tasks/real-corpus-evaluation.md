# Feature: evaluación con corpus públicos reales (punto 1)

Objetivo: medir el clasificador de ShieldMail sobre correos reales (SpamAssassin, Enron, Nazario),
deduplicados y separados por plantilla/origen, y actualizar la documentación con números medidos.
Branch: `main`. Runner: `py -3 -m unittest discover -s tests`.

## Specs

- **S1** — Descargar y cachear el corpus público sin dependencias externas: SpamAssassin
  (`20030228_easy_ham`, `easy_ham_2`, `hard_ham`, `spam`, `spam_2`, `.tar.bz2`), Enron
  (`enron_spam_data.zip`) y Nazario (`phishing0.mbox`, `phishing2.mbox`, `20051114.mbox`).
  Cache en `data/real_corpus/raw/`, descarga idempotente.
- **S2** — Deduplicar en dos niveles: duplicado exacto (texto normalizado) y duplicado por plantilla
  (números, URL y correos enmascarados). Reportar cuántos se eliminaron por fuente.
- **S3** — Separar entrenamiento y prueba por grupo (plantilla/origen), nunca por fila: un grupo
  entero cae en train o en test. Verificable: intersección de claves de plantilla vacía.
- **S4** — Evaluar tres esquemas sobre datos reservados, 5 semillas: centralizado, FedAvg
  (3 clientes, Dirichlet 0.5, 5 épocas locales, 10 rondas) y modelos locales aislados.
- **S5** — Reportar accuracy, macro-F1 sobre clases con soporte, precisión/recall/F1 por clase,
  matriz de confusión y falsos positivos/negativos por categoría. La clase `suspicious` no tiene
  corpus real: se documenta sin soporte, no se inventa.
- **S6** — Pruebas unitarias del módulo de evaluación sin red ni descargas (fixtures inline).
- **S7** — Documentación actualizada con los números medidos: README, matriz de requerimientos,
  `docs/dataset_info`, capítulo 5 (sección 5.9) y documento nuevo `docs/real-corpus-evaluation.md`.

## Tasks

- [x] T1 — `LocalClassifier.fit(min_df, max_features)` retrocompatible (S1,S4)
- [x] T2 — `evaluation/corpora.py`: descarga, parseo, cache (S1)
- [x] T3 — `evaluation/dataset.py`: normalización, dedup, split por grupo, shards Dirichlet (S2,S3)
- [x] T4 — `evaluation/metrics.py`: matriz de confusión, P/R/F1, FP/FN (S5)
- [x] T5 — `evaluation/harness.py` + `evaluation/real_corpus_eval.py`: esquemas y CLI (S4,S5)
- [x] T6 — `tests/test_real_corpus.py` (S6)
- [x] T7 — Ejecutar la evaluación y congelar resultados en `evaluation/results/` (S4,S5)
- [x] T8 — Actualizar documentación (S7)

## Log

L1 (request): "implementenos el punto 1 y actualiza la doc"

L2 (evidencia): corpus descargado y deduplicado — 42.043 mensajes, 34.853 únicos
(4.174 duplicados exactos, 1.709 por plantilla, 1.307 cuerpos vacíos).

L3 (decisiones):
- `evaluation/` como paquete aparte; nada de red en tests.
- Clase `suspicious` sin corpus real: soporte 0, fuera del macro. Declarado.
- Fix en `app/federated/server.py`: el IDF global se hasheaba dentro del bucle por
  token (O(V_global × clientes × V_cliente)); se hashea una vez por cliente. Sin este
  fix la evaluación con vocabularios reales no termina.
- Harness reutiliza la sal de sesión al inicializar clientes: evita que
  `FLServer.run()` reentrene a todos los clientes para cambiar de sal.
- `max_features`/`min_df` necesarios: sin tope, el vocabulario de bigramas sobre
  correo real crece sin control.
- Protocolo B corregido: entrenar solo con SpamAssassin dejaba `phishing` sin
  ejemplos; ahora entrena SA + 2 lotes Nazario y prueba Enron + 1 lote Nazario.
- Config final: 500/clase, 15 épocas, 10 rondas FL, 5 épocas locales,
  max_features 15000, 5 semillas. Con 800/clase el run pasaba de 4 min/semilla.

L4 (resultados): protocolo A — centralizado 0,9493 ± 0,0069; FedAvg 0,9232 ± 0,0211;
locales 0,7052. Protocolo B — centralizado 0,8079; FedAvg 0,7157 ± 0,0820; locales
0,5265. Umbral 95 % no alcanzado. FedAvg NO iguala al centralizado con datos sesgados
(2,6 pts en A, 9,2 en B). `suspicious` con soporte 0. Resultados en
`evaluation/results/real_corpus_results.json` y `report.md`.

