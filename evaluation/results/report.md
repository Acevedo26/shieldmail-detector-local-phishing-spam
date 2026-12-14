# Evaluación con corpus públicos reales

Generado: 2026-12-14T15:53:16Z

## Configuración

```json
{
  "epochs": 15,
  "lr": 0.18,
  "min_df": 2,
  "max_features": 15000,
  "fl_clients": 3,
  "fl_clients_per_round": 3,
  "fl_rounds": 10,
  "fl_local_epochs": 5,
  "fl_alpha": 0.5,
  "test_ratio": 0.25,
  "max_per_class": 500,
  "seeds": [
    17,
    23,
    42,
    101,
    2026
  ]
}
```

## Corpus

- Mensajes descargados: **42043**
- Descartados por cuerpo vacío: 1307
- Duplicados exactos: 4174
- Duplicados por plantilla: 1709
- Mensajes conservados: **34853**
- Clases: {'phishing': 500, 'safe': 500, 'spam': 500}

| Fuente | Mensajes |
|---|---|
| sa-easy-ham | 2501 |
| sa-easy-ham-2 | 1401 |
| sa-hard-ham | 251 |
| sa-spam | 501 |
| sa-spam-2 | 1398 |
| enron | 33716 |
| nazario-phishing0 | 414 |
| nazario-phishing2 | 1423 |
| nazario-2005 | 438 |

## Protocolo A — partición agrupada (todas las fuentes)

- Filas de entrenamiento: 1125
- Filas de prueba: 375
- Clases en prueba: {'phishing': 125, 'safe': 125, 'spam': 125}

### Resultados por esquema

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---|---|---|---|
| centralized | 0.9493 ± 0.0069 | 0.9387 | 0.9494 ± 0.0068 |
| federated | 0.9232 ± 0.0211 | 0.8907 | 0.9235 ± 0.0209 |
| local_isolated | 0.7052 ± 0.0116 | 0.5413 | 0.6645 ± 0.0114 |

Curva FedAvg (accuracy reservada por ronda): [0.8245, 0.8768, 0.8901, 0.9008, 0.9104, 0.9136, 0.9189, 0.92, 0.9216, 0.9232]

### Detalle por clase

**centralized**

| Clase | Soporte | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | 125 | 0.9352 | 0.9824 | 0.9580 | 43 | 11 |
| spam | 125 | 0.9293 | 0.9408 | 0.9348 | 45 | 37 |
| phishing | 125 | 0.9882 | 0.9248 | 0.9554 | 7 | 47 |
| suspicious | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |

### Matriz de confusión (suma de las 5 semillas)

| Real \ Predicho | safe | spam | phishing | suspicious |
|---|---|---|---|---|
| **safe** | 614 | 11 | 0 | 0 |
| **spam** | 30 | 588 | 7 | 0 |
| **phishing** | 13 | 34 | 578 | 0 |
| **suspicious** | 0 | 0 | 0 | 0 |

### Detalle por clase

**federated**

| Clase | Soporte | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | 125 | 0.9306 | 0.9184 | 0.9192 | 48 | 51 |
| spam | 125 | 0.8774 | 0.9296 | 0.8993 | 87 | 44 |
| phishing | 125 | 0.9851 | 0.9216 | 0.9520 | 9 | 49 |
| suspicious | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |

### Matriz de confusión (suma de las 5 semillas)

| Real \ Predicho | safe | spam | phishing | suspicious |
|---|---|---|---|---|
| **safe** | 574 | 49 | 2 | 0 |
| **spam** | 37 | 581 | 7 | 0 |
| **phishing** | 11 | 38 | 576 | 0 |
| **suspicious** | 0 | 0 | 0 | 0 |

## Protocolo B — cambio de dominio (orígenes de prueba no vistos en ninguna clase)

- Filas de entrenamiento: 1042
- Filas de prueba: 458
- Clases en prueba: {'phishing': 166, 'safe': 125, 'spam': 167}

### Resultados por esquema

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---|---|---|---|
| centralized | 0.8079 ± 0.0000 | 0.8079 | 0.8031 ± 0.0000 |
| federated | 0.7157 ± 0.0820 | 0.5983 | 0.6861 ± 0.1142 |
| local_isolated | 0.5265 ± 0.0866 | 0.2729 | 0.4191 ± 0.1024 |

Curva FedAvg (accuracy reservada por ronda): [0.6585, 0.6782, 0.6917, 0.6991, 0.7048, 0.7092, 0.7127, 0.7131, 0.7149, 0.7157]

### Detalle por clase

**centralized**

| Clase | Soporte | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | 125 | 0.7565 | 0.6960 | 0.7250 | 140 | 190 |
| spam | 167 | 0.7165 | 0.8323 | 0.7701 | 275 | 140 |
| phishing | 166 | 0.9664 | 0.8675 | 0.9143 | 25 | 110 |
| suspicious | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |

### Matriz de confusión (suma de las 5 semillas)

| Real \ Predicho | safe | spam | phishing | suspicious |
|---|---|---|---|---|
| **safe** | 435 | 185 | 5 | 0 |
| **spam** | 120 | 695 | 20 | 0 |
| **phishing** | 20 | 90 | 720 | 0 |
| **suspicious** | 0 | 0 | 0 | 0 |

### Detalle por clase

**federated**

| Clase | Soporte | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | 125 | 0.5537 | 0.8928 | 0.6660 | 516 | 67 |
| spam | 167 | 0.8087 | 0.4335 | 0.4768 | 114 | 473 |
| phishing | 166 | 0.9729 | 0.8663 | 0.9155 | 21 | 111 |
| suspicious | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |

### Matriz de confusión (suma de las 5 semillas)

| Real \ Predicho | safe | spam | phishing | suspicious |
|---|---|---|---|---|
| **safe** | 558 | 66 | 1 | 0 |
| **spam** | 453 | 362 | 20 | 0 |
| **phishing** | 63 | 48 | 719 | 0 |
| **suspicious** | 0 | 0 | 0 | 0 |
