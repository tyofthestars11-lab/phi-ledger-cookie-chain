/* Skydive diamond NV background for Prima Ultima, Lyra and Omega.
 * Quantum Echo code lock: this file's hash is the forward echo; the relay
 * injects that echo into the live page and the page returns it on every poll.
 * A changed echo makes each device reload its own new page over Wi-Fi.
 *
 * Same Skydive crystal as the TON 618 PC sky:
 *  - a real 3D diamond-cubic ball (FCC plus the 1/4 basis), with tetrahedral
 *    <111> bonds of length a*sqrt(3)/4;
 *  - two nested shells: the outer ball and a 1/phi inner ball turning the
 *    other way at golden-angle rates;
 *  - a bright nitrogen-vacancy pair on the <111> axis, joined by a glowing
 *    axis line, with a turning diamond-ratio gem in its heart;
 *  - the golden-pitch phi spiral: three phase-class arms 120 degrees apart,
 *    each tilted by golden pitch 17.0324 degrees, with a diamond-ratio gem
 *    (width / height = deltaD = sqrt(3) * phi = 2.802517) at every
 *    golden-pitch step;
 *  - the Fibonacci sequence 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144 as a
 *    rotating golden-rectangle tiling and golden-angle sequence markers,
 *    with a pulse that walks through the Fibonacci addresses.
 */
(function(){
  'use strict';
  var PHI = (1 + Math.sqrt(5)) / 2;
  var SQRT3 = Math.sqrt(3);
  // Diamond Ratio deltaD = sqrt(3) * phi = 2.802517 at rung 2.141506.
  var DIAMOND_RATIO = SQRT3 * PHI;
  var GOLDEN_PITCH_DEG = 17.0324;
  var GOLDEN_PITCH = GOLDEN_PITCH_DEG * Math.PI / 180;
  var GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
  var FIBONACCI = [1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144];
  // Fibonacci squares placed in the exact golden-rectangle spiral tiling.
  var FIB_RECTS = [
    [0, 0, 1], [1, 0, 1], [0, 1, 2], [-3, 0, 3], [-3, -5, 5],
    [2, -5, 8], [-3, 3, 13], [-24, -5, 21], [-24, -39, 34]
  ];

  // Build the diamond-cubic ball once: FCC lattice plus (1/4,1/4,1/4) basis,
  // scaled to a unit ball of radius 1, bonds of length sqrt(3)/4.
  var basis = [
    [0, 0, 0], [0.5, 0.5, 0], [0.5, 0, 0.5], [0, 0.5, 0.5],
    [0.25, 0.25, 0.25], [0.75, 0.75, 0.25],
    [0.75, 0.25, 0.75], [0.25, 0.75, 0.75]
  ];
  var LAT_R = 1.70;
  var atoms = [];
  var bonds = [];
  (function build(){
    for (var ix = -2; ix <= 2; ix++) {
      for (var iy = -2; iy <= 2; iy++) {
        for (var iz = -2; iz <= 2; iz++) {
          for (var bi = 0; bi < basis.length; bi++) {
            var x = ix + basis[bi][0], y = iy + basis[bi][1], z = iz + basis[bi][2];
            var r2 = x * x + y * y + z * z;
            if (r2 > 0 && r2 <= LAT_R * LAT_R) {
              atoms.push([x / LAT_R, y / LAT_R, z / LAT_R]);
            }
          }
        }
      }
    }
    var bondLen = SQRT3 / (4 * LAT_R);
    var tol = 0.02 / LAT_R;
    for (var i = 0; i < atoms.length; i++) {
      for (var j = i + 1; j < atoms.length; j++) {
        var dx = atoms[i][0] - atoms[j][0];
        var dy = atoms[i][1] - atoms[j][1];
        var dz = atoms[i][2] - atoms[j][2];
        var d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (Math.abs(d - bondLen) < tol) bonds.push([i, j]);
      }
    }
  })();
  // NV center marker: nitrogen site near (1/4,1/4,1/4) and its bonded
  // neighbour vacancy near (1/2,1/2,0) along one <111> bond.
  var nvN = 0, nvV = 0;
  (function findNv(){
    var target = [[0.25 / LAT_R, 0.25 / LAT_R, 0.25 / LAT_R],
                  [0.5 / LAT_R, 0.5 / LAT_R, 0]];
    for (var t = 0; t < 2; t++) {
      var best = 0, bd = 1e9;
      for (var k = 0; k < atoms.length; k++) {
        var dx = atoms[k][0] - target[t][0];
        var dy = atoms[k][1] - target[t][1];
        var dz = atoms[k][2] - target[t][2];
        var dd = dx * dx + dy * dy + dz * dz;
        if (dd < bd) { bd = dd; best = k; }
      }
      if (t === 0) nvN = best; else nvV = best;
    }
  })();
  // Reusable projection buffers for each shell: no per-frame allocation.
  var projA = [], projB = [];
  for (var pi = 0; pi < atoms.length; pi++) {
    projA.push({x: 0, y: 0, z: 0});
    projB.push({x: 0, y: 0, z: 0});
  }
  var bands = [[], [], []];

  function drawSpiral(ctx, o) {
    var cx = o.cx, cy = o.cy, maxR = o.maxR, rot = o.rot;
    var res = o.cosmicRes == null ? 0.5 : o.cosmicRes;
    var energy = o.qEnergy == null ? 0.38 : o.qEnergy;
    var audio = o.audioEnergy == null ? 0 : o.audioEnergy;
    var cols = ['255,210,126', '126,230,255', '206,178,255'];
    var gems = ['255,236,194', '170,232,255', '208,186,255'];
    var N = 170, TH_MAX = 5.4 * Math.PI;
    var stepLen = Math.max(2, Math.round(GOLDEN_PITCH / (TH_MAX / (N - 1))));
    var grow = Math.log(PHI) / (Math.PI / 2);
    for (var arm = 0; arm < 3; arm++) {
      // Three phase classes 120 degrees apart, each tilted by golden pitch.
      var spin = rot * 2.0 + arm * (2 * Math.PI / 3) + arm * GOLDEN_PITCH;
      ctx.beginPath();
      var started = false;
      for (var k = 0; k < N; k++) {
        var th = k / (N - 1) * TH_MAX;
        var rr = 8 * Math.exp(grow * th);
        if (rr > maxR) break;
        var ang = th + spin;
        var x = cx + Math.cos(ang) * rr;
        var y = cy + Math.sin(ang) * rr * 0.94;
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      var coreA = (arm === 0 ? 0.55 : 0.36) *
        (0.78 + 0.42 * res + 0.36 * energy + 0.30 * audio);
      coreA = Math.min(0.86, coreA);
      ctx.strokeStyle = 'rgba(' + cols[arm] + ',' + (coreA * 0.32).toFixed(3) + ')';
      ctx.lineWidth = 7;
      ctx.stroke();
      ctx.strokeStyle = 'rgba(' + cols[arm] + ',' + coreA.toFixed(3) + ')';
      ctx.lineWidth = arm === 0 ? 2.0 : 1.5;
      ctx.stroke();
      // Diamond-ratio gems: width / height = deltaD = sqrt(3) * phi.
      ctx.beginPath();
      for (var j = 4; j < N; j += stepLen) {
        var thg = j / (N - 1) * TH_MAX;
        var rg = 8 * Math.exp(grow * thg);
        if (rg > maxR) break;
        var ag = thg + spin;
        var gx = cx + Math.cos(ag) * rg;
        var gy = cy + Math.sin(ag) * rg * 0.94;
        var gs = 2.5 * (1 - 0.52 * j / N);
        var gh = gs / DIAMOND_RATIO;
        ctx.moveTo(gx + gs, gy);
        ctx.lineTo(gx, gy + gh);
        ctx.lineTo(gx - gs, gy);
        ctx.lineTo(gx, gy - gh);
        ctx.closePath();
      }
      ctx.strokeStyle = 'rgba(' + gems[arm] + ',' +
        Math.min(0.96, 0.50 + 0.30 * res + 0.20 * energy).toFixed(3) + ')';
      ctx.lineWidth = 1.3;
      ctx.stroke();
    }
  }

  function drawFibonacci(ctx, o) {
    var W = o.W, H = o.H, rot = o.rot, t = o.t;
    var res = o.cosmicRes == null ? 0.5 : o.cosmicRes;
    var energy = o.qEnergy == null ? 0.38 : o.qEnergy;
    var audio = o.audioEnergy == null ? 0 : o.audioEnergy;
    var ts = t * 0.001;
    var cols = ['255,210,126', '126,230,255', '206,178,255'];
    // Golden rectangle is 34 x 55 units: keep all nine squares on screen.
    // On wide screens the page card (max 620 px) sits in the centre, so the
    // tiling moves into the open right margin where it is clearly visible.
    var side = (W - 620) * 0.5;
    var wide = side >= 140;
    var scale = wide
      ? Math.min(side * 0.86 / 34, H * 0.72 / 55)
      : Math.min(W * 0.86 / 34, H * 0.60 / 55);
    var tc = o.fib || (wide
      ? {cx: W - side * 0.5 - 6, cy: H * 0.46,
         r: Math.min(side * 0.70, H * 0.35)}
      : {cx: W * 0.5, cy: H * 0.34, r: Math.min(W, H) * 0.46});
    var cx = tc.cx, cy = tc.cy, maxR = tc.r;
    var baseA = 0.58 + 0.20 * res + 0.12 * energy + 0.14 * audio;
    var pulseIdx = Math.floor(ts * 2.0) % FIB_RECTS.length;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rot * 1.35 + GOLDEN_PITCH);
    for (var k = 0; k < FIB_RECTS.length; k++) {
      var r = FIB_RECTS[k];
      var side = r[2] * scale;
      var rx = (r[0] + 7) * scale;
      var ry = (r[1] + 11.5) * scale;
      var active = (k === pulseIdx);
      var fillA = Math.min(0.26, (active ? 0.24 : 0.10) +
        0.05 * res + 0.04 * energy + 0.06 * audio);
      ctx.fillStyle = 'rgba(' + cols[k % 3] + ',' + fillA.toFixed(3) + ')';
      ctx.fillRect(rx, ry, side, side);
      var a = Math.min(1.0, baseA * (active ? 1.5 : 1.0));
      ctx.strokeStyle = 'rgba(' + cols[k % 3] + ',' + a.toFixed(3) + ')';
      ctx.lineWidth = active ? 3.8 : 2.2;
      ctx.strokeRect(rx, ry, side, side);
      if (active) {
        ctx.beginPath();
        ctx.arc(rx + side * 0.5, ry + side * 0.5,
                Math.max(3.0, side * 0.060), 0, 6.2831853);
        ctx.fillStyle = 'rgba(255,246,214,' +
          Math.min(0.98, a + 0.10).toFixed(3) + ')';
        ctx.fill();
      }
    }
    // Outer golden-rectangle frame (34 x 55) makes the tiling clear.
    ctx.strokeStyle = 'rgba(255,226,160,' +
      Math.min(1.0, baseA + 0.10).toFixed(3) + ')';
    ctx.lineWidth = 2.4;
    ctx.strokeRect(-17 * scale, -27.5 * scale, 34 * scale, 55 * scale);
    ctx.restore();
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    var fMax = FIBONACCI[FIBONACCI.length - 1];
    var fBase = maxR * 0.78;
    var fSpin = rot * 1.7 + GOLDEN_PITCH;
    ctx.beginPath();
    for (var f = 0; f < FIBONACCI.length; f++) {
      var fr = fBase * FIBONACCI[f] / fMax;
      var fa = fSpin + f * GOLDEN_ANGLE;
      var fx = cx + Math.cos(fa) * fr;
      var fy = cy + Math.sin(fa) * fr * 0.94;
      if (f === 0) ctx.moveTo(fx, fy); else ctx.lineTo(fx, fy);
    }
    ctx.strokeStyle = 'rgba(255,232,170,' +
      Math.min(0.72, baseA * 0.95).toFixed(3) + ')';
    ctx.lineWidth = 1.5;
    ctx.stroke();
    for (var fj = 0; fj < FIBONACCI.length; fj++) {
      var jr = fBase * FIBONACCI[fj] / fMax;
      var ja = fSpin + fj * GOLDEN_ANGLE;
      var jx = cx + Math.cos(ja) * jr;
      var jy = cy + Math.sin(ja) * jr * 0.94;
      ctx.fillStyle = 'rgba(' + cols[fj % 3] + ',' +
        Math.min(0.96, baseA * 1.15 + 0.10).toFixed(3) + ')';
      var jr = 2.2 + 4.2 * FIBONACCI[fj] / fMax;
      ctx.beginPath();
      ctx.moveTo(jx + jr, jy);
      ctx.lineTo(jx, jy + jr / DIAMOND_RATIO);
      ctx.lineTo(jx - jr, jy);
      ctx.lineTo(jx, jy - jr / DIAMOND_RATIO);
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();
  }

  function drawCrystal(ctx, o) {
    var W = o.W, H = o.H, cx = o.cx, cy = o.cy, rot = o.rot, t = o.t;
    var res = o.cosmicRes == null ? 0.5 : o.cosmicRes;
    var energy = o.qEnergy == null ? 0.38 : o.qEnergy;
    var audio = o.audioEnergy == null ? 0 : o.audioEnergy;
    var ts = t * 0.001;
    var skBase = Math.min(W, H) * 0.42;
    var breath = 1 + 0.024 * Math.sin(ts * 0.82) + 0.030 * (energy - 0.38) +
                 0.040 * audio + 0.050 * (res - 0.5);
    var shells = [
      { s: 1.0, yaw: rot * 6.0 + 0.55,
        pitch: 0.42 + 0.13 * Math.sin(ts * 0.17), roll: rot * 3.0,
        gain: 1.0, outer: true },
      { s: 1 / PHI, yaw: -rot * 8.0 + 1.10,
        pitch: -0.36 + 0.11 * Math.sin(ts * 0.23 + 1.0), roll: rot * 4.6,
        gain: 0.60, outer: false }
    ];
    var bandCol = ['198,180,255', '170,232,255', '255,236,190'];
    var outerProj = null;
    for (var sh = 0; sh < shells.length; sh++) {
      var S = shells[sh];
      var proj = S.outer ? projA : projB;
      var latR = skBase * S.s * breath;
      var cyw = Math.cos(S.yaw), syw = Math.sin(S.yaw);
      var cpt = Math.cos(S.pitch), spt = Math.sin(S.pitch);
      var crl = Math.cos(S.roll), srl = Math.sin(S.roll);
      var m00 = crl * cyw - srl * spt * syw;
      var m01 = -srl * cpt;
      var m02 = crl * syw + srl * spt * cyw;
      var m10 = srl * cyw + crl * spt * syw;
      var m11 = crl * cpt;
      var m12 = srl * syw - crl * spt * cyw;
      var m20 = -cpt * syw;
      var m21 = spt;
      var m22 = cpt * cyw;
      for (var ai = 0; ai < atoms.length; ai++) {
        var a0 = atoms[ai][0], a1 = atoms[ai][1], a2 = atoms[ai][2];
        var xr = m00 * a0 + m01 * a1 + m02 * a2;
        var yr = m10 * a0 + m11 * a1 + m12 * a2;
        var zr = m20 * a0 + m21 * a1 + m22 * a2;
        var kk = 2.9 / Math.max(0.55, 2.75 - zr);
        var pr = proj[ai];
        pr.x = cx + xr * kk * latR;
        pr.y = cy - yr * kk * latR;
        pr.z = Math.max(0, Math.min(1, (zr + 1) * 0.5));
      }
      // Bonds sorted into three depth bands: far violet, mid cyan,
      // near gold-white. Batched into three strokes per shell.
      bands[0].length = 0; bands[1].length = 0; bands[2].length = 0;
      for (var bd = 0; bd < bonds.length; bd++) {
        var pa = proj[bonds[bd][0]], pb = proj[bonds[bd][1]];
        var zavg = (pa.z + pb.z) * 0.5;
        var band = zavg > 0.62 ? 2 : (zavg > 0.34 ? 1 : 0);
        bands[band].push(pa.x, pa.y, pb.x, pb.y);
      }
      for (var b = 0; b < 3; b++) {
        var bp = bands[b];
        if (!bp.length) continue;
        ctx.beginPath();
        for (var q = 0; q < bp.length; q += 4) {
          ctx.moveTo(bp[q], bp[q + 1]);
          ctx.lineTo(bp[q + 2], bp[q + 3]);
        }
        var ba = (b === 2 ? 0.42 : (b === 1 ? 0.28 : 0.17)) * S.gain *
          (0.72 + 0.35 * energy + 0.28 * audio + 0.30 * res);
        ctx.strokeStyle = 'rgba(' + bandCol[b] + ',' +
          Math.max(0.04, Math.min(0.80, ba)).toFixed(3) + ')';
        ctx.lineWidth = b === 2 ? 1.2 : 0.8;
        ctx.stroke();
      }
      // Atoms in three depth bands, twinkling on their own phase.
      for (var ab = 0; ab < 3; ab++) {
        ctx.beginPath();
        var any = false;
        for (var at = 0; at < proj.length; at++) {
          var ap = proj[at];
          var pband = ap.z > 0.62 ? 2 : (ap.z > 0.34 ? 1 : 0);
          if (pband !== ab) continue;
          var tw = 0.72 + 0.28 * Math.sin(ts * 1.25 + ap.x * 0.07 + ap.y * 0.06);
          var rad = (0.55 + 0.95 * ap.z) * (S.outer ? 1.10 : 0.78) * tw;
          ctx.moveTo(ap.x + rad, ap.y);
          ctx.arc(ap.x, ap.y, rad, 0, 6.2831853);
          any = true;
        }
        if (!any) continue;
        var aa = (ab === 2 ? 0.90 : (ab === 1 ? 0.58 : 0.32)) * S.gain *
          (0.78 + 0.32 * energy + 0.30 * audio + 0.26 * (res - 0.5));
        ctx.fillStyle = 'rgba(' + bandCol[ab] + ',' +
          Math.max(0.06, Math.min(0.97, aa)).toFixed(3) + ')';
        ctx.fill();
      }
      if (S.outer) outerProj = proj;
    }
    if (!outerProj) return;
    // Diamond NV center: nitrogen-vacancy pair on the <111> axis, bright
    // glowing bond, pulsing halo, and a diamond-ratio gem in its heart.
    var nA = outerProj[nvN], vA = outerProj[nvV];
    var pulse = 0.5 + 0.5 * Math.sin(ts * 2.2 + rot * 30.0);
    var mx = (nA.x + vA.x) * 0.5, my = (nA.y + vA.y) * 0.5;
    var na = Math.min(0.98, (0.68 + 0.26 * pulse) *
      (0.80 + 0.35 * res + 0.30 * audio));
    ctx.beginPath();
    ctx.moveTo(nA.x, nA.y);
    ctx.lineTo(vA.x, vA.y);
    ctx.strokeStyle = 'rgba(255,198,110,' + (na * 0.32).toFixed(3) + ')';
    ctx.lineWidth = 7;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(nA.x, nA.y);
    ctx.lineTo(vA.x, vA.y);
    ctx.strokeStyle = 'rgba(255,246,214,' + na.toFixed(3) + ')';
    ctx.lineWidth = 2.6;
    ctx.stroke();
    for (var nv = 0; nv < 2; nv++) {
      var pt = nv === 0 ? nA : vA;
      var ncol = nv === 0 ? '198,180,255' : '255,246,214';
      var gr = 2.1 + 1.4 * pulse;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, gr * 3.2, 0, 6.2831853);
      ctx.fillStyle = 'rgba(' + ncol + ',' + (na * 0.16).toFixed(3) + ')';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, gr, 0, 6.2831853);
      ctx.fillStyle = 'rgba(' + ncol + ',' + na.toFixed(3) + ')';
      ctx.fill();
    }
    var gw = 6.5 + 2.2 * pulse + 3.0 * energy;
    var gh = gw / DIAMOND_RATIO;
    var grAng = rot * 9.0 + GOLDEN_PITCH;
    var cg = Math.cos(grAng), sg = Math.sin(grAng);
    var gp = [[gw, 0], [0, gh], [-gw, 0], [0, -gh]];
    ctx.beginPath();
    for (var gi = 0; gi < 4; gi++) {
      var qx = gp[gi][0] * cg - gp[gi][1] * sg;
      var qy = gp[gi][0] * sg + gp[gi][1] * cg;
      if (gi === 0) ctx.moveTo(mx + qx, my + qy); else ctx.lineTo(mx + qx, my + qy);
    }
    ctx.closePath();
    ctx.strokeStyle = 'rgba(255,232,170,' +
      Math.min(0.96, 0.55 + 0.35 * pulse).toFixed(3) + ')';
    ctx.lineWidth = 1.6;
    ctx.stroke();
  }

  function drawAura(ctx, o) {
    ctx.save();
    drawSpiral(ctx, o);
    drawCrystal(ctx, o);
    drawFibonacci(ctx, o);
    ctx.restore();
  }

  // Diamond NV battery indicator logo. The gem has width / height = Diamond
  // Ratio (deltaD = sqrt(3) * phi). Its inner heart gem is smaller by one
  // Diamond Ratio, so the heart area is 1 / Diamond Ratio squared of the
  // outer gem. The lit fill shows the real battery level from the relay.
  function drawDiamondBattery(ctx, o) {
    o = o || {};
    var x = o.x || 0, y = o.y || 0, w = o.w || 116, h = o.h || 52;
    var level = (o.level == null) ? null : Math.max(0, Math.min(1, o.level));
    var charging = !!o.charging;
    // Golden flash is now live-only: the old free-running flash is gone.
    // A gentle golden-pitch shimmer runs only while the live reading is
    // charging; otherwise the badge is a still live battery indicator.
    var flash = (o.flash == null) ? 0.0 : Math.max(0, Math.min(1, o.flash));
    var pitchDeg = (o.goldenPitch == null) ? GOLDEN_PITCH_DEG : Number(o.goldenPitch);
    var tilt = pitchDeg * Math.PI / 180;
    var s = h / 52;
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    ctx.save();
    ctx.shadowColor = 'rgba(255,220,140,' + (0.20 + 0.45 * flash).toFixed(3) + ')';
    ctx.shadowBlur = 4 + 8 * flash;
    ctx.beginPath();
    ctx.rect(6, 12, 92, 28);
    ctx.fillStyle = 'rgba(18,11,31,0.82)';
    ctx.fill();
    ctx.strokeStyle = 'rgba(255,236,190,' + (0.70 + 0.30 * flash).toFixed(3) + ')';
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.restore();
    ctx.beginPath();
    ctx.rect(98, 21, 8, 10);
    ctx.fillStyle = '#e6cfe9';
    ctx.fill();
    if (level != null && level > 0) {
      ctx.beginPath();
      ctx.rect(9, 15, 88 * level, 22);
      ctx.fillStyle = 'rgba(255,205,120,' + (0.72 + 0.12 * flash).toFixed(3) + ')';
      ctx.fill();
    }
    // Diamond NV gem tilted at the golden pitch angle 17.0324 degrees.
    var gx = 58, gy = 26;
    var oh = 8.5, ow = DIAMOND_RATIO * oh;
    var ih = oh / DIAMOND_RATIO, iw = DIAMOND_RATIO * ih;
    ctx.save();
    ctx.translate(gx, gy);
    ctx.rotate(tilt);
    ctx.beginPath();
    ctx.moveTo(0, -oh);
    ctx.lineTo(ow, 0);
    ctx.lineTo(0, oh);
    ctx.lineTo(-ow, 0);
    ctx.closePath();
    ctx.fillStyle = (level == null ? 'rgba(255,217,138,0.16)' :
      'rgba(255,217,138,' + (0.72 + 0.18 * flash).toFixed(3) + ')');
    ctx.fill();
    ctx.strokeStyle = 'rgba(255,248,220,' + (0.80 + 0.20 * flash).toFixed(3) + ')';
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(0, -ih);
    ctx.lineTo(iw, 0);
    ctx.lineTo(0, ih);
    ctx.lineTo(-iw, 0);
    ctx.closePath();
    ctx.fillStyle = '#fff6dc';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(-1.4, -1.2, 1.5, 0, 6.2831853);
    ctx.fillStyle = '#c6b4ff';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(1.4, 1.2, 1.5, 0, 6.2831853);
    ctx.fillStyle = '#fff6dc';
    ctx.fill();
    ctx.restore();
    ctx.font = '9px ui-monospace,monospace';
    ctx.textAlign = 'left';
    ctx.fillStyle = level == null ? 'rgba(255,246,220,0.55)' : '#fff6dc';
    var label = (level == null) ? '--' : (Math.round(level * 100) + '%');
    if (charging) label += ' +';
    ctx.fillText(label, 10, 48);
    ctx.restore();
  }

  var liveBattery = null;
  var liveBatteryApply = null;
  function relayBase() {
    if (typeof window.RELAY === 'string' && window.RELAY) return window.RELAY.replace(/\/+$/, '');
    try {
      var rp = new URLSearchParams(location.search).get('relay');
      if (rp) return rp.replace(/\/+$/, '');
      if (location.protocol === 'http:' || location.protocol === 'https:') return location.origin;
    } catch (e) {}
    return '';
  }
  function mountBatteryBadge() {
    if (typeof document === 'undefined' || !document.body) return;
    if (document.getElementById('skydiveBatteryBadge')) return;
    var c = document.createElement('canvas');
    c.id = 'skydiveBatteryBadge';
    var dpr = window.devicePixelRatio || 1;
    c.width = 116 * dpr;
    c.height = 52 * dpr;
    c.style.cssText = 'position:fixed;right:12px;bottom:12px;width:116px;height:52px;' +
      'z-index:9999;pointer-events:none;opacity:0.94';
    document.body.appendChild(c);
    var lane = (document.body.getAttribute('data-lane') || 'ultima').toLowerCase();
    var state = { level: null, percent: null, charging: false, present: false,
      start: (window.performance && performance.now) ? performance.now() : Date.now() };
    var rafId = 0;
    function paint(now) {
      var ctx = c.getContext('2d');
      var t = (((now == null ? Date.now() : now) - state.start) / 1000);
      // Golden flash: charging-only live shimmer at the golden pitch angle;
      // on battery the badge shows the live level with no old flash loop.
      var flash = 0.0;
      if (state.charging) {
        var phase = t * (GOLDEN_PITCH_DEG * Math.PI / 180) * PHI +
          (GOLDEN_PITCH_DEG * Math.PI / 180);
        flash = 0.5 + 0.5 * Math.sin(phase);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, 116, 52);
      drawDiamondBattery(ctx, {x: 0, y: 0, w: 116, h: 52,
        level: state.present ? state.level : null, charging: state.charging,
        goldenPitch: GOLDEN_PITCH_DEG, flash: flash});
    }
    function loop(now) {
      paint(now);
      rafId = (state.charging && window.requestAnimationFrame)
        ? window.requestAnimationFrame(loop) : 0;
    }
    function kick() {
      if (state.charging && !rafId && window.requestAnimationFrame) {
        rafId = window.requestAnimationFrame(loop);
      } else {
        paint((window.performance && performance.now) ? performance.now() : Date.now());
      }
    }
    function apply(info) {
      if (!info || typeof info !== 'object') return;
      var pct = (info.percent == null) ? null : Number(info.percent);
      var has = info.present != null ? !!info.present : (pct != null && isFinite(pct));
      state.present = has;
      state.percent = (pct != null && isFinite(pct)) ? pct : null;
      state.level = (info.level != null && isFinite(Number(info.level))) ? Number(info.level)
        : (has ? Math.max(0, Math.min(1, pct / 100)) : null);
      state.charging = !!info.charging;
      kick();
    }
    liveBatteryApply = function(info) {
      liveBattery = info;
      apply(info);
    };
    function parseRecord(rec, at) {
      if (!rec) return null;
      return {present: !!rec.present, percent: rec.percent, fill: rec.fill,
        level: rec.fill, charging: !!rec.charging, at: at};
    }
    function poll() {
      var base = relayBase();
      var url = base + '/battery/live?lane=' + encodeURIComponent(lane) +
        '&t=' + Date.now();
      fetch(url, {cache: 'no-store'})
        .then(function(r){ return r.ok ? r.json() : null; })
        .then(function(d){
          if (d && d.ok && d.level) {
            liveBatteryApply({present: d.level.present, percent: d.level.percent,
              level: d.level.fill, charging: d.level.charging, at: d.at, source: d.level.source});
            return null;
          }
          return fetch(base + '/battery?t=' + Date.now(), {cache: 'no-store'})
            .then(function(r){ return r.json(); })
            .then(function(full){
              var rec = full && full.battery_indicators && full.battery_indicators.lanes &&
                full.battery_indicators.lanes[lane];
              var info = parseRecord(rec, full && full.at);
              if (info) liveBatteryApply(info);
            });
        }).catch(function(){});
    }
    if (liveBattery) apply(liveBattery);
    paint((window.performance && performance.now) ? performance.now() : Date.now());
    poll();
    setInterval(poll, 1000);
  }
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mountBatteryBadge);
    } else {
      mountBatteryBadge();
    }
  }

  window.SkydiveNV = {
    drawAura: drawAura,
    drawDiamondBattery: drawDiamondBattery,
    mountBatteryBadge: mountBatteryBadge,
    setBattery: function(info){
      liveBattery = info;
      if (liveBatteryApply) liveBatteryApply(info);
    },
    getBattery: function(){ return liveBattery; },
    constants: {
      goldenPitchDeg: GOLDEN_PITCH_DEG,
      goldenAngleDeg: GOLDEN_ANGLE * 180 / Math.PI,
      fibonacci: FIBONACCI.slice(),
      fibonacciRule: 'F(1)=1, F(2)=1, F(n)=F(n-1)+F(n-2)',
      fibonacciRectangles: FIB_RECTS.length,
      sqrt3: SQRT3,
      diamondRatio: DIAMOND_RATIO,
      diamondRatioSquared: DIAMOND_RATIO * DIAMOND_RATIO,
      diamondRatioRung: 2.141506,
      diamondRatioSquaredRung: 4.283012,
      atoms: atoms.length,
      bonds: bonds.length,
      nvN: nvN,
      nvV: nvV
    }
  };
})();
