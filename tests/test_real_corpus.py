"""Tests for the real-corpus evaluation package (no network, inline fixtures)."""

from __future__ import annotations

import unittest

from app.federated.messages import dict_to_model_hashed, model_to_dict_hashed
from app.ml.classifier import LABELS, LocalClassifier
from evaluation.corpora import Email
from evaluation.dataset import (
    cap_per_class,
    deduplicate,
    normalize,
    split_by_group,
    template_key,
)
from evaluation.harness import hashed_predict
from evaluation.metrics import summarize


def make_email(label: str, subject: str, body: str, origin: str = 'unit/test') -> Email:
    return Email('unit', origin, label, subject, body)


def sample_corpus() -> list[Email]:
    variants = [
        'alfa', 'beta', 'gama', 'delta', 'epsilon', 'zeta',
        'eta', 'theta', 'iota', 'kappa', 'lambda', 'mu',
    ]
    rows: list[Email] = []
    for label, words in (
        ('safe', ('informe mensual disponible en la carpeta compartida del equipo',)),
        ('spam', ('descuento exclusivo compra ahora promocion por tiempo limitado',)),
        ('phishing', ('verifica tu contrasena urgente en el portal de seguridad',)),
    ):
        for index, variant in enumerate(variants):
            rows.append(
                make_email(
                    label,
                    f'{label} asunto {variant}',
                    f'{words[0]} variante {variant} con texto suficiente para pasar el filtro',
                )
            )
    return rows


class TestNormalization(unittest.TestCase):
    def test_masks_volatile_parts(self):
        first = normalize('Visita http://bit.ly/x1 y llama al 8877-12, paga en 24 horas')
        second = normalize('Visita http://evil.example/y9 y llama al 1234-99, paga en 72 horas')
        self.assertEqual(first, second)

    def test_masks_email_addresses(self):
        self.assertIn(' email ', normalize('Escribe a soporte@banco.com ahora'))


class TestDeduplication(unittest.TestCase):
    def test_removes_empty_exact_and_template_duplicates(self):
        rows = [
            make_email('safe', 'Informe', 'Este es el cuerpo original numero 1 con contenido suficiente para el filtro'),
            make_email('safe', 'Informe', 'Este es el cuerpo original numero 1 con contenido suficiente para el filtro'),
            make_email('safe', 'Informe', 'Este es el cuerpo original numero 2 con contenido suficiente para el filtro'),
            make_email('spam', 'Oferta', 'corto'),
        ]
        kept, stats = deduplicate(rows)
        self.assertEqual(len(kept), 1)
        self.assertEqual(stats['exact_duplicate'], 1)
        self.assertEqual(stats['template_duplicate'], 1)
        self.assertEqual(stats['too_short'], 1)

    def test_keeps_distinct_messages(self):
        rows = [
            make_email('safe', 'A', 'contenido completamente distinto sobre la reunion del equipo de trabajo'),
            make_email('spam', 'B', 'otro contenido igualmente distinto sobre una promocion de descuentos'),
        ]
        kept, _ = deduplicate(rows)
        self.assertEqual(len(kept), 2)


class TestSplitByGroup(unittest.TestCase):
    def test_groups_never_straddle_train_and_test(self):
        train, test = split_by_group(sample_corpus(), test_ratio=0.25, seed=42)
        train_keys = {template_key(row) for row in train}
        test_keys = {template_key(row) for row in test}
        self.assertTrue(train and test)
        self.assertFalse(train_keys & test_keys)

    def test_every_class_appears_on_both_sides(self):
        train, test = split_by_group(sample_corpus(), test_ratio=0.25, seed=7)
        self.assertEqual({row.label for row in train}, {'safe', 'spam', 'phishing'})
        self.assertEqual({row.label for row in test}, {'safe', 'spam', 'phishing'})

    def test_is_reproducible_per_seed(self):
        first = split_by_group(sample_corpus(), seed=11)
        second = split_by_group(sample_corpus(), seed=11)
        self.assertEqual([r.body for r in first[0]], [r.body for r in second[0]])
        self.assertEqual([r.body for r in first[1]], [r.body for r in second[1]])


class TestCapPerClass(unittest.TestCase):
    def test_caps_and_keeps_origins(self):
        rows = [make_email('safe', f's{i}', f'cuerpo distinto numero {i} con relleno suficiente', origin=f'o{i % 2}') for i in range(10)]
        capped = cap_per_class(rows, max_per_class=4, seed=1)
        self.assertEqual(len(capped), 4)
        self.assertEqual(len({row.origin for row in capped}), 2)

    def test_none_keeps_everything(self):
        rows = sample_corpus()
        self.assertEqual(len(cap_per_class(rows, None)), len(rows))


class TestMetrics(unittest.TestCase):
    def test_per_class_precision_recall_and_errors(self):
        truth = ['safe', 'safe', 'spam', 'spam', 'phishing', 'phishing']
        predicted = ['safe', 'spam', 'spam', 'spam', 'phishing', 'safe']
        result = summarize(truth, predicted, LABELS)
        self.assertAlmostEqual(result['accuracy'], 0.6667, places=3)
        self.assertEqual(result['per_class']['safe']['tp'], 1)
        self.assertEqual(result['per_class']['safe']['fp'], 1)
        self.assertEqual(result['per_class']['safe']['fn'], 1)
        self.assertEqual(result['per_class']['spam']['tp'], 2)
        self.assertEqual(result['per_class']['spam']['fp'], 1)
        self.assertEqual(result['per_class']['phishing']['fp'], 0)
        self.assertEqual(result['per_class']['phishing']['fn'], 1)

    def test_unsupported_class_is_excluded_from_macro(self):
        result = summarize(['safe', 'spam'], ['safe', 'spam'], LABELS)
        self.assertEqual(result['supported_classes'], ['safe', 'spam'])
        self.assertEqual(result['macro']['f1'], 1.0)
        self.assertEqual(result['per_class']['suspicious']['support'], 0)


class TestClassifierVocabularyCaps(unittest.TestCase):
    def test_defaults_keep_full_vocabulary(self):
        rows = sample_corpus()
        model = LocalClassifier().fit([row.as_row() for row in rows], epochs=3)
        self.assertGreater(len(model.vocab), 10)
        self.assertTrue(all(value >= 1 for value in model.idf.values()))

    def test_max_features_caps_vocabulary(self):
        rows = sample_corpus()
        model = LocalClassifier().fit([row.as_row() for row in rows], epochs=3, max_features=5)
        self.assertEqual(len(model.vocab), 5)
        self.assertEqual(len(model.idf), 5)
        self.assertEqual(len(model.weights[0]), 5)

    def test_min_df_filters_rare_terms(self):
        rows = [
            make_email('safe', 'comun', 'palabra comun repetida en varios documentos del corpus de prueba'),
            make_email('spam', 'comun', 'palabra comun repetida en varios documentos del corpus de prueba'),
            make_email('phishing', 'raro', 'palabra exclusiva que aparece una sola vez en el corpus de prueba'),
        ]
        model = LocalClassifier().fit([row.as_row() for row in rows], epochs=2, min_df=2)
        self.assertIn('comun', model.vocab)
        self.assertNotIn('exclusiva', model.vocab)


class TestHashedEvaluationPath(unittest.TestCase):
    def test_hashed_model_predicts_like_the_raw_model(self):
        salt = b'unit-test-salt'
        model = LocalClassifier().fit([row.as_row() for row in sample_corpus()], epochs=40)
        hashed = dict_to_model_hashed(model_to_dict_hashed(model, salt), salt)
        for row in sample_corpus()[:6]:
            text = f'{row.subject} {row.body}'
            self.assertEqual(hashed_predict(hashed, text, salt), model.predict(text)[0])


if __name__ == '__main__':
    unittest.main()
