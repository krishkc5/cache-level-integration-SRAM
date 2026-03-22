from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class ReferenceAccessResult:
    hit: bool
    read_data: int
    dirty_writeback: bool


class DirectMappedCacheReference:
    """Functional reference for cache correctness and hit/miss accounting."""

    def __init__(self, config: Dict[str, int]) -> None:
        self.addr_width = int(config["ADDR_WIDTH"])
        self.data_width = int(config["DATA_WIDTH"])
        self.addr_mask = (1 << self.addr_width) - 1
        self.data_mask = (1 << self.data_width) - 1
        self.cache_lines = int(config["CACHE_NUM_LINES"])
        self.index_mask = self.cache_lines - 1
        self.index_bits = int(config["CACHE_INDEX_BITS"])

        self.tags: List[int] = [0 for _ in range(self.cache_lines)]
        self.data: List[int] = [0 for _ in range(self.cache_lines)]
        self.valid: List[bool] = [False for _ in range(self.cache_lines)]
        self.dirty: List[bool] = [False for _ in range(self.cache_lines)]
        self.memory: List[int] = [
            self._default_memory_value(addr) for addr in range(1 << self.addr_width)
        ]

        self.counters = {
            "total_accesses": 0,
            "total_reads": 0,
            "total_writes": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "read_hits": 0,
            "write_hits": 0,
            "read_misses": 0,
            "write_misses": 0,
        }

    def _default_memory_value(self, addr: int) -> int:
        return (addr & self.data_mask) ^ self.data_mask

    def _index(self, addr: int) -> int:
        return addr & self.index_mask

    def _tag(self, addr: int) -> int:
        return addr >> self.index_bits

    def _compose_addr(self, tag: int, index: int) -> int:
        return ((tag << self.index_bits) | index) & self.addr_mask

    def access(self, write: bool, addr: int, data: int = 0) -> ReferenceAccessResult:
        addr &= self.addr_mask
        data &= self.data_mask
        index = self._index(addr)
        tag = self._tag(addr)

        self.counters["total_accesses"] += 1
        if write:
            self.counters["total_writes"] += 1
        else:
            self.counters["total_reads"] += 1

        hit = self.valid[index] and self.tags[index] == tag
        dirty_writeback = self.valid[index] and self.dirty[index] and not hit

        if hit:
            self.counters["cache_hits"] += 1
            if write:
                self.counters["write_hits"] += 1
                self.data[index] = data
                self.dirty[index] = True
                return ReferenceAccessResult(hit=True, read_data=data, dirty_writeback=False)

            self.counters["read_hits"] += 1
            return ReferenceAccessResult(hit=True, read_data=self.data[index], dirty_writeback=False)

        self.counters["cache_misses"] += 1
        if write:
            self.counters["write_misses"] += 1
        else:
            self.counters["read_misses"] += 1

        if dirty_writeback:
            evicted_addr = self._compose_addr(self.tags[index], index)
            self.memory[evicted_addr] = self.data[index]

        self.tags[index] = tag
        self.valid[index] = True

        if write:
            self.data[index] = data
            self.dirty[index] = True
            return ReferenceAccessResult(hit=False, read_data=data, dirty_writeback=dirty_writeback)

        self.data[index] = self.memory[addr]
        self.dirty[index] = False
        return ReferenceAccessResult(hit=False, read_data=self.data[index], dirty_writeback=dirty_writeback)
