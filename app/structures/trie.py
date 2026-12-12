"""Trie (árbol de prefijos) para búsqueda exacta de patrones normalizados."""

from __future__ import annotations
from typing import Dict, Optional


class _Node:
    """Nodo interno del Trie."""

    __slots__ = ('children', 'terminal')

    def __init__(self) -> None:
        self.children: Dict[str, _Node] = {}
        self.terminal: bool = False


class Trie:
    """Trie para búsqueda exacta de patrones normalizados (case-insensitive)."""

    def __init__(self) -> None:
        self.root = _Node()

    def insert(self, word: str) -> None:
        """Inserta una palabra en el Trie (normalizada a minúsculas)."""
        word = word.casefold().strip()
        if not word:
            return
        node = self.root
        for char in word:
            node = node.children.setdefault(char, _Node())
        node.terminal = True

    def search(self, word: str) -> bool:
        """Busca una palabra exacta en el Trie (case-insensitive)."""
        node = self.root
        for char in word.casefold().strip():
            if char not in node.children:
                return False
            node = node.children[char]
        return node.terminal

    def starts_with(self, prefix: str) -> bool:
        """Verifica si existe alguna palabra con el prefijo dado."""
        node = self.root
        for char in prefix.casefold().strip():
            if char not in node.children:
                return False
            node = node.children[char]
        return True

    def delete(self, word: str) -> bool:
        """
        Elimina una palabra del Trie.

        Returns:
            True si la palabra existía y fue eliminada, False en caso contrario.
        """
        word = word.casefold().strip()

        def remove(node: _Node, index: int) -> tuple[bool, bool]:
            if index == len(word):
                if not node.terminal:
                    return False, False
                node.terminal = False
                return True, not node.children
            char = word[index]
            child = node.children.get(char)
            if child is None:
                return False, False
            deleted, prune = remove(child, index + 1)
            if prune:
                del node.children[char]
            return deleted, not node.terminal and not node.children

        deleted, _ = remove(self.root, 0)
        return deleted