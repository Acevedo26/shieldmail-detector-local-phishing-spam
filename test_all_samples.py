from app.core.email_parser import parse_eml
from app.database.repository import Database
from app.ml.classifier import LocalClassifier
from app.services.detection_service import DetectionService

db = Database('data/database/detector_phishing.db')
model = LocalClassifier.load('models/model.json')
service = DetectionService(db, model)

samples = [
    ('safe', 'data/samples/sample_safe.eml'),
    ('phishing', 'data/samples/sample_phishing.eml'),
    ('spam', 'data/samples/sample_spam.eml'),
    ('suspicious', 'data/samples/sample_suspicious.eml'),
]

for label, path in samples:
    email = parse_eml(path)
    r = service.analyze(email)
    signals = [s['type'] for s in r['signals']]
    print(f'{label}: classified as {r["classification"]} ({r["confidence"]:.2%}) signals: {signals}')