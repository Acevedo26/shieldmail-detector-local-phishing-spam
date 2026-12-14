"""Public real-world corpora used for external validation.

Sources (all free to redistribute for research use):

* SpamAssassin public corpus  -- https://spamassassin.apache.org/old/publiccorpus/
* Enron ham/spam dataset      -- https://github.com/MWiechmann/enron_spam_data
* Nazario phishing corpus     -- https://monkey.org/~jose/phishing/

Downloads are cached under ``data/real_corpus/raw/`` and are idempotent: a file
already present with the expected size is not fetched again. Nothing here needs
a third-party package.
"""

from __future__ import annotations

import bz2
import csv
import email
import hashlib
import io
import json
import mailbox
import re
import tarfile
import urllib.request
import zipfile
from dataclasses import dataclass, asdict
from email import policy
from pathlib import Path
from typing import Dict, List

RAW_DIR = Path('data/real_corpus/raw')
MANIFEST = 'manifest.json'
BODY_LIMIT = 4000
USER_AGENT = 'ShieldMail-eval/1.0 (academic research)'

#: id -> (url, archive kind, target label, origin tag)
SOURCES: Dict[str, Dict[str, str]] = {
    'sa-easy-ham': {
        'url': 'https://spamassassin.apache.org/old/publiccorpus/20030228_easy_ham.tar.bz2',
        'kind': 'tar.bz2',
        'label': 'safe',
        'origin': 'spamassassin/easy-ham',
    },
    'sa-easy-ham-2': {
        'url': 'https://spamassassin.apache.org/old/publiccorpus/20030228_easy_ham_2.tar.bz2',
        'kind': 'tar.bz2',
        'label': 'safe',
        'origin': 'spamassassin/easy-ham-2',
    },
    'sa-hard-ham': {
        'url': 'https://spamassassin.apache.org/old/publiccorpus/20030228_hard_ham.tar.bz2',
        'kind': 'tar.bz2',
        'label': 'safe',
        'origin': 'spamassassin/hard-ham',
    },
    'sa-spam': {
        'url': 'https://spamassassin.apache.org/old/publiccorpus/20030228_spam.tar.bz2',
        'kind': 'tar.bz2',
        'label': 'spam',
        'origin': 'spamassassin/spam',
    },
    'sa-spam-2': {
        'url': 'https://spamassassin.apache.org/old/publiccorpus/20030228_spam_2.tar.bz2',
        'kind': 'tar.bz2',
        'label': 'spam',
        'origin': 'spamassassin/spam-2',
    },
    'enron': {
        'url': 'https://raw.githubusercontent.com/MWiechmann/enron_spam_data/master/enron_spam_data.zip',
        'kind': 'zip-csv',
        'label': 'mixed',
        'origin': 'enron',
    },
    'nazario-phishing0': {
        'url': 'https://monkey.org/~jose/phishing/phishing0.mbox',
        'kind': 'mbox',
        'label': 'phishing',
        'origin': 'nazario/phishing0',
    },
    'nazario-phishing2': {
        'url': 'https://monkey.org/~jose/phishing/phishing2.mbox',
        'kind': 'mbox',
        'label': 'phishing',
        'origin': 'nazario/phishing2',
    },
    'nazario-2005': {
        'url': 'https://monkey.org/~jose/phishing/20051114.mbox',
        'kind': 'mbox',
        'label': 'phishing',
        'origin': 'nazario/20051114',
    },
}


@dataclass
class Email:
    """One normalized corpus message."""

    source: str
    origin: str
    label: str
    subject: str
    body: str

    def as_row(self) -> Dict[str, str]:
        """Row shape expected by ``LocalClassifier.fit``."""
        return {'subject': self.subject, 'body': self.body, 'label': self.label}


# --- Download / cache ---


def download(source_id: str, raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Fetch one corpus archive into the cache, returning its local path."""
    meta = SOURCES[source_id]
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / f'{source_id}{Path(meta["url"]).suffix or ".bin"}'
    if target.exists() and target.stat().st_size > 0 and not force:
        return target
    request = urllib.request.Request(meta['url'], headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    target.write_bytes(data)
    return target


def download_all(raw_dir: Path = RAW_DIR, force: bool = False) -> Dict[str, Path]:
    """Fetch every source and record sizes + SHA-256 in the cache manifest."""
    paths = {sid: download(sid, raw_dir, force) for sid in SOURCES}
    manifest = {
        sid: {
            'url': SOURCES[sid]['url'],
            'bytes': paths[sid].stat().st_size,
            'sha256': hashlib.sha256(paths[sid].read_bytes()).hexdigest(),
        }
        for sid in SOURCES
    }
    (raw_dir / MANIFEST).write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    return paths


# --- Message parsing ---


def _decode_part(part) -> str:
    try:
        payload = part.get_content()
    except Exception:  # malformed charset, unknown encoding
        raw = part.get_payload(decode=True) or b''
        payload = raw.decode('utf-8', errors='ignore')
    return payload if isinstance(payload, str) else ''


def _strip_html(text: str) -> str:
    text = re.sub(r'(?is)<(script|style).*?</\1>', ' ', text)
    text = re.sub(r'(?s)<[^>]+>', ' ', text)
    text = re.sub(r'&nbsp;?', ' ', text)
    text = re.sub(r'&amp;', '&', text)
    return text


def parse_message(raw: bytes) -> tuple[str, str]:
    """Extract (subject, text body) from a raw RFC 822 message."""
    msg = email.message_from_bytes(raw, policy=policy.default)
    subject = str(msg.get('Subject') or '').replace('\n', ' ').strip()
    chunks: List[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_maintype() != 'text':
                continue
            disposition = str(part.get('Content-Disposition') or '')
            if 'attachment' in disposition.lower():
                continue
            chunk = _decode_part(part)
            if part.get_content_subtype() == 'html' or '<html' in chunk.lower():
                chunk = _strip_html(chunk)
            chunks.append(chunk)
    else:
        chunk = _decode_part(msg)
        if msg.get_content_subtype() == 'html' or '<html' in chunk.lower():
            chunk = _strip_html(chunk)
        chunks.append(chunk)
    body = re.sub(r'\s+', ' ', ' '.join(c for c in chunks if c)).strip()
    return subject[:400], body[:BODY_LIMIT]


def _read_tar_bz2(path: Path, source_id: str) -> List[Email]:
    origin = SOURCES[source_id]['origin']
    label = SOURCES[source_id]['label']
    rows: List[Email] = []
    with bz2.open(path, 'rb') as stream, tarfile.open(fileobj=stream, mode='r|') as tar:
        for member in tar:
            if not member.isfile():
                continue
            handle = tar.extractfile(member)
            if handle is None:
                continue
            subject, body = parse_message(handle.read())
            rows.append(Email(source_id, origin, label, subject, body))
    return rows


def _read_nazario(path: Path, source_id: str) -> List[Email]:
    origin = SOURCES[source_id]['origin']
    label = SOURCES[source_id]['label']
    rows: List[Email] = []
    box = mailbox.mbox(str(path), create=False)
    try:
        for key in box.iterkeys():
            message = box.get_message(key)
            if message is None:
                continue
            subject, body = parse_message(message.as_bytes())
            rows.append(Email(source_id, origin, label, subject, body))
    finally:
        box.close()
    return rows


def _enron_label(value: str) -> str | None:
    token = (value or '').strip().casefold()
    if token in {'0', 'ham', 'false', 'no'}:
        return 'safe'
    if token in {'1', 'spam', 'true', 'yes'}:
        return 'spam'
    return None


def _read_enron_csv(path: Path, source_id: str) -> List[Email]:
    """Enron ships a ZIP with one CSV; columns are matched case-insensitively."""
    rows: List[Email] = []
    csv.field_size_limit(20_000_000)  # some Enron messages exceed the default 128 KB field cap
    with zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith('.csv'))
        with archive.open(name) as handle:
            reader = csv.DictReader(io.TextIOWrapper(handle, encoding='utf-8', errors='ignore'))
            fields = {f.casefold().strip(): f for f in (reader.fieldnames or [])}
            subject_key = fields.get('subject')
            body_key = fields.get('message') or fields.get('body')
            label_key = fields.get('spam/ham') or fields.get('label')
            if not (subject_key and body_key and label_key):
                raise ValueError(f'Enron CSV without expected columns: {reader.fieldnames}')
            for record in reader:
                label = _enron_label(record.get(label_key, ''))
                if label is None:
                    continue
                body = re.sub(r'\s+', ' ', record.get(body_key) or '').strip()
                rows.append(
                    Email(
                        source_id,
                        f'enron/{label}',
                        label,
                        (record.get(subject_key) or '').strip()[:400],
                        body[:BODY_LIMIT],
                    )
                )
    return rows


def load_source(source_id: str, raw_dir: Path = RAW_DIR) -> List[Email]:
    """Parse one cached archive into ``Email`` rows."""
    path = raw_dir / f'{source_id}{Path(SOURCES[source_id]["url"]).suffix or ".bin"}'
    kind = SOURCES[source_id]['kind']
    if kind == 'tar.bz2':
        return _read_tar_bz2(path, source_id)
    if kind == 'mbox':
        return _read_nazario(path, source_id)
    if kind == 'zip-csv':
        return _read_enron_csv(path, source_id)
    raise ValueError(f'Unsupported corpus kind: {kind}')


def load_corpus(raw_dir: Path = RAW_DIR, sources: List[str] | None = None) -> List[Email]:
    """Parse every requested source (defaults to all of them)."""
    ids = sources or list(SOURCES)
    rows: List[Email] = []
    for source_id in ids:
        rows.extend(load_source(source_id, raw_dir))
    return rows


def source_stats(rows: List[Email]) -> Dict[str, Dict[str, int]]:
    """Per-source message counts, useful as evidence in the report."""
    stats: Dict[str, Dict[str, int]] = {}
    for row in rows:
        bucket = stats.setdefault(row.source, {'total': 0})
        bucket['total'] += 1
        bucket[row.label] = bucket.get(row.label, 0) + 1
    return stats


def dump_csv(rows: List[Email], path: Path) -> None:
    """Persist a normalized corpus snapshot (uses ``Email.as_row``)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf8') as handle:
        writer = csv.DictWriter(handle, fieldnames=['subject', 'body', 'label'])
        writer.writeheader()
        for row in rows:
            writer.writerow(row.as_row())


def dump_json(rows: List[Email], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([asdict(r) for r in rows], ensure_ascii=False), encoding='utf8')
