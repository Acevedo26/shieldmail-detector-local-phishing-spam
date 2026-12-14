"""Classification metrics: confusion matrix, per-class scores, error counts."""

from __future__ import annotations

from typing import Dict, List, Sequence


def confusion_matrix(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]
) -> Dict[str, Dict[str, int]]:
    """Counts[actual][predicted], restricted to the given labels."""
    matrix = {actual: {pred: 0 for pred in labels} for actual in labels}
    for actual, pred in zip(y_true, y_pred):
        if actual in matrix:
            row = matrix[actual]
            if pred in row:
                row[pred] += 1
    return matrix


def _divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def summarize(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]
) -> Dict[str, object]:
    """Accuracy, per-class precision/recall/F1, FP/FN and a confusion matrix.

    Classes without support (no test example) are reported with ``support: 0``
    and excluded from the macro average, so an unrepresented class cannot
    inflate or deflate the headline number.
    """
    matrix = confusion_matrix(y_true, y_pred, labels)
    total = len(y_true)
    correct = sum(matrix[label][label] for label in labels)

    per_class: Dict[str, Dict[str, float]] = {}
    supported: List[str] = []
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in labels if actual != label)
        fn = sum(matrix[label][pred] for pred in labels if pred != label)
        support = tp + fn
        predicted = tp + fp
        precision = _divide(tp, predicted)
        recall = _divide(tp, support)
        f1 = _divide(2 * precision * recall, precision + recall)
        per_class[label] = {
            'support': support,
            'predicted': predicted,
            'tp': tp,
            'fp': fp,
            'fn': fn,
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4),
            'fp_rate': round(_divide(fp, total - support), 4),
            'fn_rate': round(_divide(fn, support), 4),
        }
        if support:
            supported.append(label)

    macro = {
        'precision': round(sum(per_class[l]['precision'] for l in supported) / len(supported), 4) if supported else 0.0,
        'recall': round(sum(per_class[l]['recall'] for l in supported) / len(supported), 4) if supported else 0.0,
        'f1': round(sum(per_class[l]['f1'] for l in supported) / len(supported), 4) if supported else 0.0,
    }

    return {
        'n': total,
        'accuracy': round(_divide(correct, total), 4),
        'macro': macro,
        'supported_classes': supported,
        'per_class': per_class,
        'confusion': matrix,
    }


def mean_std(values: Sequence[float]) -> Dict[str, float]:
    """Mean and population standard deviation of one metric across seeds."""
    if not values:
        return {'mean': 0.0, 'std': 0.0, 'min': 0.0}
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return {
        'mean': round(mean, 4),
        'std': round(variance ** 0.5, 4),
        'min': round(min(values), 4),
    }
