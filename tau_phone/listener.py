"""Detect near-end speech in the incoming channel while a reply is pending."""

import asyncio
from collections import deque
import webrtcvad


class Listener:
    def __init__(self, path, rate):
        self.path = path
        self.rate = rate
        self.frame_size = 2 * rate // 50
        self.start = path.stat().st_size
        self.position = self.start
        self.vad = webrtcvad.Vad(2)
        self.recent = deque(maxlen=9)

    def poll(self):
        # The file grows in bursts. Process each 20 ms frame exactly once.
        with self.path.open("rb") as f:
            f.seek(self.position)
            buf = f.read(self.frame_size * 50)
        for offset in range(0, len(buf) - self.frame_size + 1, self.frame_size):
            frame = buf[offset : offset + self.frame_size]
            self.position += self.frame_size
            samples = memoryview(frame).cast("h")
            energy = sum(v * v for v in samples) / len(samples)
            if self.rate in (8000, 16000, 32000, 48000):
                voice = self.vad.is_speech(frame, self.rate)
            else:
                # Downsample the uncommon rates only for detection.
                raw = memoryview(bytearray(320)).cast("h")
                for i in range(160):
                    raw[i] = samples[i * len(samples) // 160]
                voice = self.vad.is_speech(bytes(raw), 8000)
            self.recent.append(voice and energy > 380**2)
            if sum(self.recent) >= 6:
                # Include up to 400 ms of original PCM to preserve word onsets.
                return max(self.start, self.position - 20 * self.frame_size)
        return None

    async def watch(self):
        while True:
            offset = self.poll()
            if offset is not None:
                return offset
            await asyncio.sleep(0.025)
