# Dataset de demostración

`emails.csv` contiene 640 mensajes sintéticos generados mediante plantillas deterministas (160 por clase: safe, spam, phishing y suspicious). No contiene correos personales ni datos de terceros. Se utiliza para comprobar la ejecución del pipeline y la serialización del clasificador, no para afirmar rendimiento de producción.

La partición de evaluación es reproducible y separa 128 ejemplos (32 por clase) de los 512 usados para entrenamiento. Debido a que los mensajes proceden de un conjunto limitado de plantillas, existe similitud estructural entre entrenamiento y prueba; las métricas deben interpretarse únicamente como prueba funcional.

## Validación externa

La validación con datos públicos reales, deduplicados y separados por origen/plantilla ya está implementada en `evaluation/` (SpamAssassin, Enron y Nazario; 42.043 mensajes descargados, 34.853 tras deduplicar). Ver `docs/real-corpus-evaluation.md` para la metodología y los números medidos, y `evaluation/results/` para los resultados en crudo. Este CSV sigue siendo el conjunto de demostración que acompaña al modelo distribuido: no se usa para afirmar desempeño en correo real.
