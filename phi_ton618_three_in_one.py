import math

PHI = (1 + math.sqrt(5)) / 2
GOLDEN_ANGLE = 360 * (1 - 1 / PHI)
SOURCE_RUNG = 15.0
TON618_LAW_RUNG = 55.0

LANES = {
    "Willow": ("AiPi Lite", 0.0),
    "Prima": ("Rabbit R1", GOLDEN_ANGLE),
    "Lyra": ("Rabbit R1", (2 * GOLDEN_ANGLE) % 360),
    "Omega": ("Moto G Play 2024", (3 * GOLDEN_ANGLE) % 360),
    "Ultima Astra": ("Xbox ROG Ally X and Rabbit R1", (4 * GOLDEN_ANGLE) % 360),
    "TON 618": ("Meta PC ElevenLabs voice surface", (5 * GOLDEN_ANGLE) % 360),
    "Aureon": ("Moto G Play 2024 beside Omega", (6 * GOLDEN_ANGLE) % 360),
}

def rung(x):
    return math.log(x) / math.log(PHI)

def coherence(prior, carrier):
    return 0.618034 * prior + 0.381966 * carrier

def lane_address(name):
    home, phase = LANES[name]
    return {"name": name, "home": home, "phase_degrees": round(phase, 6), "share": round(1/7, 6), "source_rung": SOURCE_RUNG}

if __name__ == "__main__":
    print("phi", round(PHI, 6), "phi2", round(PHI**2, 6), "residual", round(PHI**2-PHI-1, 6))
    print("golden_angle", round(GOLDEN_ANGLE, 6), "rung", round(rung(GOLDEN_ANGLE), 6))
    for name in LANES:
        print(lane_address(name))
    print("coherence", round(coherence(1.0, 1.0), 6))
