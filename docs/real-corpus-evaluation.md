# Evaluación con corpus públicos reales

Documento de evidencia para la recomendación de prioridad alta "evaluar con corpus
públicos reales, deduplicados y separados por origen o plantilla". Todo lo descrito
aquí es reproducible con el código del repositorio y queda registrado en
`evaluation/results/`.

## 1. Por qué era necesario

La partición sintética usada en el segundo avance no estimaba desempeño real:

- 640 filas generadas desde 16 plantillas determinísticas.
- 62 de los 128 correos de prueba eran duplicados exactos de un correo de entrenamiento.
- Los 128 compartían asunto con algún correo de entrenamiento.

Ese diseño explica el `1,00` de exactitud. Cualquier conclusión sobre el umbral del
95 % requería medir sobre correo real con grupos de plantilla disjuntos.

## 2. Corpus

| Fuente | Contenido | Uso |
|---|---|---|
| SpamAssassin public corpus (`easy_ham`, `easy_ham_2`, `hard_ham`, `spam`, `spam_2`) | correo legítimo y spam de 2003 | entrenamiento y prueba |
| Enron ham/spam dataset (Metsis et al., vía `MWiechmann/enron_spam_data`) | correo corporativo etiquetado ham/spam | entrenamiento y prueba; prueba cruzada |
| Nazario phishing corpus (`phishing0`, `phishing2`, `20051114.mbox`) | phishing real | phishing; prueba cruzada |

`evaluation/corpora.py` descarga las nueve fuentes, las cachea en
`data/real_corpus/raw/` y registra tamaño y SHA-256 en `manifest.json`. La descarga
es idempotente y no usa paquetes de terceros.

### 2.1 Etiquetado

El clasificador tiene cuatro clases, pero los corpus públicos solo aportan tres:
`ham → safe`, `spam → spam`, `phishing → phishing`. **No existe corpus público
etiquetado como `suspicious`**: esa clase se mantiene en el modelo (el motor
heurístico la usa) pero no tiene soporte en la evaluación, por lo que queda fuera
del promedio macro y se reporta con `support: 0`. Es una limitación declarada, no
un resultado maquillado.

### 2.2 Depuración

`evaluation/dataset.py` aplica dos niveles de deduplicación sobre el texto
normalizado (se enmascaran números, URL y direcciones de correo):

1. **Duplicado exacto**: misma materia y mismo cuerpo byte a byte.
2. **Duplicado por plantilla**: mismo mensaje con distinto número de referencia,
   URL o dirección.

Los mensajes con cuerpo normalizado menor a 40 caracteres se descartan. El conteo
de cada categoría se guarda en el reporte.

## 3. Protocolos

### Protocolo A — partición agrupada

Todas las fuentes, 75/25 estratificado **por grupo de plantilla**: una plantilla
completa cae en entrenamiento o en prueba, nunca en ambas. Verificable en las
pruebas (`test_groups_never_straddle_train_and_test`).

### Protocolo B — cambio de dominio

Se entrena con SpamAssassin más dos lotes de Nazario (`phishing0`, `20051114`) y se
prueba con Enron más el lote restante de Nazario (`phishing2`). Todas las clases
existen en entrenamiento, pero **ningún origen de prueba se vio durante el
entrenamiento**: para `safe` y `spam` el dominio cambia por completo (SpamAssassin de
2003 frente a correo corporativo de Enron) y para `phishing` cambia el lote de campaña.
Mide transferencia entre fuentes, que es el escenario real de una organización que
instala el detector con un modelo preentrenado ajeno.

## 4. Esquemas comparados

| Esquema | Descripción |
|---|---|
| `centralized` | un clasificador con todas las filas de entrenamiento |
| `federated` | FedAvg, 3 clientes, Dirichlet(0.5) por clase, rondas y épocas locales configurables |
| `local_isolated` | cada cliente entrenado solo y evaluado sobre el mismo conjunto reservado |

El modelo global vive en el espacio de tokens hasheados, así que se evalúa hasheando
el texto de prueba con la sal de la sesión (`evaluation/harness.hashed_predict`). Una
prueba unitaria verifica que esa ruta predice exactamente igual que el modelo crudo.

## 5. Cómo reproducir

```powershell
# descarga + evaluación completa (5 semillas, 2 protocolos)
py -3 -m evaluation.real_corpus_eval

# solo protocolo agrupado, con corpus ya cacheado
py -3 -m evaluation.real_corpus_eval --skip-download --protocols grouped

# corrida corta para verificar el pipeline
py -3 -m evaluation.real_corpus_eval --skip-download --seeds 1 --max-per-class 120 `
    --epochs 3 --rounds 2 --local-epochs 1 --max-features 5000
```

Salidas: `evaluation/results/real_corpus_results.json` (datos completos) y
`evaluation/results/report.md` (tablas).

## 6. Resultados

Ejecución registrada: 5 semillas `[17, 23, 42, 101, 2026]`, 500 mensajes por clase,
15 épocas de SGD, 10 rondas de FedAvg con 5 épocas locales, `max_features=15000`,
`min_df=2`. Tiempo total: ~9 minutos.

### 6.1 Corpus y depuración

| Concepto | Valor |
|---|---|
| Mensajes descargados | 42.043 |
| Duplicados exactos eliminados | 4.174 |
| Duplicados por plantilla eliminados | 1.709 |
| Cuerpos vacíos o menores a 40 caracteres | 1.307 |
| Mensajes únicos conservados | **34.853** |
| Muestras usadas (500 por clase) | 1.500 |

El 17 % del corpus descargado era redundante. Sin ese filtro, cualquier partición
aleatoria habría medido memoria, no generalización.

### 6.2 Protocolo A — partición agrupada

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---|---|---|---|
| Centralizado | **0,9493** ± 0,0069 | 0,9387 | 0,9494 |
| FedAvg (3 clientes) | **0,9232** ± 0,0211 | 0,8907 | 0,9235 |
| Locales aislados | **0,7052** ± 0,0116 | 0,5413 | 0,6645 |

Curva de FedAvg por ronda (datos reservados):
`0,825 → 0,877 → 0,890 → 0,901 → 0,910 → 0,914 → 0,919 → 0,920 → 0,922 → 0,923`.

Detalle por clase (suma de las 5 semillas, 625 pruebas por clase):

| Clase | Esquema | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | centralizado | 0,9352 | 0,9824 | 0,9580 | 43 | 11 |
| spam | centralizado | 0,9293 | 0,9408 | 0,9348 | 45 | 37 |
| phishing | centralizado | **0,9882** | 0,9248 | 0,9554 | 7 | 47 |
| safe | FedAvg | 0,9306 | 0,9184 | 0,9192 | 48 | 51 |
| spam | FedAvg | 0,8774 | 0,9296 | 0,8993 | 87 | 44 |
| phishing | FedAvg | 0,9851 | 0,9216 | 0,9520 | 9 | 49 |

### 6.3 Protocolo B — cambio de dominio

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---|---|---|---|
| Centralizado | **0,8079** ± 0,0000 | 0,8079 | 0,8031 |
| FedAvg (3 clientes) | **0,7157** ± 0,0820 | 0,5983 | 0,6861 |
| Locales aislados | **0,5265** ± 0,0866 | 0,2729 | 0,4191 |

El centralizado da el mismo valor en las cinco semillas porque su entrenamiento no
depende de la semilla: solo FedAvg varía por el reparto Dirichlet y la selección de
clientes. La desviación de FedAvg (0,082) es ocho veces la del protocolo A.

| Clase | Esquema | Precisión | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| safe | centralizado | 0,7565 | 0,6960 | 0,7250 | 140 | 190 |
| spam | centralizado | 0,7165 | 0,8323 | 0,7701 | 275 | 140 |
| phishing | centralizado | 0,9664 | 0,8675 | 0,9143 | 25 | 110 |
| safe | FedAvg | 0,5537 | 0,8928 | 0,6660 | 516 | 67 |
| spam | FedAvg | 0,8087 | **0,4335** | 0,4768 | 114 | 473 |
| phishing | FedAvg | 0,9729 | 0,8663 | 0,9155 | 21 | 111 |

### 6.4 Lectura de los resultados

1. **El umbral del 95 % no se alcanza, y por poco en un solo escenario.** La partición
   agrupada queda en 0,9493 con el modelo centralizado: 0,7 puntos por debajo del 95 %.
   En cuanto el dominio cambia, cae a 0,8079. El 1,00 sintético anterior no era un
   indicio de calidad: era una consecuencia de la partición.
2. **FedAvg no iguala al centralizado en datos sesgados.** Pierde 2,6 puntos en el
   protocolo A y 9,2 en el B, y en el B su desviación entre semillas es de 8,2 puntos.
   La federación funciona y converge, pero con clientes Dirichlet(0,5) y cambio de
   dominio el reparto de datos pesa más que la agregación. Es un resultado adverso y
   se reporta como tal.
3. **Los locales aislados confirman para qué sirve federar.** 0,7052 y 0,5265 frente a
   0,9232 y 0,7157: un cliente solo, con un fragmento sesgado, es mucho peor que el
   modelo colectivo. La federación aporta frente al aislamiento aunque no llegue al
   centralizado.
4. **El error peligroso no es el falso positivo de phishing, es el de spam.** La
   precisión de phishing es altísima (0,9882 en A, 0,9664 en B, apenas 7 y 25 falsos
   positivos sobre 625 y 830 pruebas). El daño está en el otro lado: phishing real
   clasificado como `spam` (34 casos en A) y `spam` legítimo clasificado como `safe`
   (30 en A, 453 en B con FedAvg). Para un despliegue real, ese es el punto a atacar.
5. **`suspicious` no existe en los datos.** Cero soporte en los dos protocolos. La
   clase sigue siendo útil para el motor heurístico, pero no está validada y no se
   puede afirmar nada sobre su precisión.

## 7. Límites de esta evaluación

- Los corpus tienen 2003-2005 como fecha dominante; el vocabulario no representa
  campañas actuales.
- La clase `suspicious` no tiene soporte real.
- El protocolo B mide transferencia, no adaptación: no hay ajuste fino con datos
  del dominio destino.
- Sigue siendo TF-IDF con regresión logística; no hay modelos de lenguaje ni
  inspección de adjuntos, URLs activas ni autenticación de correo.
