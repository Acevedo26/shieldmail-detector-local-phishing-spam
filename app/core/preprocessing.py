import re
URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.I)
def normalize(text): return re.sub(r"\s+", " ", (text or "").casefold()).strip()
def tokens(text): return re.findall(r"[a-záéíóúñ0-9]+", normalize(text))
def extract_urls(text): return URL_RE.findall(text or "")
def features_text(subject, body): return normalize((subject or "") + " " + (body or ""))
