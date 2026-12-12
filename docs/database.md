# Base de datos

SQLite crea seis tablas: `emails`, `detections`, `analysis_signals`, `threat_patterns`, `feedback` y `model_versions`. Se activan claves foráneas, restricciones CHECK, índices para historial y clasificación y consultas parametrizadas. La definición autoritativa es `app/database/schema.sql`.

El archivo DB de ejecución se crea en `data/database/` y está excluido del repositorio mediante `.gitignore`. La versión de distribución incluye el modelo y el dataset, no un historial personal.

## Gestión de patrones (soft-delete)

La tabla `threat_patterns` incluye una columna `active` (INTEGER 0/1) para **desactivación lógica** en lugar de borrado físico:

- `Database.patterns()` → retorna solo patrones activos (`active=1`), usados por el Trie en análisis.
- `Database.all_patterns()` → retorna todos (activos + inactivos), para la pestaña **Patrones** en la UI.
- `Database.add_pattern(pattern, type, severity)` → inserta con `active=1` por defecto.
- `Database.delete_pattern(pid)` → **UPDATE `active=0`** (soft-delete). Preserva historial e ID.
- `Database.reactivate_pattern(pid)` → **UPDATE `active=1`** (restauración).

Esto permite a los usuarios desactivar patrones ruidosos sin perder trazabilidad y reactivarlos después.

## Esquema (resumen)

```sql
CREATE TABLE threat_patterns(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pattern TEXT NOT NULL UNIQUE,
  pattern_type TEXT NOT NULL CHECK(pattern_type IN('keyword','domain','url','phrase')),
  severity TEXT NOT NULL CHECK(severity IN('low','medium','high')),
  active INTEGER NOT NULL DEFAULT 1 CHECK(active IN(0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_patterns_type_active ON threat_patterns(pattern_type,active);
```

Las demás tablas (`emails`, `detections`, `analysis_signals`, `feedback`, `model_versions`) permanecen sin cambios respecto a la versión anterior.