"""Punto de entrada principal: inicializa BD, modelo y lanza la UI Tkinter."""

from __future__ import annotations
import argparse
import json
from pathlib import Path

from app.database.repository import Database
from app.ml.classifier import LocalClassifier, LABELS
from app.ml.train_model import create_dataset, train
from app.ui.main_window import MainWindow
import tkinter as tk

ROOT = Path(__file__).resolve().parent


def initialize() -> tuple[Database, LocalClassifier]:
    """Inicializa dataset, modelo, métricas, BD y retorna (db, model)."""
    data = ROOT / 'data/dataset/emails.csv'
    model_path = ROOT / 'models/model.json'
    metrics_path = ROOT / 'models/metrics.json'

    if not data.exists():
        create_dataset(data)

    # Train solo si falta el modelo; train() escribe tanto model.json como metrics.json
    if not model_path.exists():
        train(data, model_path)

    # Si el modelo existe pero no métricas (caso edge), re-entrenar una vez
    if not metrics_path.exists():
        train(data, model_path)

    metrics = json.loads(metrics_path.read_text(encoding='utf8'))
    db = Database(ROOT / 'data/database/detector_phishing.db')
    with db.connect() as c:
        c.execute(
            "UPDATE model_versions SET accuracy=?,precision=?,recall=?,f1_score=? WHERE version='synthetic-1.0'",
            (metrics['accuracy'], metrics['precision_macro'], metrics['recall_macro'], metrics['f1_macro']),
        )
    model = LocalClassifier.load(model_path)
    return db, model


def self_check() -> None:
    """Verificación rápida de entorno: BD, modelo, patrones, clases."""
    db, model = initialize()
    print('Base de datos: OK')
    print('Modelo local: OK')
    print('Patrones activos:', len(db.patterns()))
    print('Clases:', ', '.join(LABELS))
    print('Comprobación finalizada.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        self_check()
    else:
        db, model = initialize()
        root = tk.Tk()
        MainWindow(root, db, model)
        root.mainloop()