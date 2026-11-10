from email import policy
from email.parser import BytesParser
from pathlib import Path
from html import unescape
import re

def parse_eml(path):
    msg = BytesParser(policy=policy.default).parsebytes(Path(path).read_bytes())
    parts=[]
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == 'attachment': continue
            if part.get_content_type() in ('text/plain','text/html'):
                try: parts.append(part.get_content())
                except Exception: pass
    elif msg.get_content_type() in ('text/plain','text/html'):
        try: parts.append(msg.get_content())
        except Exception: pass
    body='\n'.join(str(p) for p in parts)
    body=re.sub(r'<[^>]+>', ' ', unescape(body))
    return {'sender':str(msg.get('From','')), 'subject':str(msg.get('Subject','')), 'body':body, 'received_at':str(msg.get('Date',''))}
