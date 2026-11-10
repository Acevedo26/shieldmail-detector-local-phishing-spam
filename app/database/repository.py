import sqlite3
from pathlib import Path
from contextlib import contextmanager
class Database:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf8'))
            c.execute("INSERT OR IGNORE INTO model_versions(version,algorithm,accuracy,precision,recall,f1_score,active) VALUES(?,?,?,?,?,?,1)",('synthetic-1.0','TF-IDF + Logistic Regression (softmax)',None,None,None,None))
            for p,t,s in [('verify','keyword','high'),('password','keyword','high'),('account suspended','phrase','high'),('bit.ly','domain','medium'),('login','keyword','medium'),('credential','keyword','high')]:
                c.execute('INSERT OR IGNORE INTO threat_patterns(pattern,pattern_type,severity) VALUES(?,?,?)',(p,t,s))
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
        try: yield c; c.commit()
        except: c.rollback(); raise
        finally: c.close()
    def patterns(self):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT * FROM threat_patterns WHERE active=1 ORDER BY pattern')]
    def add_pattern(self,pattern,typ='keyword',severity='medium'):
        with self.connect() as c: c.execute('INSERT INTO threat_patterns(pattern,pattern_type,severity) VALUES(?,?,?)',(pattern.strip().casefold(),typ,severity))
    def delete_pattern(self,pid):
        with self.connect() as c: c.execute('DELETE FROM threat_patterns WHERE id=?',(pid,))
    def save_analysis(self,email,classification,confidence,risk,signals):
        with self.connect() as c:
            cur=c.execute('INSERT INTO emails(sender,subject,body,received_at) VALUES(?,?,?,?)',(email.get('sender'),email.get('subject'),email.get('body',''),email.get('received_at'))); eid=cur.lastrowid
            cur=c.execute('INSERT INTO detections(email_id,model_version_id,classification,confidence,risk_score) VALUES(?,1,?,?,?)',(eid,classification,confidence,risk)); did=cur.lastrowid
            c.executemany('INSERT INTO analysis_signals(detection_id,signal_type,description,severity,score) VALUES(?,?,?,?,?)',[(did,s['type'],s['description'],s['severity'],s['score']) for s in signals])
            return did
    def history(self,limit=200):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT d.id,d.classification,d.confidence,d.risk_score,d.analyzed_at,e.sender,e.subject,e.body FROM detections d JOIN emails e ON e.id=d.email_id ORDER BY d.id DESC LIMIT ?',(limit,))]
    def signals(self,did):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT * FROM analysis_signals WHERE detection_id=?',(did,))]
    def feedback(self,did,label,comments=''):
        with self.connect() as c: c.execute('INSERT INTO feedback(detection_id,corrected_class,comments) VALUES(?,?,?)',(did,label,comments))
    def stats(self):
        with self.connect() as c:
            total=c.execute('SELECT COUNT(*) FROM detections').fetchone()[0]
            classes={r['classification']:r['n'] for r in c.execute('SELECT classification,COUNT(*) n FROM detections GROUP BY classification')}
            return total,classes
