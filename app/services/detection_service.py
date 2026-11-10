from app.core.heuristic_engine import analyze_heuristics
from app.core.preprocessing import features_text
from app.structures.trie import Trie
from app.ml.classifier import LABELS
class DetectionService:
    def __init__(self,db,model): self.db=db; self.model=model
    def analyze(self,email):
        trie=Trie()
        for p in self.db.patterns(): trie.insert(p['pattern'])
        h,signals,urls,matches=analyze_heuristics(email.get('subject',''),email.get('body',''),trie)
        label,confidence,probs=self.model.predict(features_text(email.get('subject',''),email.get('body','')))
        risk=max(h,round(100*(1-probs['safe'])))
        # Reglas explícitas de decisión para reforzar señales críticas.
        if any(s['type'] in ('credentials','trie_match') and s['severity']=='high' for s in signals) and label=='safe': label='suspicious'
        if label=='safe' and risk>=55: label='suspicious'
        if label=='suspicious' and any(s['type']=='credentials' for s in signals): label='phishing'
        if not signals: signals=[{'type':'model','description':'Clasificación basada en el modelo local; no se encontraron patrones heurísticos activos.','score':0,'severity':'low'}]
        did=self.db.save_analysis(email,label,confidence,risk,signals)
        return {'id':did,'classification':label,'confidence':confidence,'risk':risk,'signals':signals,'urls':urls,'matches':matches,'probabilities':probs}
