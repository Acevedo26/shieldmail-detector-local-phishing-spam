from app.core.email_parser import parse_eml
from app.database.repository import Database
from app.ml.classifier import LocalClassifier
from app.services.detection_service import DetectionService

db = Database('data/database/detector_phishing.db')
model = LocalClassifier.load('models/model.json')
service = DetectionService(db, model)

# Test the safe sample
email = parse_eml('data/samples/sample_safe.eml')
print('Parsed email:', email)
r = service.analyze(email)
print('Result:', r['classification'], 'confidence:', f'{r["confidence"]:.2%}')
print('Signals:', r['signals'])