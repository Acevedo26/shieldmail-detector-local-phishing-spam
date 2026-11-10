# ShieldMail — detector local de phishing y spam

Prototipo académico de escritorio para Windows. Analiza texto de correo o archivos `.eml` localmente, combina un clasificador TF-IDF + regresión logística multiclase implementado en Python puro con reglas heurísticas y Trie, registra los resultados en SQLite y utiliza Max-Heap para ordenar tareas de análisis por lotes.

## Requisitos
- Python 3.11 o superior instalado con Tcl/Tk (opción predeterminada del instalador oficial)
- No requiere conexión a Internet ni paquetes de terceros.

## Ejecutar
1. Extraiga el ZIP completo en una carpeta.
2. Instale Python 3.11+ desde python.org y marque **Add Python to PATH**.
3. Haga doble clic en `INICIAR.bat`.
4. Para comprobar entorno/modelo desde PowerShell: `py -3 main.py --self-check`.

La primera ejecución crea `data/database/detector_phishing.db`. El modelo y dataset de demostración ya vienen incluidos.

## Pruebas
Desde PowerShell, en esta carpeta:

```powershell
py -3 -m unittest discover -s tests -v
```

## Demostración
En la pestaña Analizar correo puede pegar texto, importar un `.eml` o procesar varios `.eml` a la vez. `data/samples/` contiene cuatro correos sintéticos. El historial permite registrar retroalimentación y la pestaña Patrones administra el diccionario cargado en el Trie.

## Alcance y límites
- No implementa Flower, FedAvg ni aprendizaje federado en este avance.
- No cifra el archivo SQLite; los correos se guardan localmente y deben ser sintéticos para demostración.
- No verifica SPF, DKIM, DMARC, DNS ni reputación externa.
- No inspecciona adjuntos ni abre enlaces.
- El puntaje de riesgo es una escala heurística, no una probabilidad calibrada.
- El dataset es sintético; sus métricas no estiman el desempeño con correo real.

Consulte `docs/` para arquitectura, base de datos y matriz de requerimientos.
