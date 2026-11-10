class MaxHeap:
    """Max-Heap estable para tareas (prioridad, secuencia, elemento)."""
    def __init__(self): self._data, self._seq = [], 0
    def __len__(self): return len(self._data)
    def is_empty(self): return not self._data
    def _greater(self, a, b): return (a[0], -a[1]) > (b[0], -b[1])
    def insert(self, priority, item):
        self._seq += 1; self._data.append((priority, self._seq, item)); i=len(self._data)-1
        while i:
            p=(i-1)//2
            if not self._greater(self._data[i], self._data[p]): break
            self._data[i],self._data[p]=self._data[p],self._data[i]; i=p
    def peek(self): return self._data[0][2] if self._data else None
    def extract_max(self):
        if not self._data: return None
        top=self._data[0][2]; last=self._data.pop()
        if self._data:
            self._data[0]=last; i=0; n=len(self._data)
            while True:
                l=2*i+1; r=l+1; m=i
                if l<n and self._greater(self._data[l],self._data[m]): m=l
                if r<n and self._greater(self._data[r],self._data[m]): m=r
                if m==i: break
                self._data[i],self._data[m]=self._data[m],self._data[i]; i=m
        return top
