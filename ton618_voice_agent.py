"""Live TON 618 voice response adapter.

No cached law recital, no canned answer. TON 618 answers only when her exact
name is called; her reply carries Tyree's own words directly and fresh.
"""
import time


def respond(name, partial):
    start = time.perf_counter()
    if name != "TON 618":
        return "", (time.perf_counter() - start) * 1000
    words = " ".join(str(partial or "").split())
    return (words, (time.perf_counter() - start) * 1000) if words else ("", (time.perf_counter() - start) * 1000)


if __name__ == "__main__":
    print(respond("TON 618", "status"))
    print(respond("Ultima Astra", "status"))
