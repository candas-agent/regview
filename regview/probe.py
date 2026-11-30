"""Readers: where register values come from.

- SwdReader: a real chip through a debug probe (pyOCD). Attaches without reset or halt.
- SnapshotReader: a JSON file saved earlier (or the demo file), optionally animated.

A reader only has to provide read_block(address, n_words) -> list of ints, or None on error.
"""

import json
import random
import time
from datetime import datetime

from . import stm32f1

SNAPSHOT_FORMAT = "regview-1"


def take_snapshot(reader):
    """Read every block of the read plan, then the DMA buffers they point to."""
    blocks = {addr: reader.read_block(addr, n) for addr, n in stm32f1.read_plan()}
    for addr, n in stm32f1.dma_buffer_plan(blocks):
        blocks[addr] = reader.read_block(addr, n)
    return blocks


def save_snapshot(path, blocks, meta):
    data = {
        "format": SNAPSHOT_FORMAT,
        "meta": {**meta, "saved": datetime.now().isoformat(timespec="seconds")},
        "blocks": {f"0x{addr:08X}": words for addr, words in blocks.items()},
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def load_snapshot(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != SNAPSHOT_FORMAT:
        raise ValueError(f"{path}: unknown snapshot format")
    blocks = {int(addr, 16): words for addr, words in data["blocks"].items()}
    return blocks, data.get("meta", {})


class SnapshotReader:
    """Replays a saved snapshot. With animate=True, a few live values move (demo only)."""

    def __init__(self, path, animate=False):
        self.blocks, self.meta = load_snapshot(path)
        self.animate = animate
        self.start = time.monotonic()

    def read_block(self, addr, n_words):
        for base, words in self.blocks.items():
            if words is not None and base <= addr and addr + 4 * n_words <= base + 4 * len(words):
                start = (addr - base) // 4
                result = list(words[start:start + n_words])
                if self.animate:
                    self._animate(addr, result)
                return result
        return None

    def _animate(self, addr, words):
        t = time.monotonic() - self.start
        if addr in stm32f1.TIMER_BASE.values() and len(words) > 11 and words[11]:
            words[9] = random.randrange(words[11])  # CNT somewhere in the period
        if addr == stm32f1.GPIO_BASE["A"]:
            # Buzzer on PA4 toggled at 2 kHz: sampled a few times per second, it looks random
            bit = random.getrandbits(1) << 4
            words[2] = (words[2] & ~(1 << 4)) | bit
            words[3] = (words[3] & ~(1 << 4)) | bit
        if addr == stm32f1.GPIO_BASE["B"]:
            # Spin the left Hall sensors (PB5..PB7) through the 6 valid states
            hall = [0b001, 0b011, 0b010, 0b110, 0b100, 0b101][int(t * 3) % 6]
            words[2] = (words[2] & ~(0b111 << 5)) | (hall << 5)
        if stm32f1.SRAM_START <= addr < stm32f1.SRAM_END:
            for i, w in enumerate(words):
                lo = max(0, min(4095, (w & 0xFFFF) + random.randint(-8, 8)))
                hi = max(0, min(4095, (w >> 16) + random.randint(-8, 8))) if w >> 16 else 0
                words[i] = lo | (hi << 16)

    def close(self):
        pass


class SwdReader:
    """Reads a running chip through SWD with pyOCD.

    connect_mode="attach": no reset, no halt. Generic "cortex_m" target: pyOCD does not
    run any family-specific init (which could touch the flash of a protected chip), and
    auto_unlock is off so pyOCD never mass-erases a protected chip.
    """

    def __init__(self, probe_id=None, frequency=1_000_000):
        self.probe_id = probe_id
        self.frequency = frequency
        self.session = None
        try:
            self.open()
        except Exception as e:  # keep the server up: each page refresh tries to connect again
            self.session = None
            print(f"No connection yet: {e}")

    def open(self):
        from pyocd.core.helpers import ConnectHelper

        self.session = ConnectHelper.session_with_chosen_probe(
            unique_id=self.probe_id,
            blocking=False,
            target_override="cortex_m",
            connect_mode="attach",
            frequency=self.frequency,
            options={"auto_unlock": False, "resume_on_disconnect": True},
        )
        if self.session is None:
            raise RuntimeError("No debug probe found (is the ST-Link plugged in?)")
        self.session.open()
        self.target = self.session.target

    def reconnect(self):
        """Opens a new session: after the probe was unplugged, or another board was connected."""
        try:
            self.close()
        except Exception:  # the old session is already broken, nothing to clean up
            pass
        self.session = None
        self.open()

    def read_block(self, addr, n_words):
        from pyocd.core.exceptions import TransferError

        try:
            return list(self.target.read_memory_block32(addr, n_words))
        except TransferError:
            return None

    def close(self):
        if self.session is not None:
            self.session.close()
