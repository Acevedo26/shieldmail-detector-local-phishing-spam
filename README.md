# ShieldMail — detector local de phishing y spam

Prototipo académico de escritorio para Windows. Analiza texto de correo o archivos `.eml` localmente, combina un clasificador TF-IDF + regresión logística multiclase implementado en Python puro con reglas heurísticas y Trie, registra los resultados en SQLite y utiliza Max-Heap para ordenar tareas de análisis por lotes.

**Novedad**: Implementación completa de **Aprendizaje Federado (FedAvg)** para entrenamiento colaborativo preservando privacidad — ver `app/federated/` y `docs/architecture.md`.

## Requisitos
- Python 3.11 o superior instalado con Tcl/Tk (opción predeterminada del instalador oficial)
- No requiere conexión a Internet ni paquetes de terceros.

## Ejecutar
1. Extraiga el ZIP completo en una carpeta.
2. Instale Python 3.11+ desde python.org y marque **Add Python to PATH**.
3. Haga doble clic en `INICIAR.bat`.
4. Para comprobar entorno/modelo desde PowerShell: `py -3 main.py --self-check`.

La primera ejecución crea `data/database/detector_phishing.db`. El modelo y dataset de demostración ya vienen incluidos.

### Demo de Aprendizaje Federado
Desde PowerShell en la raíz del proyecto:
```powershell
# Simulación completa (3 clientes, 3 rondas, K=2)
py -3 -m app.federated.simulation

# Demo de alineación de vocabularios
py -3 -m app.federated.messages

# Demo de matemática FedAvg
py -3 -m app.federated.fedavg

# Demo de cliente individual
py -3 -m app.federated.client

# Demo de servidor con múltiples clientes
py -3 -m app.federated.server
```

## Pruebas
Desde PowerShell, en esta carpeta:

```powershell
# Suite completa (47 tests: 16 núcleo + 16 federado + 15 evaluación)
py -3 -m unittest discover -s tests -v

# Solo tests federados
py -3 -m unittest tests.test_federated -v

# Solo evaluación con corpus reales
py -3 -m unittest tests.test_real_corpus -v
```

## Evaluación con corpus públicos reales
`evaluation/` implementa la validación externa sobre correo real (SpamAssassin, Enron y
Nazario), con deduplicación en dos niveles y partición agrupada por plantilla, más un
protocolo de cambio de dominio. Descarga los corpus (~40 MB) a `data/real_corpus/raw/`;
no requiere paquetes de terceros.

```powershell
# Evaluación completa: 5 semillas, centralizado vs FedAvg vs locales aislados
py -3 -m evaluation.real_corpus_eval

# Reutiliza el corpus cacheado y corre solo la partición agrupada
py -3 -m evaluation.real_corpus_eval --skip-download --protocols grouped
```

Salidas en `evaluation/results/` (JSON + reporte Markdown). Metodología y números:
`docs/real-corpus-evaluation.md`.

Resultado medido (500 mensajes por clase, 5 semillas): en la partición agrupada por
plantilla el centralizado obtiene 0,9493 y FedAvg 0,9232; con cambio de dominio,
0,8079 y 0,7157. Los modelos locales aislados quedan en 0,7052 y 0,5265. El umbral
del 95 % no se alcanza sobre correo real.

## Demostración
En la pestaña **Analizar correo** puede pegar texto, importar un `.eml` o procesar varios `.eml` a la vez. `data/samples/` contiene cuatro correos sintéticos. El historial permite registrar retroalimentación y la pestaña **Patrones** administra el diccionario cargado en el Trie (incluye activar/desactivar patrones sin borrarlos).

## Alcance y límites
- No implementa Flower, FedAvg ni aprendizaje federado **en producción** — la implementación FL es educativa (`app/federated/`), in-process, sin transporte de red.
- No cifra el archivo SQLite; los correos se guardan localmente y deben ser sintéticos para demostración.
- No verifica SPF, DKIM, DMARC, DNS ni reputación externa.
- No inspecciona adjuntos ni abre enlaces.
- El puntaje de riesgo es una escala heurística, no una probabilidad calibrada.
- El modelo distribuido con la aplicación se entrena con el dataset sintético. La
  validación con corpus reales (`evaluation/`) mide ese mismo pipeline sobre correo
  real y reporta sus límites; no reemplaza al modelo de demostración.
- La clase `suspicious` no tiene corpus público etiquetado: queda fuera de la métrica
  macro de la evaluación externa.

Consulte `docs/` para arquitectura, base de datos y matriz de requerimientos.