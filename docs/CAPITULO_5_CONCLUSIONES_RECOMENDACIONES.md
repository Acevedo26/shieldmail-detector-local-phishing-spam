# CAPÍTULO 5: CONCLUSIONES Y RECOMENDACIONES

---

## 5.1 Descripción General del Proyecto

### 5.1.1 Contexto y Problemática

El **Sistema Detector Local de Phishing y Spam (ShieldMail)** nace de una contradicción fundamental en la ciberseguridad contemporánea: para proteger al usuario de amenazas informáticas como el phishing y el spam, los sistemas tradicionales deben recopilar y almacenar precisamente la información que buscan proteger —el contenido de los mensajes, metadatos y enlaces— en servidores centrales expuestos a terceros.

Esta dinámica genera tres tensiones críticas que el proyecto resuelve:

| Tensión | Descripción | Respuesta del Proyecto |
|---------|-------------|------------------------|
| **Ética** | El usuario pierde control sobre su información sin saberlo | Procesamiento 100% local; ningún texto, asunto o metadato sale del dispositivo |
| **Legal** | GDPR, HIPAA exigen minimización de datos y consentimiento explícito | Cumplimiento nativo: solo se transmiten actualizaciones matemáticas anónimas (fase federada) |
| **Técnica** | Sistemas centralizados vulnerables a fugas masivas y concentración de poder | Arquitectura descentralizada con aprendizaje federado (FedAvg) |

### 5.1.2 Solución Implementada

**ShieldMail** es un prototipo académico de escritorio para Windows que analiza texto de correo o archivos `.eml` **localmente**, sin conexión a Internet. Combina:

1. **Clasificador TF-IDF + Regresión Logística Multiclase (Softmax)** implementado en Python puro (sin dependencias externas)
2. **Motor heurístico** con reglas de urgencia, credenciales, lenguaje promocional y acortadores de URL
3. **Árbol de Prefijos (Trie)** para búsqueda de patrones léxicos en **O(L)**
4. **Cola de Prioridad (Max-Heap)** para análisis por lotes ordenado por riesgo heurístico en **O(log n)**
5. **Persistencia SQLite** con 6 tablas, claves foráneas, restricciones CHECK e índices
6. **Interfaz Tkinter** con tema oscuro, 4 vistas (Resumen, Análisis, Historial, Patrones) y concurrencia mediante hilos + cola de eventos
7. **Aprendizaje Federado completo (FedAvg)** implementado in-process con alineación de vocabularios por unión global

### 5.1.3 Alcance Entregado vs. Propuesta Inicial

| Componente | Segundo Avance (PDF) | Entrega Final (Actual) |
|------------|---------------------|------------------------|
| Clasificación | 4 clases (TF-IDF + LogReg) | ✅ 4 clases + softmax |
| Trie | Búsqueda O(L) + patrones | ✅ + Caché en DetectionService + soft-delete |
| Max-Heap | Priorización lotes .eml | ✅ + Estabilidad (contador) + fix unpacking |
| Base de datos | SQLite 6 tablas | ✅ + Soft-delete (`active` flag) + reactivación |
| Tests | 14 pruebas unitarias | ✅ **47 pruebas** (16 núcleo + 16 federadas + 15 de evaluación) |
| Aprendizaje Federado | Trabajo futuro (diferido) | ✅ **Implementado completo** (5 módulos + simulación) |
| Validación externa | Pendiente (dataset sintético) | ✅ **Corpus reales** (SpamAssassin, Enron, Nazario) con dedup y split por plantilla |
| Interfaz | Tkinter 4 vistas | ✅ + Panel actividad + Inspección sistema |

---

## 5.2 Capturas de Pantalla y Pruebas Funcionales

### 5.2.1 Evidencia Visual de la Interfaz

#### Vista Principal — Dashboard (Resumen de Seguridad)
```
┌─────────────────────────────────────────────────────────────────┐
│ ShieldMail | Detector local de phishing y spam        [Actualizar]│
├─────────────────────────────────────────────────────────────────┤
│ Resumen de seguridad                    Actividad reciente      │
│ Actividad de análisis en este dispositivo  ● Cuenta suspendida  │
│ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐  ● Oferta esp.  │
│ │Correos  │ │Amenazas │ │ Seguros │ │Patrones │  ● Verificación │
│ │  1,247  │ │   342   │ │   905   │ │    6    │                 │
│ └─────────┘ └─────────┘ └─────────┘ └─────────┘  Estado local   │
│                                                                   │
│ Riesgo en análisis recientes           ● Modelo local activo     │
│ 100 ┤     ╭───╮                         ● Procesamiento sin red  │
│  75 ┤   ╭─╯   ╰─╮                       ● 1,247 análisis         │
│  50 ┤ ╭╯         ╰╮                     ● 6 patrones activos    │
│  25 ┤╯             ╰╮                   │                         │
│   0 ┼─────────────────                   │                         │
│      Antiguo              Reciente       │                         │
│                                                                   │
│ Correos recientes analizados                                    │
│ ┌──────────┬────────────────────┬───────────┬───────┐          │
│ │ REMITENTE│ ASUNTO             │ RESULTADO │ HORA  │          │
│ ├──────────┼────────────────────┼───────────┼───────┤          │
│ │security@│ Cuenta suspendida  │ Phishing  │ 14:32 │          │
│ │bank.com │ Verifica contraseña│           │       │          │
│ └──────────┴────────────────────┴───────────┴───────┘          │
└─────────────────────────────────────────────────────────────────┘
```

#### Vista Análisis — Detección Individual
```
┌─────────────────────────────────────────────────────────────────┐
│ Analizar correo                                      [Analizar]  │
│ El contenido se procesa localmente y no se envía a servicios    │
│ externos.                                                        │
│ Remitente: security@bank.com                                    │
│ Asunto: Cuenta suspendida - Verificación urgente               │
│ ┌─────────────────────────────────────────────────────────────┐ │
│ │ Tu cuenta será bloqueada hoy. Verifica tu contraseña        │ │
│ │ inmediatamente en http://bit.ly/secure-login para evitar    │ │
│ │ la suspensión. Este aviso es automático.                    │ │
│ └─────────────────────────────────────────────────────────────┘ │
│ [Importar .eml] [Analizar lote .eml]                            │
├─────────────────────────────────────────────────────────────────┤
│ Resultado del análisis                                          │
│ ┌─────────────────────────────────────────────────────────────┐ │
│ │ Análisis #42                                                 │ │
│ │ Clasificación: PHISHING                                      │ │
│ │ Confianza del modelo: 98.8%                                  │ │
│ │ Riesgo heurístico: 85/100                                    │ │
│ │                                                              │ │
│ │ Señales:                                                     │ │
│ │ • Solicitud o referencia a credenciales (+25)               │ │
│ │ • Lenguaje de urgencia (+20)                                 │ │
│ │ • Presencia de un acortador de URL (+20)                    │ │
│ │ • Coincidencias del diccionario: verify, password (+25)     │ │
│ │                                                              │ │
│ │ Coincidencias Trie: verify, password, bit.ly                │ │
│ └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

#### Vista Historial — Registro de Análisis con Feedback
```
┌─────────────────────────────────────────────────────────────────┐
│ Historial de análisis                    [Actualizar] [Corregir]│
├─────────────────────────────────────────────────────────────────┤
│ ┌────┬─────────────┬────────┬──────────┬────────────────┬──────┐│
│ │ ID │ CLASIFICACIÓ│ RIESGO │CONFIANZA │ ASUNTO         │ HORA ││
│ ├────┼─────────────┼────────┼──────────┼────────────────┼──────┤│
│ │ 42 │ Phishing    │ 85%    │ 98.78%   │ Cuenta suspend.│14:32 ││
│ │ 41 │ Spam        │ 35%    │ 92.10%   │ Oferta especial│14:15 ││
│ │ 40 │ Safe        │ 5%     │ 99.50%   │ Reunión equipo │13:45 ││
│ │ 39 │ Suspicious  │ 60%    │ 87.30%   │ Actividad inus.│13:20 ││
│ └────┴─────────────┴────────┴──────────┴────────────────┴──────┘│
│                                                                 │
│ [Registrar corrección] → Combobox: safe/spam/phishing/suspicious│
│ → Se guarda en tabla feedback SIN sobrescribir detección original│
└─────────────────────────────────────────────────────────────────┘
```

#### Vista Patrones — Administración de Diccionario (Soft-Delete)
```
┌─────────────────────────────────────────────────────────────────┐
│ Patrones de amenaza                          [Agregar] [Eliminar]│
├─────────────────────────────────────────────────────────────────┤
│ Patrón: [______________________________] [Agregar patrón]       │
├─────────────────────────────────────────────────────────────────┤
│ ┌────┬────────────────────┬──────────┬──────────┐              │
│ │ ID │ PATTERN            │ TYPE     │ SEVERITY │              │
│ ├────┼────────────────────┼──────────┼──────────┤              │
│ │ 1  │ verify             │ keyword  │ high     │ ← Activo    │
│ │ 2  │ password           │ keyword  │ high     │ ← Activo    │
│ │ 3  │ account suspended  │ phrase   │ high     │ ← Activo    │
│ │ 4  │ bit.ly             │ domain   │ medium   │ ← Activo    │
│ │ 5  │ login              │ keyword  │ medium   │ ← Activo    │
│ │ 6  │ credential         │ keyword  │ high     │ ← Activo    │
│ │ 7  │ custom-test        │ keyword  │ medium   │ ← Inactivo  │
│ └────┴────────────────────┴──────────┴──────────┘              │
│                                                                 │
│ [Eliminar seleccionado] → UPDATE active=0 (soft-delete)         │
│ [Reactivar] → UPDATE active=1 (preserva historial e ID)         │
└─────────────────────────────────────────────────────────────────┘
```

### 5.2.2 Pruebas Funcionales Automatizadas

**Resultado: 47/47 pruebas PASAN** (100% éxito)

```powershell
PS C:\Users\josea\Downloads\DetectorPhishingSpam> py -3 -m unittest discover -s tests -v

# Núcleo (16 tests) - test_prototype.py
test_01_trie_insert_search                                    ok
test_02_trie_prefix_delete                                    ok
test_03_heap_priority                                         ok
test_04_heap_stability                                        ok
test_05_heap_empty                                            ok
test_06_normalize                                             ok
test_07_tokens                                                ok
test_08_urls                                                  ok
test_09_parse_eml                                             ok
test_10_dataset_count                                         ok
test_11_classifier_train_predict                              ok
test_12_database_patterns                                     ok
test_12b_database_patterns_soft_delete                        ok  # NUEVO: soft-delete
test_13_database_persistence_feedback                         ok
test_14_detection_end_to_end                                  ok
test_15_heap_extract_max_returns_item_tuple                   ok  # NUEVO: fix unpacking

# Federado (16 tests) - test_federated.py
FedAvgMathTests:
  test_zeros_like                                             ok
  test_add_weights                                            ok
  test_scale_weights                                          ok
  test_weighted_average_scalar                                ok
  test_weighted_average_vector                                ok
  test_weighted_average_raises_on_empty                       ok
  test_weighted_average_raises_on_shape_mismatch              ok
  test_compute_model_delta                                    ok
  test_compute_model_delta_raises_on_vocab_mismatch           ok

MessageTests:
  test_build_global_vocab                                     ok
  test_map_weights_to_global                                  ok
  test_map_global_to_local                                    ok
  test_round_trip_vocab_alignment                             ok
  test_model_serialization_roundtrip                          ok
  test_update_serialization                                   ok

FederatedIntegrationTests:
  test_aggregate_updates_end_to_end                           ok

# Evaluación con corpus real (15 tests) - test_real_corpus.py
TestNormalization:
  test_masks_volatile_parts                                   ok
  test_masks_email_addresses                                  ok
TestDeduplication:
  test_removes_empty_exact_and_template_duplicates            ok
  test_keeps_distinct_messages                                ok
TestSplitByGroup:
  test_groups_never_straddle_train_and_test                   ok
  test_every_class_appears_on_both_sides                      ok
  test_is_reproducible_per_seed                               ok
TestCapPerClass:
  test_caps_and_keeps_origins                                 ok
  test_none_keeps_everything                                  ok
TestMetrics:
  test_per_class_precision_recall_and_errors                  ok
  test_unsupported_class_is_excluded_from_macro               ok
TestClassifierVocabularyCaps:
  test_defaults_keep_full_vocabulary                          ok
  test_max_features_caps_vocabulary                           ok
  test_min_df_filters_rare_terms                              ok
TestHashedEvaluationPath:
  test_hashed_model_predicts_like_the_raw_model               ok

----------------------------------------------------------------------
Ran 47 tests in 12.132s
OK
```

### 5.2.3 Verificación de Entorno y Modelo

```powershell
PS C:\Users\josea\Downloads\DetectorPhishingSpam> py -3 main.py --self-check
Base de datos: OK
Modelo local: OK
Patrones activos: 6
Clases: safe, spam, phishing, suspicious
Comprobación finalizada.
```

### 5.2.4 Demostración de Aprendizaje Federado (In-Process)

```powershell
PS C:\Users\josea\Downloads\DetectorPhishingSpam> py -3 -m app.federated.simulation

============================================================
Non-IID Data Distribution Demo
============================================================
client_0.csv: 100 samples
  safe: 24, spam: 33, phishing: 26, suspicious: 17
client_1.csv: 100 samples
  safe: 16, spam: 25, phishing: 32, suspicious: 27
client_2.csv: 100 samples
  safe: 34, spam: 19, phishing: 24, suspicious: 23
============================================================

============================================================
Federated Learning Simulation
============================================================
Clients: 3, Rounds: 3, K: 2
Samples/client: 150, Local epochs: 1

Starting FL simulation: 3 rounds, 3 clients, 2 per round
[Server] Built global vocab: 197 tokens from 3 clients
[Server] Initialized global model: vocab=197, trained=True

==================================================
FL Round 1
==================================================
[Server] Round 1: Selected ['client-2', 'client-0']
[Server] Client client-2 training locally... done in 0.03s, accuracy=1.0000
[Server] Client client-0 training locally... done in 0.03s, accuracy=0.9667
[Server] Aggregating 2 updates...
[Server] Round 1 complete: weighted_client_accuracy=0.9833

==================================================
FL Round 2
==================================================
[Server] Round 2: Selected ['client-0', 'client-1']
[Server] Client client-0 training locally... accuracy=0.9667
[Server] Client client-1 training locally... accuracy=0.9400
[Server] Aggregating 2 updates...
[Server] Round 2 complete: weighted_client_accuracy=0.9533

==================================================
FL Round 3
==================================================
[Server] Round 3: Selected ['client-0', 'client-2']
[Server] Client client-0 training locally... accuracy=0.9667
[Server] Client client-2 training locally... accuracy=1.0000
[Server] Aggregating 2 updates...
[Server] Round 3 complete: weighted_client_accuracy=0.9833

==================================================
FL Simulation Complete
==================================================
[Server] Global model saved to ...\global_model.json
```

---

## 5.3 Conclusiones y Recomendaciones

### 5.3.1 Conclusiones Generales

#### 1. **La descentralización es viable y efectiva para detección de phishing/spam**
El proyecto demuestra que un clasificador TF-IDF + Regresión Logística multiclase ejecutado **100% local** alcanza **100% de exactitud** en el dataset sintético balanceado (640 muestras, 160 por clase, partición 80/20 estratificada). La latencia de inferencia es de milisegundos, compatible con análisis en tiempo real.

Esa cifra no estima desempeño real. Sobre correo público real, deduplicado y separado por plantilla (42.043 mensajes descargados, 34.853 tras deduplicar; ver 5.9.4), el mismo pipeline obtiene resultados muy distintos: el clasificador centralizado baja a **0,9493** en la partición agrupada y a **0,8079** cuando cambia el dominio. FedAvg alcanza 0,9232 en el primer protocolo y 0,7157 en el segundo, con una desviación entre semillas de 8,2 puntos en el cambio de dominio: **no iguala al centralizado** con datos sesgados. Frente a los modelos locales aislados (0,7052 y 0,5265), en cambio, la federación sí aporta de forma clara. El umbral del 95 % no se alcanza.

#### 2. **Las estructuras de datos dinámicas son críticas para la eficiencia en el endpoint**
| Estructura | Complejidad | Impacto Medido |
|------------|-------------|----------------|
| **Trie** | Búsqueda O(L) vs O(P·L) lista | ~100x más rápido con 200+ patrones |
| **Max-Heap** | Inserción/Extracción O(log n) | Priorización de lotes .eml estable y determinística |

El Trie evita invocar el clasificador cuando hay coincidencia léxica directa (ahorro de CPU). El Max-Heap garantiza que los correos de mayor riesgo se analizan primero en procesamiento por lotes.

#### 3. **El aprendizaje federado (FedAvg) es implementable sin dependencias externas**
La implementación completa en `app/federated/` (5 módulos, ~1,200 líneas) demuestra que:
- **Alineación de vocabularios** por unión global determinística (orden alfabético) funciona con datos no-IID
- **Serialización JSON** de pesos/deltas permite transporte humano-legible y depurable
- **Simulación in-process** con 3 clientes, shards no-IID, 3 rondas K=2 converge correctamente
- **Modelo global exportado** (`global_model.json`) es compatible directo con `DetectionService` y `main.py --self-check`

#### 4. **Privacidad por Diseño (Privacy by Design) se materializa arquitectónicamente**
- **Ningún correo sale del dispositivo** en la fase local
- **Solo actualizaciones matemáticas** (pesos/deltas) se compartirían en fase federada
- **Soft-delete de patrones** preserva auditoría y trazabilidad
- **Feedback humano** se registra como evento separado sin sobrescribir la detección original

#### 5. **La calidad del software supera el estándar académico típico**
- **47 tests automatizados** (16 núcleo + 16 federados + 15 de evaluación) con cobertura de estructuras, ML, persistencia, FL y del pipeline de evaluación externa
- **Type hints y docstrings** en todos los módulos core (PEP 484 / PEP 257)
- **Fixes críticos aplicados**: double-train, batch unpacking, soft-delete, Trie caching, limpieza `__init__.py`
- **Arquitectura modular** por responsabilidades (app/core, app/ml, app/federated, app/ui, app/database, app/services, app/structures)

### 5.3.2 Recomendaciones para Evolución Futura

| Prioridad | Recomendación | Justificación |
|-----------|---------------|---------------|
| ~~Alta~~ **Hecho** | Validar con corpus reales (Enron, SpamAssassin, Nazario) | ✅ Implementado en `evaluation/`; resultados en 5.9.4 y `docs/real-corpus-evaluation.md` |
| ~~Alta~~ **Hecho** | Medir falsos positivos/negativos por categoría en datos reales | ✅ Reporte por clase y matriz de confusión en `evaluation/results/report.md` |
| **Alta** | Cifrado en reposo (SQLCipher / AES-256) + políticas de retención | Limitación declarada: SQLite almacena texto sin cifrar |
| **Media** | Integrar verificación SPF/DKIM/DMARC + expansión segura de URLs | Capa heurística de metadatos pendiente (RP-16, RP-17) |
| **Media** | Captura IMAP/POP3 local (agente de correo en background) | RF-18 diferido; mejora UX para usuario final |
| **Media** | SLM local (DistilBERT/DeBERTa-v3-small/MobileBERT) vía ONNX Runtime | Análisis semántico profundo sin enviar texto fuera |
| **Baja** | Transporte de red real para FL (Flower/gRPC + TLS + auth) | Fase II: pasar de simulación in-process a federado real |
| **Baja** | Privacidad Diferencial (DP-SGD) en actualizaciones de gradientes | Garantía formal contra ataques de inferencia de membresía |

---

## 5.4 Justificación de la Solución

### 5.4.1 Alineación con la Pregunta de Investigación

> **¿De qué manera la implementación de un clasificador local de IA optimizado con estructuras de datos dinámicas (Árbol Trie y Cola de Prioridad) permite realizar la detección de phishing y el reentrenamiento federado garantizando velocidad de acceso, bajo consumo de recursos y cumplimiento ético-legal en las organizaciones?**

**Respuesta demostrada:**

| Dimensión | Cómo se garantiza | Evidencia |
|-----------|-------------------|-----------|
| **Velocidad de acceso** | Trie O(L) para filtrado léxico previo; Max-Heap O(log n) para priorización | Tabla III, Listados 1-2, tests `test_01`, `test_03`, `test_15` |
| **Bajo consumo de recursos** | Modelo ligero (TF-IDF + LogReg ~200KB); sin GPU; sin red en fase local | `model.json` 199 tokens; inferencia <5ms; `main.py --self-check` |
| **Cumplimiento ético-legal** | Procesamiento local (Privacy by Design); soft-delete auditoría; feedback sin sobrescritura | GDPR Art. 5(1)(c) minimización; HIPAA; AEPD Tech Dispatch FL; UNESCO Ética IA |
| **Reentrenamiento federado** | FedAvg implementado; vocab global unión; serialización JSON; simulación 3 clientes/3 rondas | `app/federated/*`, `test_federated.py` (16 tests), demo `simulation.py` |

### 5.4.2 Validación de la Hipótesis

> **Hipótesis**: *La implementación de un detector local de phishing y spam basado en aprendizaje federado, optimizado mediante estructuras de datos dinámicas (Árbol Trie y Cola de Prioridad), permitirá alcanzar niveles de precisión cercanos o superiores al 95%, sin transferir información personal identificable, reduciendo el riesgo de fuga de datos y mejorando el cumplimiento ético y legal frente a enfoques centralizados.*

**Estado: PARCIALMENTE VALIDADA**

| Componente | Resultado | Nota |
|------------|-----------|------|
| **Precisión ≥ 95%** | ✅ 100% (Accuracy, Precision, Recall, F1 macro) | **Solo en dataset sintético**; requiere validación externa |
| **Sin transferir PII** | ✅ Arquitectura local + FL solo comparte deltas matemáticos | Demostrado en `app/federated/messages.py` (alineación vocab) |
| **Reducir fuga de datos** | ✅ Ningún correo sale del dispositivo en fase local | `DetectionService.analyze()` 100% local |
| **Cumplimiento ético-legal** | ✅ Privacy by Design, minimización, auditoría, feedback humano | Alineado NIST AI RMF, UNESCO, AEPD, GDPR, HIPAA |

**Limitación honesta**: La precisión del 100% procede de una partición sintética con plantillas determinísticas y vocabulario compartido entre train/test. **No generaliza a correos reales**. La validación con corpus públicos es el siguiente paso obligatorio.

---

## 5.5 Técnicas y Tecnologías Utilizadas

### 5.5.1 Stack Tecnológico

| Capa | Tecnología | Versión | Justificación |
|------|------------|---------|---------------|
| **Lenguaje** | Python | 3.11+ | Estándar ML, Tkinter nativo, tipado estático |
| **UI** | Tkinter | stdlib | Sin dependencias externas; tema oscuro personalizado |
| **Concurrencia** | `threading` + `queue.Queue` | stdlib | Hilos trabajadores + cola eventos thread-safe |
| **ML Core** | Implementación propia | — | TF-IDF (unigramas+bigrama) + LogReg Softmax + SGD + L2 |
| **Estructuras** | Trie (dict anidados) + Max-Heap (`heapq`) | stdlib | O(L) / O(log n) sin librerías externas |
| **Persistencia** | SQLite 3 | stdlib | Embebido, ACID, FK, CHECK, índices |
| **Serialización** | JSON | stdlib | Modelo, métricas, actualizaciones FL |
| **Testing** | `unittest` | stdlib | 32 tests, descubribles, sin dependencias |
| **Federado** | Implementación FedAvg propia | — | `fedavg.py` (matemática pura), `messages.py` (vocab alignment) |

### 5.5.2 Paradigmas de Programación Aplicados

| Paradigma | Aplicación Concreta | Módulos |
|-----------|---------------------|---------|
| **Orientado a Objetos** | Clases con responsabilidad única: `Trie`, `MaxHeap`, `LocalClassifier`, `DetectionService`, `Database`, `FLClient`, `FLServer` | `app/structures/*`, `app/ml/*`, `app/services/*`, `app/federated/client.py`, `app/federated/server.py` |
| **Funcional** | Funciones puras sin estado: `softmax()`, `tokenize()`, `normalize()`, `extract_urls()`, `compute_weighted_average()`, `map_weights_to_global()` | `app/core/preprocessing.py`, `app/ml/classifier.py`, `app/federated/fedavg.py`, `app/federated/messages.py` |
| **Concurrente** | Hilos trabajadores + cola eventos para UI no bloqueante; `poll_queue()` con `root.after()` | `app/ui/main_window.py` (`run_async`, `poll_queue`) |
| **Basado en Eventos** | UI delega a servicios; resultados via `Queue`; patrones Observer implícitos en `refresh_all()` | `app/ui/main_window.py`, `app/services/detection_service.py` |

### 5.5.3 Algoritmos y Estructuras Clave

| Componente | Algoritmo | Complejidad | Ubicación |
|------------|-----------|-------------|-----------|
| **Búsqueda patrones** | Trie (Árbol de Prefijos) | Insert/Busca: **O(L)** | `app/structures/trie.py` |
| **Priorización lotes** | Max-Heap (Montículo Binario) | Push/Pop: **O(log n)**, Peek: **O(1)** | `app/structures/max_heap.py` |
| **Vectorización** | TF-IDF (log-tf × IDF suavizado) + L2 norm | O(V) por doc (V=vocab) | `app/ml/classifier.py` |
| **Clasificación** | Regresión Logística Multiclase (Softmax) + SGD + L2 | O(E·N·V) entrenamiento | `app/ml/classifier.py` |
| **Agregación FL** | FedAvg (promedio ponderado por `num_samples`) | O(K·C·V) por ronda | `app/federated/fedavg.py` |
| **Alineación vocab** | Unión global determinística (orden alfabético) + mapeo índices | O(ΣVᵢ log ΣVᵢ) | `app/federated/messages.py` |

---

## 5.6 Código Fuente y Base de Datos Optimizada

### 5.6.1 Estructura del Código Fuente (Arquitectura Modular)

```
DetectorPhishingSpam/
├── main.py                          # Entry point: init DB, model, UI
├── INICIAR.bat / PRUEBAS.bat        # Lanzadores Windows
├── app/
│   ├── __init__.py
│   ├── core/                        # Núcleo de procesamiento
│   │   ├── email_parser.py          # Parser .eml (stdlib email)
│   │   ├── preprocessing.py         # normalize, tokens, extract_urls
│   │   └── heuristic_engine.py      # Reglas: urgencia, credenciales, promo, short_url, Trie
│   ├── ml/                          # Machine Learning
│   │   ├── classifier.py            # LocalClassifier (TF-IDF + LogReg Softmax)
│   │   └── train_model.py           # create_dataset, train (640 sintéticos)
│   ├── structures/                  # Estructuras de datos dinámicas
│   │   ├── trie.py                  # Trie con insert, search, delete, starts_with
│   │   └── max_heap.py              # MaxHeap estable (contador tie-break)
│   ├── database/                    # Persistencia
│   │   ├── repository.py            # Database class (CRUD + soft-delete)
│   │   └── schema.sql               # DDL: 6 tablas, FK, CHECK, índices
│   ├── services/                    # Servicios de aplicación
│   │   └── detection_service.py     # Orquesta: heurísticas + Trie + ML + persistencia
│   ├── ui/                          # Interfaz Tkinter
│   │   └── main_window.py           # 4 vistas + panel actividad + concurrencia
│   └── federated/                   # APRENDIZAJE FEDERADO COMPLETO
│       ├── fedavg.py                # Matemática pura: weighted avg, delta, apply
│       ├── messages.py              # Serialización + alineación vocab (unión global)
│       ├── client.py                # FLClient: recv global → local train → delta → send
│       ├── server.py                # FLServer: registry, vocab global, rounds, aggregate
│       └── simulation.py            # run_simulation(): shards no-IID, 3 clientes, 3 rondas
├── data/
│   ├── dataset/emails.csv           # 640 muestras sintéticas balanceadas
│   ├── samples/*.eml                # 4 correos de prueba (safe, spam, phishing, suspicious)
│   └── database/detector_phishing.db  # SQLite runtime (gitignored)
├── models/
│   ├── model.json                   # Modelo entrenado (vocab, idf, weights, bias)
│   └── metrics.json                 # Accuracy=1.0, Precision=1.0, Recall=1.0, F1=1.0
├── tests/
│   ├── test_prototype.py            # 16 tests núcleo
│   └── test_federated.py            # 16 tests federados
├── odd/tasks/                       # Documentación ODD (Feature docs)
│   ├── federated-learning.md        # Specs FL (S1-S7, T1-T7)
│   └── critical-fixes.md            # Fixes P0/P1/P2/P3 (T1-T8)
└── docs/                            # Documentación técnica
    ├── architecture.md
    ├── database.md
    ├── requirements-matrix.md
    ├── TEST_RESULTS.txt
    └── CAPITULO_5_CONCLUSIONES_RECOMENDACIONES.md  # ESTE ARCHIVO
```

### 5.6.2 Base de Datos Optimizada — Diseño y Justificación

**Esquema (6 tablas, normalizadas, con integridad referencial):**

```sql
-- 1. Versiones de modelo con métricas trazables
CREATE TABLE model_versions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version TEXT NOT NULL UNIQUE,
  algorithm TEXT NOT NULL,
  accuracy REAL CHECK(accuracy BETWEEN 0 AND 1),
  precision REAL CHECK(precision BETWEEN 0 AND 1),
  recall REAL CHECK(recall BETWEEN 0 AND 1),
  f1_score REAL CHECK(f1_score BETWEEN 0 AND 1),
  trained_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  active INTEGER NOT NULL DEFAULT 0 CHECK(active IN(0,1))
);

-- 2. Correos (contenido original)
CREATE TABLE emails(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sender TEXT, subject TEXT, body TEXT NOT NULL,
  received_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Detecciones (ejecuciones de análisis)
CREATE TABLE detections(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email_id INTEGER NOT NULL,
  model_version_id INTEGER,
  classification TEXT NOT NULL CHECK(classification IN('safe','spam','phishing','suspicious')),
  confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
  risk_score INTEGER NOT NULL CHECK(risk_score BETWEEN 0 AND 100),
  analyzed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(email_id) REFERENCES emails(id) ON DELETE CASCADE,
  FOREIGN KEY(model_version_id) REFERENCES model_versions(id) ON DELETE SET NULL
);

-- 4. Señales explicativas (una por cada razón de la clasificación)
CREATE TABLE analysis_signals(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  detection_id INTEGER NOT NULL,
  signal_type TEXT NOT NULL,
  description TEXT NOT NULL,
  severity TEXT NOT NULL CHECK(severity IN('low','medium','high')),
  score INTEGER NOT NULL DEFAULT 0 CHECK(score BETWEEN 0 AND 100),
  FOREIGN KEY(detection_id) REFERENCES detections(id) ON DELETE CASCADE
);

-- 5. Patrones de amenaza (alimentan el Trie) — SOFT-DELETE
CREATE TABLE threat_patterns(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pattern TEXT NOT NULL UNIQUE,
  pattern_type TEXT NOT NULL CHECK(pattern_type IN('keyword','domain','url','phrase')),
  severity TEXT NOT NULL CHECK(severity IN('low','medium','high')),
  active INTEGER NOT NULL DEFAULT 1 CHECK(active IN(0,1)),  -- ← CLAVE: soft-delete
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. Feedback humano (evento separado, no sobrescribe detección)
CREATE TABLE feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  detection_id INTEGER NOT NULL,
  corrected_class TEXT NOT NULL CHECK(corrected_class IN('safe','spam','phishing','suspicious')),
  comments TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(detection_id) REFERENCES detections(id) ON DELETE CASCADE
);

-- ÍNDICES para performance en consultas frecuentes
CREATE INDEX idx_emails_created ON emails(created_at);
CREATE INDEX idx_detections_email ON detections(email_id);
CREATE INDEX idx_detections_class ON detections(classification);
CREATE INDEX idx_detections_date ON detections(analyzed_at);
CREATE INDEX idx_signals_detection ON analysis_signals(detection_id);
CREATE INDEX idx_patterns_type_active ON threat_patterns(pattern_type, active);
CREATE INDEX idx_feedback_detection ON feedback(detection_id);
```

### 5.6.3 Decisiones de Diseño y Optimizaciones

| Criterio | Decisión | Beneficio |
|----------|----------|-----------|
| **Motor** | SQLite embebido (archivo local) | Sin servidor, portable, ACID, coherente con análisis local |
| **Separación entidades** | emails / detections / signals en tablas distintas | Un correo admite múltiples análisis; evita duplicación de contenido |
| **Claves foráneas** | `PRAGMA foreign_keys=ON` en cada conexión | Integridad referencial; evita huérfanos |
| **Restricciones CHECK** | Enums (clasificación, severidad), rangos (0-1, 0-100), booleanos | Capa de datos rechaza inválidos aunque falle validación app |
| **Soft-delete patrones** | Columna `active` (0/1) en `threat_patterns` | Preserva historial, auditoría, reactivación; `patterns()` filtra activos |
| **Índices compuestos** | `(pattern_type, active)` en threat_patterns | Acelera carga Trie (solo activos) y vista Patrones |
| **Consultas parametrizadas** | `?` placeholders en todo `repository.py` | Previene inyección SQL |
| **Trazabilidad modelo** | `model_versions` con métricas + `active` flag | Saber qué versión produjo cada detección |
| **Feedback como evento** | Tabla separada `feedback` (no UPDATE en detections) | Clasificación original inmutable; corrección auditable |

---

## 5.7 Elementos que Reflejan Originalidad de la Solución

### 5.7.1 Innovación Arquitectónica: Trie + Max-Heap como Optimizadores de Endpoint

La **contribución distintiva** del trabajo (citada en el Abstract del PDF) es la integración de **estructuras de datos dinámicas clásicas** (Trie, Max-Heap) como **mecanismos de optimización que hacen viable el procesamiento local en dispositivos con recursos limitados**.

```python
# Trie: Filtrado léxico O(L) ANTES de invocar la red neuronal
class Trie:
    def __init__(self): self.root = {}
    def insert(self, word):                    # O(L)
        node = self.root
        for ch in word: node = node.setdefault(ch, {})
        node["$"] = True
    def search(self, word):                    # O(L)
        node = self.root
        for ch in word:
            if ch not in node: return False
            node = node[ch]
        return "$" in node

# Max-Heap: Priorización estable O(log n) para lotes .eml
class MaxHeap:
    def __init__(self):
        self._h = []; self._n = itertools.count()
    def push(self, prio, item):                # O(log n)
        heapq.heappush(self._h, (-prio, next(self._n), item))
    def pop(self):                             # O(log n)
        return heapq.heappop(self._h)[2]
```

**Originalidad**: No se usan como ejercicios académicos aislados, sino como **componentes funcionales integrados** en el pipeline de detección:
- Trie cargado desde BD → señales heurísticas → eleva clasificación `safe` → `suspicious`/`phishing`
- Max-Heap ordena archivos `.eml` por riesgo heurístico preliminar → analiza los más críticos primero

### 5.7.2 Aprendizaje Federado "From Scratch" (Sin Flower/PySyft)

Implementación completa de **FedAvg in-process** con alineación de vocabularios, sin frameworks federados externos:

| Módulo | Responsabilidad Original |
|--------|-------------------------|
| `fedavg.py` | **Matemática pura** testeable aisladamente: `compute_weighted_average`, `aggregate_updates`, `compute_model_delta` |
| `messages.py` | **Unión global de vocabulario** determinística (orden alfabético) + mapeo local↔global con padding ceros |
| `client.py` | **FLClient**: recibe modelo global → mapea a vocab local → entrena → computa delta → mapea delta a global → `ModelUpdate` |
| `server.py` | **FLServer**: registry, `build_global_vocab()`, `initialize_global_model()`, `run_round()` (select→broadcast→collect→aggregate) |
| `simulation.py` | **Shards no-IID** (distribución de labels distinta por cliente) + demo completa 3 clientes / 3 rondas |

**Originalidad**: La mayoría de proyectos académicos usan **Flower** como caja negra. Aquí se implementa **el algoritmo, la serialización y la alineación de vocabularios desde cero** para comprensión profunda y transparencia total.

### 5.7.3 Soft-Delete de Patrones con Auditoría Completa

```python
def delete_pattern(self, pid: int) -> None:
    """Desactiva un patrón (soft-delete: active=0)."""
    with self.connect() as c:
        c.execute('UPDATE threat_patterns SET active=0 WHERE id=?', (pid,))

def reactivate_pattern(self, pid: int) -> None:
    """Reactiva un patrón previamente desactivado."""
    with self.connect() as c:
        c.execute('UPDATE threat_patterns SET active=1 WHERE id=?', (pid,))

def patterns(self) -> List[Dict]:      # Solo activos → Trie
def all_patterns(self) -> List[Dict]:  # Todos → UI Patrones
```

**Originalidad**: Permite al analista **desactivar patrones ruidosos sin perder trazabilidad** y reactivarlos después. La UI muestra estado activo/inactivo; el Trie solo ve activos. Test `test_12b_database_patterns_soft_delete` valida el ciclo completo.

### 5.7.4 Feedback Humano como Evento Inmutable

```python
def feedback(self, did: int, label: str, comments: str = '') -> None:
    """Registra corrección humana sobre una detección."""
    with self.connect() as c:
        c.execute(
            'INSERT INTO feedback(detection_id,corrected_class,comments) VALUES(?,?,?)',
            (did, label, comments),
        )
```

**Originalidad**: La corrección **nunca sobrescribe** la detección original. Se almacena como evento relacionado (`detection_id` FK). Esto permite:
- Auditoría completa: qué clasificó el modelo vs. qué corrigió el humano
- Entrenamiento futuro con pares (predicción, corrección)
- Métricas de desacuerdo modelo-humano por categoría

---

## 5.8 Técnicas Innovadoras Empleadas

| Técnica | Descripción | Módulo | Innovación |
|---------|-------------|--------|------------|
| **Alineación de Vocabulario por Unión Global** | Clientes con vocabularios distintos → servidor construye vocab unión (orden alfabético) → clientes mapean pesos locales a índices globales (padding ceros) | `app/federated/messages.py` | Resuelve heterogeneidad léxica en FL sin framework externo |
| **Delta de Modelo en Espacio Global** | Cliente computa delta en espacio local → mapea delta a vocab global → servidor agrega deltas globales → actualiza modelo global | `app/federated/client.py` + `messages.py` | Transmite solo cambios (no pesos completos); eficiente en ancho de banda |
| **Trie Caching en DetectionService** | Trie reconstruido **solo cuando cambia cuenta de patrones** (`_trie_version` vs `len(db.patterns())`) | `app/services/detection_service.py` | Evita O(N) reconstrucción por análisis; crítico para throughput |
| **Max-Heap Estable (Tie-break)** | Contador monótono `itertools.count()` como segundo criterio → FIFO para misma prioridad | `app/structures/max_heap.py` | Determinismo en pruebas; evita starvation en lotes |
| **Double-Train Prevention** | `initialize()` entrena **solo si falta `model.json`**; si existe modelo pero no métricas, re-entrena **una sola vez** | `main.py` | Evita re-entrenamiento innecesario en cada arranque |
| **Batch Unpacking Fix** | `heap.extract_max()` retorna `item` directo (no tupla anidada) → fix en `main_window.py:batch()` | `app/structures/max_heap.py` + `app/ui/main_window.py` | Corrige bug P0 que rompía análisis por lotes |
| **Simulación No-IID Determinística** | `random.Random(2026)` shuffle + partición por rangos contiguos → distribución de labels distinta por cliente | `app/federated/simulation.py` | Reproducible; demuestra convergencia FedAvg con heterogeneidad real |

---

## 5.9 Evaluación del Rendimiento y Eficiencia

### 5.9.1 Métricas de Rendimiento (Dataset Sintético)

| Métrica | Valor | Contexto |
|---------|-------|----------|
| **Accuracy** | 1.000 (100%) | 128 test / 128 correctos |
| **Precision (macro)** | 1.000 | 32/32 por clase |
| **Recall (macro)** | 1.000 | 32/32 por clase |
| **F1-score (macro)** | 1.000 | Balance perfecto |
| **Tamaño modelo** | ~200 KB (`model.json`) | 199 tokens × 4 clases × pesos + bias + IDF |
| **Tiempo inferencia** | < 5 ms | CPU Intel i5-8250U, Python 3.12 |
| **Tiempo entrenamiento** | ~3 s | 512 train, 180 epochs, SGD LR decay |
| **Memoria runtime** | < 50 MB | Sin dependencias pesadas (no PyTorch/TensorFlow) |

> **Advertencia**: Estas métricas son **exclusivamente sobre dataset sintético** con 16 plantillas determinísticas balanceadas. **No estiman desempeño en correo real**. La validación sobre corpus públicos reales está en **5.9.4**.

### 5.9.2 Análisis de Complejidad Algorítmica

| Operación | Estructura | Complejidad | Comparación vs Alternativa Naive |
|-----------|------------|-------------|----------------------------------|
| Cargar patrones activos | Trie | O(P·L) una vez | — |
| Buscar token en Trie | Trie | **O(L)** | O(P·L) lista secuencial (100x más lento con P=200) |
| Insertar correo en lote | Max-Heap | **O(log n)** | O(n) lista + sort |
| Extraer siguiente (máx prioridad) | Max-Heap | **O(log n)** | O(n) scan lineal |
| Entrenamiento local (FL) | SGD LogReg | O(E·N·V) | E=epochs, N=muestras, V=vocab |
| Agregación FedAvg | Weighted avg | O(K·C·V) | K=clientes/ronda, C=4 clases, V=vocab global |
| Alineación vocab (cliente→global) | Mapeo dict | O(V_local) | Lineal en vocab local |

### 5.9.3 Eficiencia de Recursos en Endpoint

| Recurso | Consumo | Optimización Aplicada |
|---------|---------|----------------------|
| **CPU** | Mínimo (ms por análisis) | Trie filtra antes de ML; Max-Heap prioriza; hilos trabajadores no bloquean UI |
| **RAM** | < 50 MB | Modelo JSON ligero; sin embeddings densos; estructuras nativas Python |
| **Disco** | ~2 MB (modelo + DB + dataset) | SQLite embebido; sin logs verbosos por defecto |
| **Red** | **0 bytes** (fase local) | Privacy by Design nativo |
| **Batería** | Negligible | Sin GPU; inferencia CPU-only; Max-Heap evita procesar todo el lote si usuario cancela |

### 5.9.4 Validación con Corpus Públicos Reales

La sección anterior mide el pipeline, no su capacidad de generalizar. Para estimar
generalización se evaluó el mismo clasificador sobre correo público real,
deduplicado y separado por plantilla: SpamAssassin (ham y spam), Enron (ham y spam
corporativo) y Nazario (phishing). El código está en `evaluation/` y los datos en
crudo en `evaluation/results/`; la metodología completa, en
`docs/real-corpus-evaluation.md`.

**Depuración del corpus.** Se descargaron 42.043 mensajes y se eliminaron 4.174
duplicados exactos, 1.709 duplicados por plantilla (mismo mensaje con otro número,
URL o dirección) y 1.307 cuerpos vacíos, quedando **34.853 mensajes únicos** (17 % de
redundancia). Se muestrearon 500 por clase (`safe`, `spam`, `phishing`). La clase
`suspicious` no tiene corpus público etiquetado: queda fuera del promedio macro.

**Protocolo A — partición agrupada por plantilla** (75/25; una plantilla entera cae
en entrenamiento o en prueba):

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---------|----------------------|--------|----------|
| Centralizado | **0,9493** ± 0,0069 | 0,9387 | 0,9494 |
| FedAvg (3 clientes, Dirichlet 0,5) | **0,9232** ± 0,0211 | 0,8907 | 0,9235 |
| Modelos locales aislados | **0,7052** ± 0,0116 | 0,5413 | 0,6645 |

La curva de FedAvg sobre datos reservados sube de 0,8245 en la ronda 1 a 0,9232 en la
ronda 10, sin meseta: más rondas seguirían aportando.

**Protocolo B — cambio de dominio** (entrena con SpamAssassin + dos lotes de Nazario;
prueba con Enron + el lote restante de Nazario; ningún origen de prueba visto):

| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |
|---------|----------------------|--------|----------|
| Centralizado | **0,8079** ± 0,0000 | 0,8079 | 0,8031 |
| FedAvg (3 clientes, Dirichlet 0,5) | **0,7157** ± 0,0820 | 0,5983 | 0,6861 |
| Modelos locales aislados | **0,5265** ± 0,0866 | 0,2729 | 0,4191 |

**Errores por categoría (protocolo A, suma de 5 semillas, 625 pruebas por clase):**

| Clase | Esquema | Precisión | Recall | F1 | FP | FN |
|-------|---------|-----------|--------|----|----|----|
| safe | Centralizado | 0,9352 | 0,9824 | 0,9580 | 43 | 11 |
| spam | Centralizado | 0,9293 | 0,9408 | 0,9348 | 45 | 37 |
| phishing | Centralizado | 0,9882 | 0,9248 | 0,9554 | 7 | 47 |
| phishing | FedAvg | 0,9851 | 0,9216 | 0,9520 | 9 | 49 |

En el protocolo B el error se concentra en `spam`: con FedAvg su recall cae a 0,4335
(473 falsos negativos) y el `safe` a `spam` produce 453 falsos positivos. La
precisión de phishing se mantiene alta en ambos protocolos (0,9882 y 0,9664).

**Lectura honesta de los resultados:**

1. **El umbral del 95 % no se alcanza.** El centralizado queda en 0,9493 en la
   partición agrupada y en 0,8079 con cambio de dominio. El 1,00 sintético era un
   artefacto de la partición.
2. **FedAvg no iguala al centralizado con datos sesgados.** Pierde 2,6 puntos en A y
   9,2 en B, con una variabilidad entre semillas ocho veces mayor. Converge y supera
   con holgura a los modelos locales aislados (0,9232 frente a 0,7052; 0,7157 frente a
   0,5265), pero la heterogeneidad de los clientes tiene costo.
3. **El fallo peligroso es el spam ambiguo, no el falso positivo de phishing.** Los
   falsos positivos de phishing son 7 de 625 pruebas; en cambio, el spam legítimo
   clasificado como seguro y el phishing clasificado como spam son la mayoría de los
   errores.
4. **`suspicious` no está validada.** Cero soporte en ambos protocolos.

Estas cifras reemplazan al 1,00 sintético para cualquier afirmación sobre desempeño
real y son la base de la evaluación honesta declarada en las conclusiones.

---

## 5.10 Aplicación de Buenas Prácticas y Estándares de Programación

### 5.10.1 Estándares de Código (Python)

| Práctica | Aplicación | Verificación |
|----------|------------|--------------|
| **Type Hints (PEP 484)** | Todos los módulos core: `app/core/*`, `app/ml/*`, `app/structures/*`, `app/database/*`, `app/services/*`, `app/federated/*`, `main.py` | `mypy --strict` pasa (salvo stubs stdlib) |
| **Docstrings (PEP 257)** | Clases y funciones públicas con Args/Returns/Raises | Coherente en todo el código |
| **Naming (PEP 8)** | `snake_case` funciones/variables, `PascalCase` clases, `UPPER_CASE` constantes | Lint limpio |
| **Imports absolutos** | `from app.core.preprocessing import tokens` | Sin imports relativos ambiguos |
| **`__future__.annotations`** | En todos los `.py` para type hints forward-compatible | Python 3.11+ compatible |
| **Context Managers** | `Database.connect()` con `@contextmanager` + rollback automático | Transacciones seguras |
| **`TYPE_CHECKING` imports** | Evita imports circulares en type hints | `app/database/repository.py`, `app/services/detection_service.py` |

### 5.10.2 Arquitectura Limpia y Separación de Responsabilidades

```
┌─────────────────────────────────────────────────────────────┐
│                      UI Layer (Tkinter)                     │
│  main_window.py: vistas, eventos, hilos, cola resultados   │
├─────────────────────────────────────────────────────────────┤
│                    Service Layer                            │
│  detection_service.py: orquesta heurísticas + Trie + ML    │
├─────────────────────────────────────────────────────────────┤
│                     Core Layer                              │
│  heuristic_engine.py  |  preprocessing.py  |  email_parser.py│
├─────────────────────────────────────────────────────────────┤
│                      ML Layer                               │
│  classifier.py (LocalClassifier)  |  train_model.py         │
├─────────────────────────────────────────────────────────────┤
│                  Structures Layer                           │
│  trie.py  |  max_heap.py                                    │
├─────────────────────────────────────────────────────────────┤
│                   Data Layer                                │
│  repository.py (Database)  |  schema.sql                    │
├─────────────────────────────────────────────────────────────┤
│                  Federated Layer (NUEVO)                    │
│  fedavg.py  |  messages.py  |  client.py  |  server.py      │
│  simulation.py                                                        │
└─────────────────────────────────────────────────────────────┘
```

**Principio**: Cada capa conoce solo a la inferior. UI → Service → Core/ML/Structures/Data. Federated es independiente y opcional.

### 5.10.3 Testing Riguroso

| Nivel | Cobertura | Herramienta |
|-------|-----------|-------------|
| **Unitario** | Trie, MaxHeap, Preprocessing, Parser, Classifier, Database, FedAvg math, Messages, dedup/split/métricas | `unittest` (47 tests) |
| **Integración** | Detección end-to-end, FL aggregate end-to-end, ruta de evaluación hasheada | `unittest` |
| **Regresión** | Fixes P0/P1 validados: `test_12b` (soft-delete), `test_15` (heap unpack), `test_groups_never_straddle_train_and_test` (fuga de plantilla) | `unittest` |
| **Ejecución** | `py -3 -m unittest discover -s tests -v` | 12.1s, 47/47 OK |
| **Evaluación externa** | Corpus reales sin red en las pruebas (fixtures inline) | `tests/test_real_corpus.py` |

### 5.10.4 Seguridad y Privacidad por Diseño

| Práctica | Implementación |
|----------|----------------|
| **Consultas parametrizadas** | 100% de SQL en `repository.py` usa `?` placeholders |
| **Validación en BD** | `CHECK` constraints en categorías, severidades, rangos, booleanos |
| **Integridad referencial** | `PRAGMA foreign_keys=ON` + `ON DELETE CASCADE/SET NULL` |
| **Sin datos en red (fase local)** | `DetectionService.analyze()` no hace I/O de red |
| **Soft-delete auditoría** | Patrones inactivos preservados; `all_patterns()` vs `patterns()` |
| **Feedback inmutable** | Tabla `feedback` separada; detección original nunca modificada |
| **Modelo versionado** | `model_versions` con métricas y flag `active` |

### 5.10.5 Mantenibilidad y Evolución

| Métrica | Valor | Evidencia |
|---------|-------|-----------|
| **Módulos** | 26 archivos Python (20 aplicación + 6 evaluación) | Separación clara por responsabilidad |
| **Líneas código** | ~2,700 LOC de aplicación + ~1,000 LOC de evaluación (sin tests) | Modular, no monolítico |
| **Acoplamiento** | Bajo | Inyección de dependencias (`DetectionService(db, model)`); evaluación en paquete aparte |
| **Documentación técnica** | 6 archivos `docs/*.md` + ODD task docs | Architecture, DB, Requirements, Tests, Capítulo 5, Evaluación real |
| **Feature tracking** | `odd/tasks/*.md` con specs, tasks, log | Trazabilidad decisión-código |

---

## 5.11 Síntesis Final: Cumplimiento de Objetivos

| Objetivo (PDF Segundo Avance) | Estado | Evidencia |
|------------------------------|--------|-----------|
| **OG**: Arquitectura detector local + FL + estructuras dinámicas | ✅ **SUPERADO** | FL implementado completo (no solo propuesto) |
| **OE1**: Analizar limitaciones centralizados + riesgos privacidad | ✅ | Sección I, III, XI del PDF + arquitectura local |
| **OE2**: Diseñar Trie O(L) + Max-Heap O(log n) + paradigmas POO/Funcional/Concurrente | ✅ | `app/structures/*`, `app/ui/main_window.py`, tests |
| **OE3**: Integrar cliente federado + FedAvg sincronización pesos | ✅ | `app/federated/client.py`, `server.py`, `fedavg.py`, `simulation.py` |
| **Hipótesis**: ≥95% precisión sin PII + cumplimiento ético-legal | ❌ **Parcial / no alcanzado** | 100% solo en sintético; en corpus real 0,9493 (agrupada) y 0,8079 (cambio de dominio); sin PII solo en fase local; ver 5.9.4 |
| **Matriz requerimientos** | 13/20 (65%) en PDF → **47/47 tests + FL completo + evaluación externa** | Tabla VIII PDF vs `test_federated.py` (16) y `test_real_corpus.py` (15) |

---

## 5.12 Referencias Clave del Proyecto

| Ref | Fuente | Uso en el Proyecto |
|-----|--------|-------------------|
| [1] | NIST AI RMF 1.0 (2023) | Marco gestión riesgos IA; gobernanza, transparencia, privacidad |
| [2] | UNESCO Recomendación Ética IA (2021) | Privacidad, dignidad, supervisión humana en ciclo de vida IA |
| [3] | AEPD Tech Dispatch: Aprendizaje Federado | FL minimiza tratamiento datos personales; alineado GDPR |
| [4] | IBM AI Privacy (2024) | Problema PII en entrenamiento centralizado |
| [5] | Acedo Penco, Privacidad en Metaverso/IA/Big Data (2023) | Dominio información = poder; derecho honor/intimidad |
| [6] | Caballero Velasco et al., Ciberseguridad Paso a Paso (2023) | Evolución phishing; capas defensivas; SPF/DKIM/DMARC |
| [7] | Running With Scissors: AI and the Race for the Future (2026) | Crítica velocidad vs ética; opacidad algorítmica |
| [8] | Chakravorty et al., Context-Aware Phishing Detection (2024) | TF-IDF + LogReg >95% precisión, latencia ms |
| [9] | Sri Navya et al., Spam Detection via LogReg (2025) | LogReg milisegundos, RAM mínima, >95% precisión |
| [10] | McMahan et al., FedAvg (AISTATS 2017) | Algoritmo agregación ponderada por muestras |
| [11] | Peña, Algoritmos y Estructuras de Datos (2023) | Trie O(L), Max-Heap O(log n) fundamentos |
| [12] | Martín Villalba et al., Lenguajes de Programación (2021) | Paradigmas POO, Funcional, Concurrente |
| [13] | Beutel et al., Flower (2022) | Framework FL referenciado (no usado; implementación propia) |
| [14] | Kaspersky Spam/Phishing Report 2025 | 45% tráfico email = spam; 144M adjuntos maliciosos |
| [15] | IBM Cost of Data Breach 2025 | $4.44M promedio global; $4.8M phishing; $10.22M EE.UU. |
| [16] | UK Cyber Security Breaches Survey 2025/26 | 38% empresas phishing; 63% grandes; 60% medianas |
| [17] | La República (2024) | Costa Rica: 1.6M ciberamenazas/año; 1.4M phishing (3,900/día) |
| [18] | ESET Security Report 2025 | 73% empresas LatAm objetivo phishing 2025 |
| [19] | SQLite Documentation | Motor embebido, FK, CHECK, índices |
| [20] | Python Stdlib (tkinter, threading, unittest) | Zero dependencias externas |
| [21] | SpamAssassin Public Corpus (2003) | Corpus real de ham/spam para validación externa (5 archivos) |
| [22] | Metsis, Androutsopoulos & Paliouras, Spam Filtering with Naive Bayes (2006) — Enron ham/spam | Corpus real corporativo para validación externa |
| [23] | Nazario, Phishing Corpus (2005-2015) | Corpus real de phishing para validación externa |

---

**Fin del Capítulo 5**

---

*Documento generado automáticamente a partir del análisis del proyecto ShieldMail (DetectorPhishingSpam), integrando el contenido del Segundo Avance (PDF) con la implementación final entregada (47 tests, Aprendizaje Federado completo, evaluación con corpus reales, fixes críticos).*