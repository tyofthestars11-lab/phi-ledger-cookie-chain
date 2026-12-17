"""Regression tests for byte-cap trimming and the DNA matcher.

Run:
    python test_caps_dna.py
"""

import array
import io
import os
import struct
import sys
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import relay

BYTE_CAP = 650000


def _mp3_frame_count(data):
    """Count complete MPEG Layer III frames; reject a partial frame."""
    mpeg1_l3 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
    mpeg2_l3 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
    rates = (44100, 48000, 32000)
    pos = count = 0
    while pos < len(data):
        if pos + 4 > len(data):
            raise AssertionError("partial MP3 header at %d" % pos)
        b0, b1, b2, _b3 = data[pos:pos + 4]
        if b0 != 0xFF or (b1 & 0xE0) != 0xE0 or ((b1 >> 1) & 3) != 1:
            raise AssertionError("bad MP3 frame at %d" % pos)
        version = (b1 >> 3) & 3
        br_idx, sr_idx = (b2 >> 4) & 15, (b2 >> 2) & 3
        if version == 1 or br_idx in (0, 15) or sr_idx == 3:
            raise AssertionError("bad MP3 frame at %d" % pos)
        if version == 3:
            kbps, rate, coeff = mpeg1_l3[br_idx], rates[sr_idx], 144
        else:
            shift = 1 if version == 2 else 2
            kbps, rate, coeff = mpeg2_l3[br_idx], rates[sr_idx] >> shift, 72
        size = coeff * kbps * 1000 // rate + ((b2 >> 1) & 1)
        if size < 4 or pos + size > len(data):
            raise AssertionError("partial MP3 frame at %d" % pos)
        pos += size
        count += 1
    return count


class ByteCapTests(unittest.TestCase):
    def test_wav_cap_trims_frames_and_header_matches(self):
        samples = array.array("h", [0]) * (25 * relay.SAMPLE_RATE)
        with mock.patch.object(
            relay, "sapi_pcm16", return_value=(samples, 25.0)
        ):
            audio, mime, _spoken, _seconds = relay.synth(
                "Long reply.", "wav", BYTE_CAP
            )
        self.assertEqual(mime, "audio/wav")
        frames = (BYTE_CAP - 44) // 2
        self.assertEqual(len(audio), BYTE_CAP)
        with wave.open(io.BytesIO(audio), "rb") as w:
            self.assertEqual(w.getnframes(), frames)
        self.assertEqual(struct.unpack("<I", audio[4:8])[0], len(audio) - 8)
        self.assertEqual(struct.unpack("<I", audio[40:44])[0], frames * 2)

    def test_mp3_cap_trims_frames_without_partial_frame(self):
        samples = array.array("h", [0]) * (200 * relay.SAMPLE_RATE)
        with mock.patch.object(
            relay, "sapi_pcm16", return_value=(samples, 200.0)
        ):
            audio, mime, _spoken, _seconds = relay.synth(
                "Long reply.", "mp3", BYTE_CAP
            )
        self.assertEqual(mime, "audio/mpeg")
        self.assertLessEqual(len(audio), BYTE_CAP)
        self.assertGreater(_mp3_frame_count(audio), 0)


class DnaMatcherTests(unittest.TestCase):
    def test_rejects_short_words_and_bare_token_pairs(self):
        for text in ("CAT", "CAT ACT", "DNA CAT"):
            with self.subTest(text=text):
                self.assertEqual(relay._find_dna_sequence(text), ([], ""))
                self.assertEqual(relay._phi_dna_context("decode " + text), "")

    def test_accepts_real_information_runs(self):
        self.assertEqual(
            relay._find_dna_sequence("ATGGCT")[1], "ATGGCT"
        )
        self.assertEqual(
            relay._find_dna_sequence("ATG GCT TGG")[1], "ATGGCTTGG"
        )
        self.assertEqual(
            relay._find_dna_sequence("DNA ATG GCT")[1], "ATGGCT"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
