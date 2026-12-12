"""Max-Heap estable (priority queue) para priorización de tareas."""

from __future__ import annotations
from typing import Any, Generic, List, Optional, Tuple, TypeVar

T = TypeVar('T')
HeapEntry = Tuple[int, int, T]  # (priority, sequence, item)


class MaxHeap(Generic[T]):
    """
    Max-Heap estable para tareas.

    La estabilidad se logra mediante un contador de secuencia monotonícamente
    creciente: en empate de prioridad, el elemento insertado primero sale primero (FIFO).
    """

    __slots__ = ('_data', '_seq')

    def __init__(self) -> None:
        self._data: List[HeapEntry] = []
        self._seq: int = 0

    def __len__(self) -> int:
        return len(self._data)

    def is_empty(self) -> bool:
        return not self._data

    def _greater(self, a: HeapEntry, b: HeapEntry) -> bool:
        # Mayor prioridad gana; en empate, menor secuencia (más antiguo) gana
        return (a[0], -a[1]) > (b[0], -b[1])

    def insert(self, priority: int, item: T) -> None:
        """Inserta un elemento con la prioridad dada."""
        self._seq += 1
        self._data.append((priority, self._seq, item))
        i = len(self._data) - 1
        while i:
            p = (i - 1) // 2
            if not self._greater(self._data[i], self._data[p]):
                break
            self._data[i], self._data[p] = self._data[p], self._data[i]
            i = p

    def peek(self) -> Optional[T]:
        """Retorna el elemento de mayor prioridad sin eliminarlo."""
        return self._data[0][2] if self._data else None

    def extract_max(self) -> Optional[T]:
        """Extrae y retorna el elemento de mayor prioridad."""
        if not self._data:
            return None
        top = self._data[0][2]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            i = 0
            n = len(self._data)
            while True:
                l = 2 * i + 1
                r = l + 1
                m = i
                if l < n and self._greater(self._data[l], self._data[m]):
                    m = l
                if r < n and self._greater(self._data[r], self._data[m]):
                    m = r
                if m == i:
                    break
                self._data[i], self._data[m] = self._data[m], self._data[i]
                i = m
        return top