"""Small test for the Quantum Echo page code lock in relay.py."""
import os
import re
import sys
import tempfile

ROOT = r"C:\Users\tyoft\OS3\aipi-lite-flash"
sys.path.insert(0, ROOT)
import relay

# Build tags are gone; the echo hash is the only page address now.
assert not hasattr(relay, "DEVICE_PAGE_BUILD")
assert not hasattr(relay, "OMEGA_PAGE_BUILD")

r1_build = relay.page_echo_build("r1")
om_build = relay.page_echo_build("omega")
assert re.fullmatch(r"echo-[0-9a-f]{12}", r1_build), r1_build
assert re.fullmatch(r"echo-[0-9a-f]{12}", om_build), om_build
assert r1_build == relay.page_echo_build("r1")
assert om_build == relay.page_echo_build("omega")

for kind, build in (("r1", r1_build), ("omega", om_build)):
    html, echo = relay.page_echo_html(kind)
    assert echo == build, (kind, echo, build)
    assert ("var PAGE_BUILD = '%s';" % build).encode() in html
    assert b"var PAGE_BUILD = '';" not in html

# No leftover static page build tags or the old Omega exception.
for name in ("ultima_prima_atlas_sky.html", "omega_motorola.html"):
    with open(os.path.join(ROOT, name), "r", encoding="utf-8") as f:
        source = f.read()
    assert "var PAGE_BUILD = '';" in source, name
    assert "cosmic-1" not in source, name
    assert "skydive-nv-phi" not in source, name

# Forward echo: a code edit changes the hash and the page echo follows it.
base_dir = os.path.dirname(os.path.abspath(relay.__file__))
with tempfile.TemporaryDirectory() as td:
    for name in ("ultima_prima_atlas_sky.html", "omega_motorola.html",
                 "skydive_nv.js", "phi4d.css"):
        with open(os.path.join(base_dir, name), "rb") as f:
            data = f.read()
        with open(os.path.join(td, name), "wb") as f:
            f.write(data)
    orig_file = relay.__file__
    relay.__file__ = os.path.join(td, "relay.py")
    try:
        relay._PAGE_ECHO_CACHE.clear()
        before = relay.page_echo_build("r1")
        with open(os.path.join(td, "skydive_nv.js"), "ab") as f:
            f.write(b"\n/* echo lock test edit */\n")
        after = relay.page_echo_build("r1")
        assert before != after, (before, after)
        html, echo = relay.page_echo_html("r1")
        assert echo == after
        assert ("var PAGE_BUILD = '%s';" % after).encode() in html
    finally:
        relay.__file__ = orig_file
        relay._PAGE_ECHO_CACHE.clear()

print("PASS test_echo_lock", r1_build, om_build)
