"""Clasificador multiclase TF-IDF + regresión logística (softmax) en Python puro."""
import json, math, random, re
from collections import Counter
from pathlib import Path
LABELS=['safe','spam','phishing','suspicious']
def tokenize(text): return re.findall(r"[a-záéíóúñ0-9]+", (text or '').casefold())
def vectorize(text, vocab):
    ts=tokenize(text); counts=Counter(ts + [a+'_'+b for a,b in zip(ts,ts[1:])]); total=max(1,len(ts))
    return {v: (1+math.log(counts[v]))*vocab[v] for v in counts if v in vocab}
def softmax(scores):
    m=max(scores); ex=[math.exp(max(-40,s-m)) for s in scores]; z=sum(ex); return [v/z for v in ex]
class LocalClassifier:
    def __init__(self): self.vocab={}; self.idf={}; self.weights=[]; self.bias=[0.0]*4; self.trained=False
    def fit(self, rows, epochs=180, lr=.18):
        docs=[tokenize(r['subject']+' '+r['body']) for r in rows]
        df=Counter(t for d in docs for t in set(d)); self.vocab={t:i for i,(t,n) in enumerate(df.items()) if n>=1}
        n=len(docs); self.idf={t:math.log((1+n)/(1+df[t]))+1 for t in self.vocab}
        # TF-IDF sparse vectors
        xs=[]
        for d in docs:
            c=Counter(d+[a+'_'+b for a,b in zip(d,d[1:])]); x={self.vocab[t]:(1+math.log(v))*self.idf[t] for t,v in c.items() if t in self.vocab}
            norm=math.sqrt(sum(v*v for v in x.values())) or 1; xs.append({k:v/norm for k,v in x.items()})
        self.weights=[[0.0]*len(self.vocab) for _ in LABELS]; self.bias=[0.0]*4
        rng=random.Random(17)
        for epoch in range(epochs):
            order=list(range(n)); rng.shuffle(order); rate=lr/(1+epoch*.012)
            for ix in order:
                x=xs[ix]; scores=[self.bias[c]+sum(self.weights[c][j]*v for j,v in x.items()) for c in range(4)]; probs=softmax(scores); y=LABELS.index(rows[ix]['label'])
                for c in range(4):
                    err=probs[c]-(1 if c==y else 0); self.bias[c]-=rate*err
                    for j,v in x.items(): self.weights[c][j]-=rate*(err*v+0.0008*self.weights[c][j])
        self.trained=True; return self
    def predict(self, text):
        if not self.trained: raise RuntimeError('Modelo no entrenado')
        ts=tokenize(text); c=Counter(ts+[a+'_'+b for a,b in zip(ts,ts[1:])]); x={self.vocab[t]:(1+math.log(v))*self.idf[t] for t,v in c.items() if t in self.vocab}
        norm=math.sqrt(sum(v*v for v in x.values())) or 1; x={k:v/norm for k,v in x.items()}
        scores=[self.bias[k]+sum(self.weights[k][j]*v for j,v in x.items()) for k in range(4)]; probs=softmax(scores); ix=max(range(4),key=lambda i:probs[i])
        return LABELS[ix], probs[ix], dict(zip(LABELS,probs))
    def save(self,path): Path(path).write_text(json.dumps({'vocab':self.vocab,'idf':self.idf,'weights':self.weights,'bias':self.bias},ensure_ascii=False),encoding='utf8')
    @classmethod
    def load(cls,path):
        d=json.loads(Path(path).read_text(encoding='utf8')); o=cls(); o.vocab={k:int(v) for k,v in d['vocab'].items()}; o.idf=d['idf']; o.weights=d['weights']; o.bias=d['bias']; o.trained=True; return o
