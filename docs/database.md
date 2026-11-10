# Base de datos

SQLite crea seis tablas: `emails`, `detections`, `analysis_signals`, `threat_patterns`, `feedback` y `model_versions`. Se activan claves foráneas, restricciones CHECK, índices para historial y clasificación y consultas parametrizadas. La definición autoritativa es `app/database/schema.sql`.

El archivo DB de ejecución se crea en `data/database/` y está excluido del repositorio mediante `.gitignore`. La versión de distribución incluye el modelo y el dataset, no un historial personal.
