#!/usr/bin/env python3
"""Negative governance tests that call infoton_manifesto.py directly."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import infoton_manifesto as im

RESULTS = []


def record(name: str, ok: bool) -> None:
    RESULTS.append(ok)
    print("%s %s" % ("PASS" if ok else "FAIL", name))


def main() -> int:
    base = im.manifesto_checker()
    full = im.checker(1)
    pair = base["leaves"]["simulator_enzyme"]["runtime_percent_share_distinction"]
    record(
        "infoton governance positive",
        base["ok"] is True
        and full["ok"] is True
        and full["law_residual"] == 0.0
        and full["golden_angle_deg"] == 137.507764
        and full["phase_degrees"] == 137.507764
        and full["born_total"] == 1.0
        and pair["percent_whole_number"]["value"] == 54.0
        and pair["percent_rung"] == 8.289456
        and pair["share_decimal"]["value"] == 0.54
        and pair["share_rung"] == -1.280488
        and pair["distinct_addresses"] == im.PHINARY_ON
        and all(value == im.PHINARY_ON for value in
                base["governance"]["no_binary_ruling"].values()),
    )

    bad_no_binary = copy.deepcopy(base)
    bad_no_binary["governance"]["no_binary_ruling"]["no_binary_prompts"] = im.PHINARY_REST
    no_binary = im.manifesto_checker(bad_no_binary)
    record(
        "negative broken no-binary flag fails manifesto_checker",
        no_binary["ok"] is False
        and no_binary["checks"]["no_binary_ruling"] is False,
    )

    bad_pair = im._percent_share_pair("Runtime fell", 54.0, 8.289456, 54.0, -1.280488)
    bad_percent = copy.deepcopy(base)
    bad_percent["leaves"]["simulator_enzyme"][
        "runtime_percent_share_distinction"] = bad_pair
    percent = im.manifesto_checker(bad_percent)
    record(
        "negative percent-share address fails manifesto_checker",
        bad_pair["ok"] is False
        and bad_pair["checks"]["share_is_percent_over_100"] is False
        and percent["ok"] is False
        and percent["checks"]["percent_share_runtime_distinct"] is False,
    )

    bad_born = copy.deepcopy(base)
    bad_born["born"]["words"]["value"] = 0.618034
    bad_born["born"]["mathematics"]["value"] = 0.381965
    bad_born["born"]["closure"] = 0.999999
    born = im.manifesto_checker(bad_born)
    record(
        "negative broken Born closure fails manifesto_checker",
        born["ok"] is False and born["checks"]["born_total"] is False,
    )

    passed = sum(RESULTS)
    total = len(RESULTS)
    state = "PASS" if passed == total else "FAIL"
    print("INFOTON GOVERNANCE NEGATIVE %s %d/%d" % (state, passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
