# Critical Fixes — Feature Document

## Objective
Fix P0/P1 critical bugs and technical debt identified in code review, plus P2/P3 improvements.

## Branch
`fix/critical-bugs`

## Delivery Strategy
`ask-on-risk`

## Test Runner
`py -3 -m unittest discover -s tests -v`

## Specs

### S1: Batch unpacking bug fix (P0)
**Requirement**: Fix `main_window.py` batch analysis where `heap.extract_max()` return value is incorrectly unpacked.
**Acceptance**: Batch processing works without exception; new test `test_15_heap_extract_max_returns_item_tuple` passes.

### S2: Email parser error handling (P0)
**Requirement**: Replace bare `except Exception: pass` in `email_parser.py` with logging and graceful degradation.
**Acceptance**: Corrupted/invalid .eml files produce logged warning and partial parse instead of silent data loss.

### S3: Remove dead `vectorize()` function (P1)
**Requirement**: Delete unused `vectorize()` from `classifier.py`.
**Acceptance**: Codebase has no reference to `vectorize`; all tests pass.

### S4: Fix double-train in `initialize()` (P1)
**Requirement**: Prevent redundant `train()` call when `model.json` exists but `metrics.json` doesn't.
**Acceptance**: Single train call per startup; `--self-check` works.

### S5: Pattern soft-delete via `active` flag (P1)
**Requirement**: Change `delete_pattern()` to `UPDATE threat_patterns SET active=0` instead of `DELETE`.
**Acceptance**: Patterns can be deactivated/reactivated; history preserved; UI updated.

### S6: Trie caching in DetectionService (P2)
**Requirement**: Cache Trie in DetectionService to avoid O(N) reconstruction per analysis.
**Acceptance**: Trie rebuilt only when pattern count changes; all tests pass.

### S7: Type hints and docstrings in core modules (P3)
**Requirement**: Add type hints and docstrings to preprocessing, heuristic_engine, email_parser, trie, max_heap, repository, classifier, train_model, detection_service, main.
**Acceptance**: All core modules have type hints and docstrings; tests pass.

### S8: Remove empty `__init__.py` files (P1 cleanup)
**Requirement**: Delete empty `__init__.py` in `data/`, `docs/`, `models/`.
**Acceptance**: Files removed; no import breaks.

## Tasks

| ID | Specs | Route | Commit |
|----|-------|-------|--------|
| T1 | S1 | inline | fix(batch): correct MaxHeap unpacking in batch analysis + test |
| T2 | S2 | inline | fix(parser): add logging and graceful degradation for .eml parse errors |
| T3 | S3 | inline | refactor(classifier): remove dead vectorize() function |
| T4 | S4 | inline | fix(main): prevent double-train when metrics missing but model exists |
| T5 | S5 | inline | fix(patterns): soft-delete via active flag instead of hard DELETE |
| T6 | S6 | inline | perf(service): cache Trie in DetectionService |
| T7 | S7 | inline | docs(types): add type hints and docstrings to core modules |
| T8 | S8 | inline | cleanup: remove empty __init__.py in data/docs/models |

## Log
L1: User requested P0/P1 fixes implementation per code review analysis.
L2: P0/P1 fixes completed (T1-T5, T8). All 16 tests pass.
L3: P2/P3 improvements implemented (T6-T7). Type hints, docstrings, Trie caching added.
L4: Self-check and full test suite pass.