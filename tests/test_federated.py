"""Tests for Federated Learning components."""

import sys, unittest, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.federated.fedavg import (
    compute_weighted_average,
    apply_updates_to_model,
    aggregate_updates,
    compute_model_delta,
    _zeros_like,
    _add_weights,
    _scale_weights,
)
from app.federated.messages import (
    build_global_vocab,
    map_weights_to_global,
    map_global_to_local,
    model_to_dict,
    dict_to_model,
    create_model_update,
    serialize_update,
    deserialize_update,
)
from app.ml.classifier import LocalClassifier
from app.ml.train_model import create_dataset, train


class FedAvgMathTests(unittest.TestCase):
    """Unit tests for pure FedAvg math functions."""

    def test_zeros_like(self):
        w = [[1.0, 2.0], [3.0, 4.0]]
        z = _zeros_like(w)
        self.assertEqual(z, [[0.0, 0.0], [0.0, 0.0]])

    def test_add_weights(self):
        a = [[1.0, 2.0], [3.0, 4.0]]
        b = [[0.5, 0.5], [0.5, 0.5]]
        result = _add_weights(a, b)
        self.assertEqual(result, [[1.5, 2.5], [3.5, 4.5]])

    def test_scale_weights(self):
        a = [[2.0, 4.0], [6.0, 8.0]]
        result = _scale_weights(a, 0.5)
        self.assertEqual(result, [[1.0, 2.0], [3.0, 4.0]])

    def test_weighted_average_scalar(self):
        """Test with 1D weights (simplified) - 4 classes x 1 vocab"""
        updates = [
            {'weights_delta': [[1.0], [1.0], [1.0], [1.0]], 'bias_delta': [0.0, 0.0, 0.0, 0.0], 'num_samples': 100},
            {'weights_delta': [[3.0], [3.0], [3.0], [3.0]], 'bias_delta': [0.0, 0.0, 0.0, 0.0], 'num_samples': 300},
        ]
        # (100/400)*1 + (300/400)*3 = 0.25 + 2.25 = 2.5
        agg_w, _ = compute_weighted_average(updates, global_vocab_size=1)
        for c in range(4):
            self.assertAlmostEqual(agg_w[c][0], 2.5, places=4)

    def test_weighted_average_vector(self):
        """Test with multi-dimensional weights - 4 classes x 2 vocab"""
        updates = [
            {'weights_delta': [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]], 'bias_delta': [0.1, 0.2, 0.3, 0.4], 'num_samples': 100},
            {'weights_delta': [[3.0, 4.0], [5.0, 6.0], [7.0, 8.0], [9.0, 10.0]], 'bias_delta': [0.3, 0.4, 0.5, 0.6], 'num_samples': 300},
        ]
        # Class 0: (100/400)*[1,2] + (300/400)*[3,4] = [0.25,0.5] + [2.25,3.0] = [2.5, 3.5]
        # Class 1: (100/400)*[3,4] + (300/400)*[5,6] = [0.75,1.0] + [3.75,4.5] = [4.5, 5.5]
        agg_w, agg_b = compute_weighted_average(updates, global_vocab_size=2)
        self.assertAlmostEqual(agg_w[0][0], 2.5)
        self.assertAlmostEqual(agg_w[0][1], 3.5)
        self.assertAlmostEqual(agg_w[1][0], 4.5)
        self.assertAlmostEqual(agg_w[1][1], 5.5)
        self.assertAlmostEqual(agg_b[0], 0.25)  # (0.1*100 + 0.3*300)/400
        self.assertAlmostEqual(agg_b[1], 0.35)

    def test_weighted_average_raises_on_empty(self):
        with self.assertRaises(ValueError):
            compute_weighted_average([], global_vocab_size=1)

    def test_weighted_average_raises_on_shape_mismatch(self):
        updates = [
            {'weights_delta': [[1.0]], 'bias_delta': [0.0], 'num_samples': 100},
            {'weights_delta': [[1.0, 2.0]], 'bias_delta': [0.0], 'num_samples': 100},  # wrong vocab size
        ]
        with self.assertRaises(ValueError):
            compute_weighted_average(updates, global_vocab_size=1)

    def test_compute_model_delta(self):
        """Test delta computation between two models with same vocab."""
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / 'data.csv'
            model_path = Path(d) / 'model.json'
            create_dataset(data)
            model1, _ = train(data, model_path)

            # Create a copy and modify weights slightly
            import copy
            model2 = copy.deepcopy(model1)
            for c in range(4):
                for j in range(len(model2.vocab)):
                    model2.weights[c][j] += 0.1
                model2.bias[c] += 0.05

            w_delta, b_delta = compute_model_delta(model1, model2)
            self.assertEqual(len(w_delta), 4)
            self.assertEqual(len(w_delta[0]), len(model1.vocab))
            self.assertEqual(len(b_delta), 4)
            # All deltas should be 0.1 / 0.05
            for c in range(4):
                for j in range(len(model1.vocab)):
                    self.assertAlmostEqual(w_delta[c][j], 0.1)
                self.assertAlmostEqual(b_delta[c], 0.05)

    def test_compute_model_delta_raises_on_vocab_mismatch(self):
        m1 = LocalClassifier()
        m1.vocab = {'a': 0, 'b': 1}
        m1.weights = [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6], [0.7, 0.8]]
        m1.bias = [0.0, 0.0, 0.0, 0.0]
        m1.trained = True

        m2 = LocalClassifier()
        m2.vocab = {'a': 0, 'c': 1}  # different vocab
        m2.weights = [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6], [0.7, 0.8]]
        m2.bias = [0.0, 0.0, 0.0, 0.0]
        m2.trained = True

        with self.assertRaises(ValueError):
            compute_model_delta(m1, m2)


class MessageTests(unittest.TestCase):
    """Tests for message serialization and vocab alignment."""

    def test_build_global_vocab(self):
        vocab1 = {'a': 0, 'b': 1}
        vocab2 = {'b': 0, 'c': 1}
        global_vocab = build_global_vocab([vocab1, vocab2])
        # Sorted union: a, b, c
        self.assertEqual(global_vocab, {'a': 0, 'b': 1, 'c': 2})

    def test_map_weights_to_global(self):
        local_vocab = {'x': 0, 'y': 1}
        global_vocab = {'x': 0, 'y': 1, 'z': 2}
        local_w = [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]]
        local_b = [0.1, 0.2, 0.3, 0.4]

        global_w, global_b = map_weights_to_global(local_w, local_b, local_vocab, global_vocab)

        self.assertEqual(len(global_w), 4)
        self.assertEqual(len(global_w[0]), 3)
        # x->0: 1.0, y->1: 2.0, z->2: 0.0 (missing)
        self.assertEqual(global_w[0], [1.0, 2.0, 0.0])
        self.assertEqual(global_b, local_b)

    def test_map_global_to_local(self):
        global_vocab = {'x': 0, 'y': 1, 'z': 2}
        local_vocab = {'y': 0, 'x': 1}  # different order
        global_w = [[10.0, 20.0, 30.0], [40.0, 50.0, 60.0], [70.0, 80.0, 90.0], [100.0, 110.0, 120.0]]
        global_b = [0.1, 0.2, 0.3, 0.4]

        local_w, local_b = map_global_to_local(global_w, global_b, global_vocab, local_vocab)

        self.assertEqual(len(local_w), 4)
        self.assertEqual(len(local_w[0]), 2)
        # local y->0 gets global y(1)=20.0, local x->1 gets global x(0)=10.0
        self.assertEqual(local_w[0], [20.0, 10.0])
        self.assertEqual(local_b, global_b)

    def test_round_trip_vocab_alignment(self):
        """Full round-trip: local -> global -> local preserves weights."""
        local_vocab = {'phishing': 0, 'password': 1, 'verify': 2}
        global_vocab = {'discount': 0, 'offer': 1, 'password': 2, 'phishing': 3, 'spam': 4, 'verify': 5}
        local_w = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6], [0.7, 0.8, 0.9], [1.0, 1.1, 1.2]]
        local_b = [0.01, 0.02, 0.03, 0.04]

        global_w, global_b = map_weights_to_global(local_w, local_b, local_vocab, global_vocab)
        back_w, back_b = map_global_to_local(global_w, global_b, global_vocab, local_vocab)

        self.assertEqual(back_w, local_w)
        self.assertEqual(back_b, local_b)

    def test_model_serialization_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / 'data.csv'
            model_path = Path(d) / 'model.json'
            create_dataset(data)
            model, _ = train(data, model_path)

            # Serialize and deserialize
            data_dict = model_to_dict(model)
            model2 = dict_to_model(data_dict)

            self.assertEqual(model2.vocab, model.vocab)
            self.assertEqual(model2.idf, model.idf)
            self.assertEqual(model2.weights, model.weights)
            self.assertEqual(model2.bias, model.bias)
            self.assertEqual(model2.trained, model.trained)

            # Predictions should match
            label1, conf1, _ = model.predict('test email')
            label2, conf2, _ = model2.predict('test email')
            self.assertEqual(label1, label2)
            self.assertAlmostEqual(conf1, conf2)

    def test_update_serialization(self):
        update = create_model_update(
            client_id='client-1',
            round_num=3,
            weights_delta=[[0.1]*5]*4,
            bias_delta=[0.01]*4,
            num_samples=128,
            metrics={'accuracy': 0.85},
        )
        json_str = serialize_update(update)
        update2 = deserialize_update(json_str)

        self.assertEqual(update2['client_id'], 'client-1')
        self.assertEqual(update2['round'], 3)
        self.assertEqual(update2['num_samples'], 128)
        self.assertEqual(update2['metrics']['accuracy'], 0.85)


class FederatedIntegrationTests(unittest.TestCase):
    """Integration tests using real classifier training."""

    def test_aggregate_updates_end_to_end(self):
        """Full cycle: train global -> split data -> clients train -> aggregate -> verify."""
        with tempfile.TemporaryDirectory() as d:
            data_path = Path(d) / 'data.csv'
            model_path = Path(d) / 'model.json'
            create_dataset(data_path)
            global_model, _ = train(data_path, model_path)  # This IS the global model initially

            vocab_size = len(global_model.vocab)

            # Simulate 2 client updates (in reality they'd train locally)
            # Client 1: small change
            update1 = {
                'weights_delta': global_model.weights,  # Using full weights as "delta" for test
                'bias_delta': global_model.bias,
                'num_samples': 100,
            }
            # Client 2: same (simulating identical training)
            update2 = {
                'weights_delta': global_model.weights,
                'bias_delta': global_model.bias,
                'num_samples': 200,
            }

            # Aggregate should produce same weights (weighted average of identical)
            agg_model = aggregate_updates([update1, update2], global_model)

            # Verify model still works
            label, conf, probs = agg_model.predict('Cuenta suspendida verifica contraseña')
            self.assertIn(label, ('phishing', 'suspicious'))


if __name__ == '__main__':
    unittest.main(verbosity=2)