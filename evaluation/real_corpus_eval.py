"""External validation on public real-world corpora.

Usage::

    py -3 -m evaluation.real_corpus_eval --seeds 5 --max-per-class 800
    py -3 -m evaluation.real_corpus_eval --skip-download --protocols grouped

Protocols
---------
``grouped``       train/test split by template group over every source.
``cross_source``  train on SpamAssassin plus two Nazario batches, test on Enron
                  and the remaining Nazario batch: every class exists in training
                  but no test origin was seen.

Outputs land in ``evaluation/results/`` (JSON plus a Markdown report).
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Sequence

from app.ml.classifier import LABELS
from evaluation import corpora
from evaluation.corpora import Email
from evaluation.dataset import (
    cap_per_class,
    class_counts,
    deduplicate,
    origin_counts,
    split_by_group,
)
from evaluation.harness import EvalConfig, run_protocol
from evaluation.metrics import mean_std

SA_SOURCES = ['sa-easy-ham', 'sa-easy-ham-2', 'sa-hard-ham', 'sa-spam', 'sa-spam-2']
# Cross-source protocol: phishing is learned from two Nazario batches and tested on a
# third one plus Enron, so every class exists in training but test origins are unseen.
TRAIN_EXTERNAL = ['nazario-phishing0', 'nazario-2005']
TEST_EXTERNAL = ['enron', 'nazario-phishing2']
SEEDS = [17, 23, 42, 101, 2026]
RESULTS_DIR = Path('evaluation/results')


def _aggregate_scheme(seed_runs: List[Dict[str, object]]) -> Dict[str, object]:
    """Average one scheme's metrics across seeds and sum its confusion matrices."""
    accuracies = [run['accuracy'] for run in seed_runs]
    f1s = [run['macro']['f1'] for run in seed_runs]
    merged = {actual: {pred: 0 for pred in LABELS} for actual in LABELS}
    for run in seed_runs:
        for actual, row in run['confusion'].items():
            for pred, count in row.items():
                merged[actual][pred] += count

    per_class: Dict[str, Dict[str, float]] = {}
    for label in LABELS:
        precision = [run['per_class'][label]['precision'] for run in seed_runs]
        recall = [run['per_class'][label]['recall'] for run in seed_runs]
        f1 = [run['per_class'][label]['f1'] for run in seed_runs]
        support = [run['per_class'][label]['support'] for run in seed_runs]
        per_class[label] = {
            'precision': round(statistics.fmean(precision), 4),
            'recall': round(statistics.fmean(recall), 4),
            'f1': round(statistics.fmean(f1), 4),
            'support': int(statistics.fmean(support)),
            'fp': sum(run['per_class'][label]['fp'] for run in seed_runs),
            'fn': sum(run['per_class'][label]['fn'] for run in seed_runs),
        }

    return {
        'accuracy': mean_std(accuracies),
        'macro_f1': mean_std(f1s),
        'per_class': per_class,
        'confusion': merged,
    }


def _protocol_summary(seed_results: List[Dict[str, object]], scheme: str) -> Dict[str, object]:
    runs = [result[scheme]['model'] for result in seed_results]
    return _aggregate_scheme(runs)


def _curve_mean(seed_results: List[Dict[str, object]]) -> List[float]:
    curves = [result['federated']['curve'] for result in seed_results]
    if not curves:
        return []
    width = min(len(curve) for curve in curves)
    return [round(statistics.fmean(curve[i] for curve in curves), 4) for i in range(width)]


def run_grouped(
    rows: Sequence[Email], config: EvalConfig, seeds: Sequence[int], corpus_report: Dict[str, object]
) -> Dict[str, object]:
    """In-distribution protocol: grouped train/test split, five seeds."""
    seed_results: List[Dict[str, object]] = []
    splits = []
    for seed in seeds:
        train, test = split_by_group(rows, test_ratio=config.test_ratio, seed=seed)
        splits.append({'seed': seed, 'train': len(train), 'test': len(test)})
        print(f'  [grouped] seed {seed}: train={len(train)} test={len(test)}', flush=True)
        started = time.perf_counter()
        seed_results.append(run_protocol(list(train), list(test), config, seed))
        print(f'  [grouped] seed {seed} done in {time.perf_counter() - started:.1f}s', flush=True)

    local_scores = [result['local_isolated'] for result in seed_results]
    return {
        'protocol': 'grouped',
        'splits': splits,
        'class_counts': class_counts(rows),
        'origins': origin_counts(rows),
        'train_rows': seed_results[0]['train_rows'],
        'test_rows': seed_results[0]['test_rows'],
        'class_counts_test': class_counts(test) if splits else {},
        'corpus': corpus_report,
        'schemes': {
            'centralized': _protocol_summary(seed_results, 'centralized'),
            'federated': _protocol_summary(seed_results, 'federated'),
            'local_isolated': {
                'accuracy': mean_std([run['accuracy_mean'] for run in local_scores]),
                'accuracy_min': min(run['accuracy_min'] for run in local_scores),
                'macro_f1': mean_std([run['macro_f1_mean'] for run in local_scores]),
            },
        },
        'curves': {'federated_mean': _curve_mean(seed_results)},
        'seeds': seed_results,
    }


def run_cross_source(
    rows: Sequence[Email], config: EvalConfig, seeds: Sequence[int], corpus_report: Dict[str, object]
) -> Dict[str, object]:
    """Domain-shift protocol: unseen origins for every class on the test side."""
    train_sources = SA_SOURCES + TRAIN_EXTERNAL
    train = cap_per_class([row for row in rows if row.source in train_sources], config.max_per_class, seed=7)
    test = cap_per_class([row for row in rows if row.source in TEST_EXTERNAL], config.max_per_class, seed=7)
    seed_results: List[Dict[str, object]] = []
    for seed in seeds:
        print(f'  [cross] seed {seed}: train={len(train)} test={len(test)}', flush=True)
        started = time.perf_counter()
        seed_results.append(run_protocol(train, test, config, seed))
        print(f'  [cross] seed {seed} done in {time.perf_counter() - started:.1f}s', flush=True)

    local_scores = [result['local_isolated'] for result in seed_results]
    return {
        'protocol': 'cross_source',
        'train_rows': len(train),
        'test_rows': len(test),
        'class_counts_train': class_counts(train),
        'class_counts_test': class_counts(test),
        'origins_train': origin_counts(train),
        'origins_test': origin_counts(test),
        'corpus': corpus_report,
        'schemes': {
            'centralized': _protocol_summary(seed_results, 'centralized'),
            'federated': _protocol_summary(seed_results, 'federated'),
            'local_isolated': {
                'accuracy': mean_std([run['accuracy_mean'] for run in local_scores]),
                'accuracy_min': min(run['accuracy_min'] for run in local_scores),
                'macro_f1': mean_std([run['macro_f1_mean'] for run in local_scores]),
            },
        },
        'curves': {'federated_mean': _curve_mean(seed_results)},
        'seeds': seed_results,
    }


# --- Markdown report ---


def _scheme_table(protocol: Dict[str, object]) -> List[str]:
    lines = [
        '| Esquema | Accuracy (media ± σ) | Mínimo | Macro-F1 |',
        '|---|---|---|---|',
    ]
    for scheme in ('centralized', 'federated', 'local_isolated'):
        data = protocol['schemes'][scheme]
        acc = data['accuracy']
        f1 = data['macro_f1']
        lines.append(
            f"| {scheme} | {acc['mean']:.4f} ± {acc['std']:.4f} | "
            f"{data.get('accuracy_min', acc['min']):.4f} | {f1['mean']:.4f} ± {f1['std']:.4f} |"
        )
    return lines


def _per_class_table(protocol: Dict[str, object], scheme: str) -> List[str]:
    data = protocol['schemes'][scheme]
    if 'per_class' not in data:
        return ['_Sin desglose por clase para modelos locales aislados._']
    lines = [
        f'**{scheme}**',
        '',
        '| Clase | Soporte | Precisión | Recall | F1 | FP | FN |',
        '|---|---|---|---|---|---|---|',
    ]
    for label in LABELS:
        row = data['per_class'][label]
        lines.append(
            f"| {label} | {row['support']} | {row['precision']:.4f} | {row['recall']:.4f} | "
            f"{row['f1']:.4f} | {row['fp']} | {row['fn']} |"
        )
    return lines


def _confusion_table(protocol: Dict[str, object], scheme: str) -> List[str]:
    data = protocol['schemes'][scheme]
    if 'confusion' not in data:
        return []
    header = '| Real \\ Predicho | ' + ' | '.join(LABELS) + ' |'
    lines = [header, '|' + '---|' * (len(LABELS) + 1)]
    for actual in LABELS:
        cells = ' | '.join(str(data['confusion'][actual][pred]) for pred in LABELS)
        lines.append(f'| **{actual}** | {cells} |')
    return lines


def write_report(results: Dict[str, object], path: Path) -> None:
    corpus = results['corpus']
    lines = [
        '# Evaluación con corpus públicos reales',
        '',
        f"Generado: {results['generated_at']}",
        '',
        '## Configuración',
        '',
        '```json',
        json.dumps(results['config'], indent=2),
        '```',
        '',
        '## Corpus',
        '',
        f"- Mensajes descargados: **{corpus['downloaded']}**",
        f"- Descartados por cuerpo vacío: {corpus['dedup']['too_short']}",
        f"- Duplicados exactos: {corpus['dedup']['exact_duplicate']}",
        f"- Duplicados por plantilla: {corpus['dedup']['template_duplicate']}",
        f"- Mensajes conservados: **{corpus['dedup']['kept']}**",
        f"- Clases: {corpus['class_counts']}",
        '',
        '| Fuente | Mensajes |',
        '|---|---|',
    ]
    for source, count in corpus['sources'].items():
        lines.append(f'| {source} | {count} |')

    for key in ('grouped', 'cross_source'):
        protocol = results['protocols'].get(key)
        if not protocol:
            continue
        title = 'Protocolo A — partición agrupada (todas las fuentes)' if key == 'grouped' else \
            'Protocolo B — cambio de dominio (orígenes de prueba no vistos en ninguna clase)'
        lines += ['', f'## {title}', '']
        lines.append(f"- Filas de entrenamiento: {protocol['train_rows']}")
        lines.append(f"- Filas de prueba: {protocol['test_rows']}")
        lines.append(f"- Clases en prueba: {protocol.get('class_counts_test') or protocol.get('class_counts')}")
        lines += ['', '### Resultados por esquema', ''] + _scheme_table(protocol)
        lines += ['', f"Curva FedAvg (accuracy reservada por ronda): {protocol['curves']['federated_mean']}"]
        for scheme in ('centralized', 'federated'):
            lines += ['', '### Detalle por clase'] + [''] + _per_class_table(protocol, scheme)
            lines += ['', '### Matriz de confusión (suma de las 5 semillas)'] + [''] + _confusion_table(protocol, scheme)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf8')


# --- CLI ---


def build_corpus(max_per_class: int) -> tuple[List[Email], Dict[str, object]]:
    downloaded = corpora.load_corpus()
    kept, dedup_stats = deduplicate(downloaded)
    capped = cap_per_class(kept, max_per_class, seed=42)
    report = {
        'downloaded': len(downloaded),
        'dedup': dedup_stats,
        'class_counts': class_counts(capped),
        'sources': {source: stats['total'] for source, stats in corpora.source_stats(downloaded).items()},
        'origins': origin_counts(capped),
    }
    return capped, report


def main() -> None:
    parser = argparse.ArgumentParser(description='External validation on real corpora')
    parser.add_argument('--seeds', type=int, default=5, help='number of seeds (default 5)')
    parser.add_argument('--max-per-class', type=int, default=800, help='cap per class after dedup')
    parser.add_argument('--epochs', type=int, default=15, help='centralized/local SGD epochs')
    parser.add_argument('--rounds', type=int, default=10, help='FedAvg rounds')
    parser.add_argument('--local-epochs', type=int, default=5, help='local epochs per FL round')
    parser.add_argument('--max-features', type=int, default=20000, help='vocabulary cap')
    parser.add_argument('--protocols', default='grouped,cross_source', help='comma separated protocols')
    parser.add_argument('--skip-download', action='store_true', help='use the cached archives only')
    parser.add_argument('--out', default=str(RESULTS_DIR), help='output directory')
    args = parser.parse_args()

    if not args.skip_download:
        print('Descargando corpus (idempotente)...', flush=True)
        corpora.download_all()

    config = EvalConfig(
        epochs=args.epochs,
        max_features=args.max_features,
        fl_rounds=args.rounds,
        fl_local_epochs=args.local_epochs,
        max_per_class=args.max_per_class,
    )
    seeds = SEEDS[: args.seeds]
    rows, corpus_report = build_corpus(args.max_per_class)
    print(
        f"Corpus: {corpus_report['downloaded']} descargados -> "
        f"{corpus_report['dedup']['kept']} únicos -> {len(rows)} usados",
        flush=True,
    )
    print(f"Ajuste de vocabulario: min_df={config.min_df}, max_features={config.max_features}", flush=True)

    protocols = [p.strip() for p in args.protocols.split(',') if p.strip()]
    results: Dict[str, object] = {
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'config': config.as_dict() | {'seeds': seeds},
        'corpus': corpus_report,
        'protocols': {},
    }
    if 'grouped' in protocols:
        print('Protocolo A: partición agrupada', flush=True)
        results['protocols']['grouped'] = run_grouped(rows, config, seeds, corpus_report)
    if 'cross_source' in protocols:
        print('Protocolo B: cambio de dominio', flush=True)
        results['protocols']['cross_source'] = run_cross_source(rows, config, seeds, corpus_report)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'real_corpus_results.json').write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding='utf8'
    )
    write_report(results, out / 'report.md')
    print(f'\nResultados en {out}', flush=True)
    for key, protocol in results['protocols'].items():
        scheme = protocol['schemes']['centralized']['accuracy']
        fed = protocol['schemes']['federated']['accuracy']
        local = protocol['schemes']['local_isolated']['accuracy']
        print(
            f"  {key}: centralizado {scheme['mean']:.4f}, federado {fed['mean']:.4f}, "
            f"locales {local['mean']:.4f}",
            flush=True,
        )


if __name__ == '__main__':
    main()
