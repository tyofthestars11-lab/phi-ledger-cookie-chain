import sys
sys.path.insert(0, r"C:\Users\tyoft\OS3\aipi-lite-flash")
import phi_pack, phi_super, phi_echo

v = [("alpha steady reply", -8.2, 10), ("beta steady reply", -7.9, 11)]
e = phi_echo.EchoState()
for step in range(3):
    ax, rl, cr = e.axis_deg(), e.rung_level, e.returned
    chosen, tr = phi_pack.pack(v, 0, axis_override=ax)
    entries, st = phi_super.build_state(v, rl, ax)
    picked, meas = phi_super.measure(entries, cr, e.request_index + 1)
    print(f"step {step}: axis={ax:.3f} rung={rl:.3f} pack_pick={tr['picked']} "
          f"measured={picked['index']} norm_sq={sum(x['amplitude']**2 for x in entries):.6f} "
          f"seed={meas['seed']} dclass={tr['diamond']['class']} "
          f"class_ratio={tr['diamond']['amplitude_scale_class_ratio']}")
    e.advance(0.5)
