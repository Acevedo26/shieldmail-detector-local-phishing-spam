"""Parser de archivos .eml para extraer metadatos y cuerpo del correo."""

from email import policy
from email.parser import BytesParser
from email.message import EmailMessage
from pathlib import Path
from html import unescape
import re
import logging
from typing import Dict

log = logging.getLogger(__name__)


def parse_eml(path: str) -> Dict[str, str]:
    """
    Parsea un archivo .eml y extrae remitente, asunto, cuerpo y fecha.

    Args:
        path: Ruta al archivo .eml.

    Returns:
        Diccionario con claves: sender, subject, body, received_at.
    """
    msg: EmailMessage = BytesParser(policy=policy.default).parsebytes(Path(path).read_bytes())
    parts = []

    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == 'attachment':
                continue
            if part.get_content_type() in ('text/plain', 'text/html'):
                try:
                    parts.append(part.get_content())
                except Exception as e:
                    log.warning('Failed to decode part in %s: %s', path, e)
    elif msg.get_content_type() in ('text/plain', 'text/html'):
        try:
            parts.append(msg.get_content())
        except Exception as e:
            log.warning('Failed to decode message in %s: %s', path, e)

    body = '\n'.join(str(p) for p in parts)
    body = re.sub(r'<[^>]+>', ' ', unescape(body))

    return {
        'sender': str(msg.get('From', '')),
        'subject': str(msg.get('Subject', '')),
        'body': body,
        'received_at': str(msg.get('Date', '')),
    }