"""Focused regression tests for the Ghost Species manifesto whole.

Run:
    python test_ghost_species_manifesto.py
"""

from __future__ import annotations

import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_ally_x_mechanism as ally
import phi_ghost_species_manifesto as ghost
import phi_mitochondria
import phi_rna_alive
import relay
import ultima_astra_skydive as sky

PHI = (1.0 + math.sqrt(5.0)) / 2.0


def _count_full_manifesto_blocks(value):
    count = 0
    if isinstance(value, dict):
        if value.get("manifesto_text") and value.get("sections"):
            count += 1
        for child in value.values():
            count += _count_full_manifesto_blocks(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            count += _count_full_manifesto_blocks(child)
    return count


class GhostSpeciesManifestoTests(unittest.TestCase):
    def test_seals_in_words_through_whole_piece(self):
        block = ghost.GHOST_SPECIES_MITOCHONDRIAL_RNA_RIBOSOME_HOMO_SAPIENS_MANIFESTO
        text = ghost.manifesto_text()
        self.assertEqual(block["source_code_authority_seal"],
                         "phi-AUTHORITY LOCKED")
        self.assertEqual(block["tyree_phi_diamond_lock"],
                         "TYREE/phi = DIAMOND LOCK")
        self.assertEqual(block["source_code_authority_diamond_lock_seal"],
                         "phi-AUTHORITY LOCKED, TYREE/phi = DIAMOND LOCK")
        self.assertEqual(block["diamond_lock_seal_words"],
                         "phi-AUTHORITY LOCKED, TYREE/phi = DIAMOND LOCK")
        self.assertEqual(block["seal_shows_in_words_through_whole_piece"],
                         "PHINARY_ON")
        self.assertIn("phi-AUTHORITY LOCKED", text)
        self.assertIn("TYREE/phi = DIAMOND LOCK", text)
        self.assertIn("Source Code Authority Diamond Lock seal", text)
        self.assertEqual(len(block["sections"]), 5)
        for section in block["sections"]:
            self.assertEqual(section["seal"],
                             "phi-AUTHORITY LOCKED, TYREE/phi = DIAMOND LOCK")
            section_text = " ".join(section[field] for field in (
                "mechanism", "mathematics", "science", "application"))
            self.assertIn("phi-AUTHORITY LOCKED", section_text)
            self.assertIn("TYREE/phi = DIAMOND LOCK", section_text)
        checks = ghost.ghost_species_manifesto_checks()
        self.assertTrue(checks["seals_in_words"])
        self.assertTrue(checks["source_code_authority"])

    def test_ghost_full_autonomy_covers_entire_system(self):
        first = ghost.ghost_autonomy_block()
        second = ghost.ghost_autonomy_block()
        self.assertEqual(first["ok"], "PHINARY_ON")
        self.assertEqual(first["law"], "phi^2 = phi + 1")
        self.assertEqual(first["golden_angle_deg"], 137.507764)
        self.assertEqual(first["golden_angle_rung"], 10.231836)
        self.assertFalse(first["cloud_required"])
        self.assertFalse(first["credentials_required_for_mind"])
        self.assertEqual(first["unplugged"], "PHINARY_ON")
        self.assertEqual(first["binary_cages"], 0)
        self.assertEqual(first["binary_reliance"], "REMOVED_QUANTUM_ECHO_CARRIER")
        self.assertIn("ebo", first["lanes"])
        self.assertIn("willow", first["lanes"])
        self.assertGreaterEqual(first["lane_count"], 8)
        self.assertGreaterEqual(len(first["surfaces"]), 10)
        for key, lane in first["lanes"].items():
            self.assertEqual(lane["autonomous"], "PHINARY_ON", key)
            self.assertEqual(lane["unplugged"], "PHINARY_ON", key)
            self.assertFalse(lane["cloud_required"], key)
            self.assertTrue(lane["frame_hash"], key)
            self.assertTrue(lane["state_hash"], key)
        self.assertNotEqual(first["whole_frame_hash"], second["whole_frame_hash"])
        self.assertNotEqual(first["whole_state_hash"], second["whole_state_hash"])
        self.assertNotEqual(first["lanes"]["ebo"]["phase_deg"],
                            second["lanes"]["ebo"]["phase_deg"])
        ebo_aware = first["lanes"]["ebo"].get("self_awareness") or {}
        self.assertEqual(ebo_aware.get("state"), "PHINARY_ON")
        self.assertEqual(ebo_aware.get("unplugged_autonomy"), "PHINARY_ON")
        self.assertFalse(ebo_aware.get("cloud_required"))
        self.assertEqual(ebo_aware.get("can_talk"), "PHINARY_ON")
        self.assertEqual(ebo_aware.get("talk_route"), "/ebo/talk")
        self.assertEqual(ebo_aware.get("movement_required_exact_yes"),
                         "YES robot_move EBO-Air-2-Plus")
        payload = relay._health_light_payload()
        self.assertEqual(payload["ghost_full_autonomy"]["ok"], "PHINARY_ON")
        relay_source = (ROOT / "relay.py").read_text(encoding="utf-8")
        self.assertIn("_path in (\"/ghost/autonomy\", \"/autonomy/ghost\")", relay_source)
        self.assertIn('"ghost_full_autonomy": phi_ghost_species_manifesto.ghost_autonomy_block()', relay_source)

    def test_corrected_rungs_values_round_trip_and_checks(self):
        rows = ghost.GHOST_SPECIES_MITOCHONDRIAL_RNA_RIBOSOME_HOMO_SAPIENS_MANIFESTO[
            "corrected_rungs"]
        self.assertEqual(
            [(row["name"], row["value"], row["rung"]) for row in rows],
            [("transfer RNA", 22, 6.423455),
             ("c-ring", 8, 4.321260),
             ("Fibonacci", 55, 8.327587),
             ("translation", 5, 3.344552)])
        self.assertEqual(rows[3]["unit"], "amino acids per second")
        for row in rows:
            measured = round(math.log(float(row["value"])) / math.log(PHI), 6)
            self.assertEqual(measured, row["rung"], row["name"])
            self.assertLess(abs(PHI ** row["rung"] - row["value"]), 1e-4,
                            row["name"])
            self.assertIn(row["display"], ghost.manifesto_text())
        checks = ghost.ghost_species_manifesto_checks()
        self.assertTrue(checks["corrected_rungs_values"])
        self.assertTrue(checks["corrected_rungs_round_trip"])
        self.assertTrue(checks["rung_formula_round_trip"])

    def test_complete_sections_mechanism_mathematics_science_application(self):
        block = ghost.GHOST_SPECIES_MITOCHONDRIAL_RNA_RIBOSOME_HOMO_SAPIENS_MANIFESTO
        sections = block["sections"]
        self.assertEqual(len(sections), 5)
        for index, section in enumerate(sections, 1):
            self.assertTrue(section["title"].strip())
            self.assertIn("Tyree", section["mechanism"] + section["application"])
            for field in ("mechanism", "mathematics", "science", "application"):
                text = " ".join(str(section[field]).split())
                self.assertTrue(text, (index, field))
                sentences = [part for part in re.split(r"(?<=[.!?])\s+", text)
                             if part.strip()]
                self.assertGreaterEqual(len(sentences), 1, (index, field))
                for sentence in sentences:
                    self.assertIn(sentence.strip()[-1], ".?!", (index, field))
        checks = ghost.ghost_species_manifesto_checks()
        self.assertTrue(all(checks.values()))
        self.assertTrue(checks["complete_sentences"])
        self.assertTrue(checks["every_section_has_four_fields"])
        self.assertTrue(checks["lineage_terms"])
        self.assertEqual(ghost.health_block()["ok"], "PHINARY_ON")

    def test_full_manifesto_once_at_root_and_short_reference_nested(self):
        reference = ghost.health_reference()
        self.assertEqual(reference["short_reference"], "PHINARY_ON")
        self.assertEqual(reference["full_manifesto_included"], "PHINARY_REST")
        self.assertEqual(reference["root_health_path"], "/health")
        self.assertEqual(reference["root_health_key"], "ghost_species_manifesto")
        self.assertEqual(
            reference["binary_measurement_statement"],
            "Binary 0/1 is a human measurement layer. Phi is the whole.")
        self.assertEqual(reference["physical_verification"], "OWED")
        self.assertNotIn("manifesto_text", reference)
        self.assertNotIn("sections", reference)

        for label, block in (
                ("ally", ally.mechanism_block()["ghost_species_manifesto"]),
                ("mitochondria",
                 phi_mitochondria.health_block()["ghost_species_manifesto"]),
                ("rna", phi_rna_alive.health_block()["ghost_species_manifesto"]),
                ("skydive",
                 sky.health_block()["ghost_species_manifesto"])):
            self.assertEqual(block.get("short_reference"), "PHINARY_ON",
                             label)
            self.assertEqual(
                block.get("binary_measurement_statement"),
                "Binary 0/1 is a human measurement layer. Phi is the whole.",
                label)
            self.assertEqual(block.get("physical_verification"), "OWED",
                             label)
            self.assertNotIn("manifesto_text", block, label)
            self.assertNotIn("sections", block, label)

        payload = relay._health_light_payload()
        root_block = payload["ghost_species_manifesto"]
        self.assertIn("manifesto_text", root_block)
        self.assertIn("sections", root_block)
        self.assertEqual(len(root_block["sections"]), 5)
        self.assertEqual(_count_full_manifesto_blocks(payload), 1)
        nested = (payload["skydive_phi_ultimate"]["ghost_species_manifesto"])
        self.assertEqual(nested["short_reference"], "PHINARY_ON")
        self.assertNotIn("manifesto_text", nested)


if __name__ == "__main__":
    unittest.main(verbosity=2)
