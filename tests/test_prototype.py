import sys, unittest, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.structures.trie import Trie
from app.structures.max_heap import MaxHeap
from app.core.preprocessing import normalize,tokens,extract_urls
from app.core.email_parser import parse_eml
from app.ml.train_model import create_dataset,train
from app.ml.classifier import LocalClassifier
from app.database.repository import Database
from app.services.detection_service import DetectionService

class PrototypeTests(unittest.TestCase):
 def test_01_trie_insert_search(self):
  t=Trie();t.insert('phishing');self.assertTrue(t.search('PHISHING'))
 def test_02_trie_prefix_delete(self):
  t=Trie();t.insert('password');self.assertTrue(t.starts_with('pass'));self.assertTrue(t.delete('password'));self.assertFalse(t.search('password'))
 def test_03_heap_priority(self):
  h=MaxHeap();h.insert(2,'low');h.insert(9,'high');self.assertEqual(h.extract_max(),'high')
 def test_04_heap_stability(self):
  h=MaxHeap();h.insert(4,'first');h.insert(4,'second');self.assertEqual(h.extract_max(),'first')
 def test_05_heap_empty(self): self.assertTrue(MaxHeap().is_empty())
 def test_06_normalize(self): self.assertEqual(normalize('  HOLA   Mundo '),'hola mundo')
 def test_07_tokens(self): self.assertIn('correo',tokens('Correo seguro'))
 def test_08_urls(self): self.assertEqual(len(extract_urls('visite https://example.com')),1)
 def test_09_parse_eml(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.eml';p.write_text('From: a@b.com\nSubject: Hola\nContent-Type: text/plain; charset=utf-8\n\nMensaje de prueba',encoding='utf8');e=parse_eml(p);self.assertEqual(e['subject'],'Hola');self.assertIn('Mensaje',e['body'])
 def test_10_dataset_count(self):
  with tempfile.TemporaryDirectory() as d: self.assertEqual(len(create_dataset(Path(d)/'x.csv')),640)
 def test_11_classifier_train_predict(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.csv';m=Path(d)/'m.json';create_dataset(p);model,metrics=train(p,m);self.assertIn(model.predict('Cuenta suspendida verifica contraseña http://bit.ly')[0],('phishing','suspicious'));self.assertEqual(metrics['test_count'],128)
 def test_12_database_patterns(self):
  with tempfile.TemporaryDirectory() as d:
   db=Database(Path(d)/'x.db');db.add_pattern('custom-test');self.assertTrue(any(x['pattern']=='custom-test' for x in db.patterns()))

 def test_12b_database_patterns_soft_delete(self):
  """delete_pattern debe desactivar (active=0) no borrar fisicamente; reactivate_pattern restaura."""
  with tempfile.TemporaryDirectory() as d:
   db = Database(Path(d)/'x.db')
   db.add_pattern('test-pattern')
   patterns = db.patterns()
   self.assertEqual(len(patterns), 7)
   pid = next(p['id'] for p in patterns if p['pattern'] == 'test-pattern')
   db.delete_pattern(pid)
   self.assertEqual(len(db.patterns()), 6)
   all_patterns = db.all_patterns()
   self.assertEqual(len(all_patterns), 7)
   inactive = next(p for p in all_patterns if p['id'] == pid)
   self.assertEqual(inactive['active'], 0)
   db.reactivate_pattern(pid)
   self.assertEqual(len(db.patterns()), 7)

 def test_13_database_persistence_feedback(self):
  with tempfile.TemporaryDirectory() as d:
   db=Database(Path(d)/'x.db');did=db.save_analysis({'body':'hello'},'safe',.8,5,[]);db.feedback(did,'spam');self.assertEqual(len(db.history()),1)
 def test_14_detection_end_to_end(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.csv';m=Path(d)/'m.json';create_dataset(p);model,_=train(p,m);db=Database(Path(d)/'x.db');r=DetectionService(db,model).analyze({'subject':'Cuenta suspendida','body':'Verifica tu contraseña inmediatamente http://bit.ly/login'});self.assertIn(r['classification'],('phishing','suspicious'));self.assertEqual(len(db.history()),1)

 def test_15_heap_extract_max_returns_item_tuple(self):
  """MaxHeap.extract_max() debe retornar el item insertado directamente (no tupla anidada)."""
  h = MaxHeap()
  item = ('/path/to/file.eml', {'subject': 'Test', 'body': 'Contenido'})
  h.insert(50, item)
  extracted = h.extract_max()
  self.assertEqual(extracted, item)
  self.assertIsInstance(extracted, tuple)
  self.assertEqual(len(extracted), 2)
  self.assertEqual(extracted[0], '/path/to/file.eml')
  self.assertIsInstance(extracted[1], dict)

if __name__=='__main__':unittest.main(verbosity=2)