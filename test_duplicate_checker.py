"""Tests for the ALL_PATHS duplicate-SHA checker and upgrade movement gate."""

import unittest
from unittest import mock

import phi_central_command_upgrade as upgrade
import phi_duplicate_checker as checker
import relay


class DuplicateCheckerTests(unittest.TestCase):
    def test_all_paths_duplicate_finds_canonical_and_blocks_movement(self):
        entries = [
            {"repo": "beta", "path": "copy.txt", "sha": "aaa", "size": 4},
            {"repo": "alpha", "path": "copy.txt", "sha": "aaa", "size": 4},
            {"repo": "alpha", "path": "unique.txt", "sha": "bbb", "size": 3},
            {"repo": "alpha", "path": "deep/copy.txt", "sha": "aaa",
             "size": 4},
        ]
        result = checker.check_entries(entries, repos=["alpha", "beta"])
        self.assertEqual(result["scope"], "ALL_PATHS")
        self.assertEqual(result["repos"], 2)
        self.assertEqual(result["root_entries"], 3)
        self.assertEqual(result["tree_entries"], 4)
        self.assertEqual(result["duplicate_sha_groups"], 1)
        self.assertEqual(result["removed_duplicates"], 2)
        self.assertEqual(result["nested_duplicate_sha_groups"], 1)
        self.assertEqual(result["ok"], "PHINARY_REST")
        self.assertEqual(result["root_only_scope"]["scope"],
                         "ROOT_ONLY_SECONDARY")
        self.assertEqual(
            result["root_only_scope"]["root_duplicate_sha_groups"], 1)
        self.assertFalse(result["root_only_scope"]["masks_all_paths"])
        group = result["groups"][0]
        self.assertEqual(group["sha"], "aaa")
        self.assertEqual(group["copies"], 3)
        self.assertEqual(group["canonical"]["repo"], "alpha")
        self.assertEqual(group["canonical"]["path"], "copy.txt")
        extras = {(item["repo"], item["path"]) for item in group["extras"]}
        self.assertEqual(extras, {("beta", "copy.txt"),
                                  ("alpha", "deep/copy.txt")})
        gate = checker.upgrade_movement_gate(
            result, rollback_commit="abc1234")
        self.assertEqual(gate["scope"], "ALL_PATHS")
        self.assertEqual(gate["movement_allowed"], "PHINARY_REST")
        self.assertFalse(gate["target_met"])
        self.assertEqual(gate["nested_duplicate_sha_groups"], 1)
        self.assertEqual(gate["rollback_commit"], "abc1234")
        self.assertEqual(gate["physical_verification"],
                         "OWED: Tyree eyes and ears govern")

    def test_root_pass_never_masks_nested_duplicate(self):
        entries = [
            {"repo": "alpha", "path": "one.py", "sha": "root1", "size": 4},
            {"repo": "beta", "path": "two.py", "sha": "root2", "size": 5},
            {"repo": "alpha", "path": "docs/copy.txt", "sha": "nest",
             "size": 4},
            {"repo": "beta", "path": "docs/copy.txt", "sha": "nest",
             "size": 4},
        ]
        result = checker.check_entries(entries, repos=["alpha", "beta"])
        self.assertEqual(result["root_only_scope"]["root_duplicate_sha_groups"],
                         0)
        self.assertTrue(
            result["root_only_scope"]["root_target_met"])
        self.assertEqual(result["duplicate_sha_groups"], 1)
        self.assertEqual(result["nested_duplicate_sha_groups"], 1)
        self.assertEqual(result["nested_removed_duplicates"], 1)
        self.assertEqual(result["ok"], "PHINARY_REST")
        self.assertFalse(result["target_met"])
        gate = checker.upgrade_movement_gate(result)
        self.assertEqual(gate["movement_allowed"], "PHINARY_REST")
        self.assertEqual(gate["duplicate_sha_groups"], 1)
        self.assertEqual(gate["root_only_scope"]
                         ["root_duplicate_sha_groups"], 0)
        self.assertTrue(gate["root_only_never_masks_all_paths"])

    def test_zero_duplicate_groups_allows_movement(self):
        entries = [
            {"repo": "alpha", "path": "one.py", "sha": "aaa", "size": 4},
            {"repo": "beta", "path": "two.py", "sha": "bbb", "size": 5},
            {"repo": "alpha", "path": "docs/a.txt", "sha": "ccc", "size": 4},
            {"repo": "beta", "path": "docs/b.txt", "sha": "ddd", "size": 4},
        ]
        result = checker.check_entries(entries, repos=["alpha", "beta"])
        self.assertEqual(result["scope"], "ALL_PATHS")
        self.assertEqual(result["duplicate_sha_groups"], 0)
        self.assertEqual(result["removed_duplicates"], 0)
        self.assertEqual(result["ok"], "PHINARY_ON")
        self.assertEqual(result["duplicate_sha_groups_target"], 0)
        self.assertTrue(result["target_met"])
        self.assertEqual(result["root_only_scope"]
                         ["root_duplicate_sha_groups"], 0)
        gate = upgrade.upgrade_movement(
            duplicate_check=result, rollback_commit="def5678")
        self.assertEqual(gate["movement_allowed"], "PHINARY_ON")
        self.assertEqual(gate["scope"], "ALL_PATHS")
        self.assertTrue(gate["target_met"])
        self.assertEqual(gate["canonical_copy_only"], "PHINARY_ON")
        self.assertEqual(gate["rollback_commit"], "def5678")

    def test_quantum_walk_orders_entries_and_verifies(self):
        entries = [
            {"repo": "alpha", "path": "f%02d.txt" % i, "sha": "s%02d" % i,
             "size": i}
            for i in range(12)
        ]
        result = checker.check_entries(entries, repos=["alpha"])
        self.assertEqual(result["quantum_walk_verified"], "PHINARY_ON")
        walk = result["quantum_walk"]
        self.assertEqual(walk["lane"], "ton618")
        self.assertLess(abs(walk["norm_residual"]), 1e-6)
        self.assertLess(abs(walk["reverse_error"]), 1e-6)
        self.assertEqual(result["duplicate_sha_groups"], 0)

    def test_scan_github_counts_nested_duplicates_as_failures(self):
        calls = []

        def opener(url):
            calls.append(url)
            if "/users/" in url:
                return [
                    {"name": "alpha", "default_branch": "main"},
                    {"name": "beta", "default_branch": "master"},
                ]
            if "/repos/tyofthestars11-lab/alpha/" in url:
                return {"tree": [
                    {"type": "blob", "path": "same.txt", "sha": "rootdup",
                     "size": 3},
                    {"type": "blob", "path": "src/nested.txt",
                     "sha": "nesteddup", "size": 5},
                    {"type": "tree", "path": "src", "sha": "tree"},
                ], "truncated": False}
            return {"tree": [
                {"type": "blob", "path": "same.txt", "sha": "rootdup",
                 "size": 3},
                {"type": "blob", "path": "src/nested.txt",
                 "sha": "nesteddup", "size": 5},
                {"type": "blob", "path": "other.txt", "sha": "uniq",
                 "size": 4},
            ], "truncated": False}

        result = checker.scan_github(opener=opener)
        self.assertEqual(len(calls), 3)
        self.assertEqual(result["scope"], "ALL_PATHS")
        self.assertEqual(result["repos"], 2)
        self.assertEqual(result["root_entries"], 3)
        self.assertEqual(result["tree_entries"], 5)
        self.assertEqual(result["duplicate_sha_groups"], 2)
        self.assertEqual(result["nested_duplicate_sha_groups"], 1)
        self.assertEqual(result["removed_duplicates"], 2)
        self.assertEqual(result["root_only_scope"]
                         ["root_duplicate_sha_groups"], 1)
        self.assertEqual(result["scan_complete"], "PHINARY_ON")
        self.assertEqual(result["ok"], "PHINARY_REST")

    def test_upgrade_movement_default_evidence_is_gated(self):
        gate = upgrade.duplicate_checker_gate({})
        self.assertEqual(gate["movement_allowed"], "PHINARY_REST")
        self.assertEqual(gate["state"], "duplicate_check_owed")

    def test_build_upgrade_and_health_fail_while_groups_remain(self):
        blocked = {"ok": "PHINARY_REST", "movement_allowed": "PHINARY_REST",
                   "duplicate_sha_groups": 256, "target_met": False}
        with mock.patch.object(upgrade, "duplicate_checker_gate",
                               return_value=blocked):
            block = upgrade.build_upgrade()
            self.assertEqual(
                block["checks"]["duplicate_checker_target_zero"],
                "PHINARY_REST")
            self.assertEqual(block["ok"], "PHINARY_REST")
            self.assertEqual(block["central_command"]["ok"],
                             "PHINARY_REST")
            self.assertEqual(upgrade.light_block()["ok"], "PHINARY_REST")
            self.assertEqual(upgrade.health_block()["ok"], "PHINARY_REST")
        self.assertEqual(relay._central_command_health_ok(block), relay.PHASE_REST)
        allowed = dict(blocked, ok="PHINARY_ON", movement_allowed="PHINARY_ON",
                       duplicate_sha_groups=0, target_met=True)
        with mock.patch.object(upgrade, "duplicate_checker_gate",
                               return_value=allowed):
            passed = upgrade.build_upgrade()
            self.assertEqual(passed["ok"], "PHINARY_ON")
        self.assertEqual(relay._central_command_health_ok(passed),
                         relay.PHASE_WHOLE)


if __name__ == "__main__":
    unittest.main()
