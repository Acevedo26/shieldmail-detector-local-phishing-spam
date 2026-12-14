"""Normalization, deduplication and grouped splits for real corpora.

The synthetic dataset could be split at random because every row came from the
same generator. Real corpora cannot: the same message appears many times, and
the same template reappears across sources. Splitting at random would leak the
test set into training, which is exactly the defect that produced the previous
1.00 accuracy. Everything here therefore works on *groups*:

* ``normalize`` strips the parts that vary between copies of one message
  (numbers, URLs, addresses, casing, whitespace).
* ``template_key`` collapses a whole family of copies into one identifier.
* ``split_by_group`` keeps every group on one side of the split.
"""

from __future__ import annotations

import hashlib
import random
import re
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple

from evaluation.corpora import Email

URL_RE = re.compile(r'https?://\S+|www\.\S+')
MAIL_RE = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
NUMBER_RE = re.compile(r'\d+')
NON_TEXT_RE = re.compile(r'[^a-záéíóúñ ]+')
SPACE_RE = re.compile(r'\s+')

TEMPLATE_BODY_CHARS = 600
MIN_BODY_CHARS = 40


def normalize(text: str) -> str:
    """Lowercase and mask the volatile parts of a message."""
    value = (text or '').casefold()
    value = URL_RE.sub(' url ', value)
    value = MAIL_RE.sub(' email ', value)
    value = NUMBER_RE.sub(' n ', value)
    value = NON_TEXT_RE.sub(' ', value)
    return SPACE_RE.sub(' ', value).strip()


def exact_key(text: str) -> str:
    """SHA-1 of the raw text, used for exact duplicate detection.

    Raw on purpose: masking numbers and URLs is what turns two distinct
    messages into the same *template*, which is a different (looser) level.
    """
    return hashlib.sha1((text or '').encode('utf8')).hexdigest()


def template_key(row: Email) -> str:
    """Group identifier: normalized subject plus the head of the normalized body."""
    payload = f'{normalize(row.subject)}|{normalize(row.body)[:TEMPLATE_BODY_CHARS]}'
    return hashlib.sha1(payload.encode('utf8')).hexdigest()


def deduplicate(rows: Sequence[Email], min_body_chars: int = MIN_BODY_CHARS) -> Tuple[List[Email], Dict[str, int]]:
    """Drop empty messages, exact duplicates and template duplicates.

    Order is preserved: the first message of a group wins, so earlier sources
    keep their representative. Returns the kept rows and removal counters.
    """
    stats = Counter()
    kept: List[Email] = []
    seen_exact: set[str] = set()
    seen_template: set[str] = set()
    for row in rows:
        if len(normalize(row.body)) < min_body_chars:
            stats['too_short'] += 1
            continue
        exact = exact_key(f'{row.subject}\n{row.body}')
        if exact in seen_exact:
            stats['exact_duplicate'] += 1
            continue
        seen_exact.add(exact)
        key = template_key(row)
        if key in seen_template:
            stats['template_duplicate'] += 1
            continue
        seen_template.add(key)
        kept.append(row)
    stats['kept'] = len(kept)
    return kept, dict(stats)


def cap_per_class(
    rows: Sequence[Email],
    max_per_class: int | None,
    seed: int = 42,
) -> List[Email]:
    """Deterministically cap each class, spreading the sample across origins."""
    if not max_per_class:
        return list(rows)
    rng = random.Random(seed)
    by_class: Dict[str, Dict[str, List[Email]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_class[row.label][row.origin].append(row)

    selected: List[Email] = []
    for label in sorted(by_class):
        buckets = []
        for origin in sorted(by_class[label]):
            bucket = list(by_class[label][origin])
            rng.shuffle(bucket)
            buckets.append(bucket)
        picked: List[Email] = []
        while len(picked) < max_per_class and any(buckets):
            for bucket in buckets:
                if bucket and len(picked) < max_per_class:
                    picked.append(bucket.pop())
        selected.extend(picked)
    return selected


def split_by_group(
    rows: Sequence[Email],
    test_ratio: float = 0.25,
    seed: int = 42,
) -> Tuple[List[Email], List[Email]]:
    """Stratified split that keeps each template group whole."""
    rng = random.Random(seed)
    by_class: Dict[str, List[Email]] = defaultdict(list)
    for row in rows:
        by_class[row.label].append(row)

    train: List[Email] = []
    test: List[Email] = []
    for label in sorted(by_class):
        groups: Dict[str, List[Email]] = defaultdict(list)
        for row in by_class[label]:
            groups[template_key(row)].append(row)
        keys = sorted(groups)
        rng.shuffle(keys)
        target = int(round(len(by_class[label]) * test_ratio))
        class_test: List[Email] = []
        class_train: List[Email] = []
        for key in keys:
            if len(class_test) < target:
                class_test.extend(groups[key])
            else:
                class_train.extend(groups[key])
        # A class whose groups all landed in test would be untrainable.
        if not class_train and class_test:
            class_train = class_test[: len(class_test) // 2]
            class_test = class_test[len(class_test) // 2 :]
        train.extend(class_train)
        test.extend(class_test)
    return train, test


def dirichlet_shards(
    rows: Sequence[Email],
    num_clients: int = 3,
    alpha: float = 0.5,
    seed: int = 42,
) -> List[List[Email]]:
    """Split rows into label-skewed shards using a Dirichlet(alpha) draw per class."""
    rng = random.Random(seed)
    shards: List[List[Email]] = [[] for _ in range(num_clients)]
    by_class: Dict[str, List[Email]] = defaultdict(list)
    for row in rows:
        by_class[row.label].append(row)

    for label in sorted(by_class):
        items = list(by_class[label])
        rng.shuffle(items)
        weights = [rng.gammavariate(alpha, 1.0) for _ in range(num_clients)]
        total = sum(weights) or 1.0
        weights = [w / total for w in weights]
        cursor = 0
        for index, weight in enumerate(weights):
            take = int(round(len(items) * weight)) if index < num_clients - 1 else len(items) - cursor
            take = max(0, min(take, len(items) - cursor))
            shards[index].extend(items[cursor : cursor + take])
            cursor += take
        if cursor < len(items):
            shards[-1].extend(items[cursor:])

    # A client with zero rows cannot train at all; borrow one sample from the largest shard.
    for index, shard in enumerate(shards):
        if not shard:
            donor = max(range(num_clients), key=lambda i: len(shards[i]))
            if len(shards[donor]) > 1:
                shard.append(shards[donor].pop())
    return shards


def class_counts(rows: Iterable[Email]) -> Dict[str, int]:
    return dict(sorted(Counter(row.label for row in rows).items()))


def origin_counts(rows: Iterable[Email]) -> Dict[str, int]:
    return dict(sorted(Counter(row.origin for row in rows).items()))
