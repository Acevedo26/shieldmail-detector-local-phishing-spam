class _Node:
    def __init__(self):
        self.children = {}
        self.terminal = False

class Trie:
    """Trie para búsqueda exacta de patrones normalizados."""
    def __init__(self):
        self.root = _Node()

    def insert(self, word):
        word = word.casefold().strip()
        if not word: return
        node = self.root
        for char in word:
            node = node.children.setdefault(char, _Node())
        node.terminal = True

    def search(self, word):
        node = self.root
        for char in word.casefold().strip():
            if char not in node.children: return False
            node = node.children[char]
        return node.terminal

    def starts_with(self, prefix):
        node = self.root
        for char in prefix.casefold().strip():
            if char not in node.children: return False
            node = node.children[char]
        return True

    def delete(self, word):
        word = word.casefold().strip()
        def remove(node, index):
            if index == len(word):
                if not node.terminal: return False, False
                node.terminal = False
                return True, not node.children
            char = word[index]
            child = node.children.get(char)
            if child is None: return False, False
            deleted, prune = remove(child, index + 1)
            if prune: del node.children[char]
            return deleted, not node.terminal and not node.children
        deleted, _ = remove(self.root, 0)
        return deleted
