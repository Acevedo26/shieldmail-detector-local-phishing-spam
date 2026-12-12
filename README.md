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
# Suite completa (32 tests: 16 núcleo + 16 federado)
py -3 -m unittest discover -s tests -v

# Solo tests federados
py -3 -m unittest tests.test_federated -v
```

## Demostración
En la pestaña **Analizar correo** puede pegar texto, importar un `.eml` o procesar varios `.eml` a la vez. `data/samples/` contiene cuatro correos sintéticos. El historial permite registrar retroalimentación y la pestaña **Patrones** administra el diccionario cargado en el Trie (incluye activar/desactivar patrones sin borrarlos).

## Alcance y límites
- No implementa Flower, FedAvg ni aprendizaje federado **en producción** — la implementación FL es educativa (`app/federated/`), in-process, sin transporte de red.
- No cifra el archivo SQLite; los correos se guardan localmente y deben ser sintéticos para demostración.
- No verifica SPF, DKIM, DMARC, DNS ni reputación externa.
- No inspecciona adjuntos ni abre enlaces.
- El puntaje de riesgo es una escala heurística, no una probabilidad calibrada.
- El dataset es sintético; sus métricas no estiman el desempeño con correo real.

Consulte `docs/` para arquitectura, base de datos y matriz de requerimientos.