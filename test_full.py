from app.core.email_parser import parse_eml
from app.database.repository import Database
from app.ml.classifier import LocalClassifier
from app.services.detection_service import DetectionService

db = Database('data/database/detector_phishing.db')
model = LocalClassifier.load('models/model.json')
service = DetectionService(db, model)

tests = [
    ('Tu contraseña se actualizó correctamente', 'safe'),
    ('Agenda de reunión semanal', 'safe'),
    ('Verifica tu contraseña ahora', 'phishing'),
    ('Oferta especial descuento', 'spam'),
    ('Actividad inusual en tu cuenta', 'suspicious'),
]

for text, expected in tests:
    email = {'sender': 'test@test.com', 'subject': 'Test', 'body': text, 'received_at': 'now'}
    r = service.analyze(email)
    signals = [s['type'] for s in r['signals']]
    print('{:10s} {:.2%} risk={:3d} signals={} | {} (expected: {})'.format(
        r['classification'], r['confidence'], r['risk'], signals, text, expected))