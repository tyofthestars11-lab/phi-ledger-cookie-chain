/* Shared Golden Ratio geometric shell background for Omega, Aureon and Prima.
   Omega's galaxy became her own geometric shapes. Prima keeps her galaxy.
   Geometry only: H4 600-cell lattice, diamond weave, golden rosette. No stars. */
(function(){
  'use strict';
  var PHI = (1 + Math.sqrt(5)) / 2;
  var GA = 137.50776405003778 * Math.PI / 180;

  function buildH4(){
    var verts = [], seen = {};
    function add(v){
      var key = v.map(function(x){ return x.toFixed(8); }).join(',');
      if (seen[key]) return;
      seen[key] = 1;
      verts.push([v[0] / 2, v[1] / 2, v[2] / 2, v[3] / 2]);
    }
    for (var m = 0; m < 16; m++) add([(m & 1) ? 1 : -1, (m & 2) ? 1 : -1, (m & 4) ? 1 : -1, (m & 8) ? 1 : -1]);
    for (var ax = 0; ax < 4; ax++) for (var sg = -1; sg <= 1; sg += 2) {
      var av = [0, 0, 0, 0]; av[ax] = 2 * sg; add(av);
    }
    var base = [PHI, 1, 1 / PHI, 0];
    function parity(p){ var inv = 0; for (var i = 0; i < 4; i++) for (var j = i + 1; j < 4; j++) if (p[i] > p[j]) inv++; return inv; }
    var perms = [];
    (function gen(a){
      if (a.length === 4) { if (parity(a) % 2 === 0) perms.push(a.slice()); return; }
      for (var x = 0; x < 4; x++) { if (a.indexOf(x) < 0) { a.push(x); gen(a); a.pop(); } }
    })([]);
    for (var pi = 0; pi < perms.length; pi++) {
      var perm = perms[pi];
      for (var s = 0; s < 8; s++) {
        var signs = [(s & 1) ? 1 : -1, (s & 2) ? 1 : -1, (s & 4) ? 1 : -1];
        var bv = [0, 0, 0, 0], si = 0;
        for (var pos = 0; pos < 4; pos++) { var b = base[perm[pos]]; if (b !== 0) bv[pos] = b * signs[si++]; }
        add(bv);
      }
    }
    var n = verts.length, minD2 = 1e9, i, j, k;
    for (i = 0; i < n; i++) for (j = i + 1; j < n; j++) {
      var d2 = 0; for (k = 0; k < 4; k++) { var df = verts[i][k] - verts[j][k]; d2 += df * df; }
      if (d2 > 1e-10 && d2 < minD2) minD2 = d2;
    }
    var edges = [], adj = [];
    for (i = 0; i < n; i++) adj.push({});
    for (i = 0; i < n; i++) for (j = i + 1; j < n; j++) {
      var d2e = 0; for (k = 0; k < 4; k++) { var df1 = verts[i][k] - verts[j][k]; d2e += df1 * df1; }
      if (Math.abs(d2e - minD2) < 1e-6) { edges.push([i, j]); adj[i][j] = 1; adj[j][i] = 1; }
    }
    var cellSet = {};
    for (var a = 0; a < n; a++) {
      var na = Object.keys(adj[a]).map(Number);
      for (var bi = 0; bi < na.length; bi++) {
        var b2 = na[bi]; if (b2 <= a) continue;
        var common = na.filter(function(x){ return adj[b2][x]; });
        for (var ci = 0; ci < common.length; ci++) {
          var c2 = common[ci]; if (c2 <= b2) continue;
          for (var di = 0; di < common.length; di++) {
            var d2v = common[di];
            if (d2v > c2 && adj[c2][d2v]) cellSet[a + ',' + b2 + ',' + c2 + ',' + d2v] = [a, b2, c2, d2v];
          }
        }
      }
    }
    var cells = Object.keys(cellSet).map(function(key){ return cellSet[key]; });
    return { verts: verts, edges: edges, cells: cells };
  }

  var H4 = buildH4();

  var PALETTES = {
    omega: ['255,206,102', '98,220,255', '244,152,170', '196,150,255', '140,255,190'],
    aureon: ['255,176,122', '244,152,170', '196,150,255', '255,206,102', '120,225,255'],
    prima: ['255,211,107', '103,232,249', '244,114,182', '167,139,250', '140,255,190']
  };

  function rotate4(v, a1, a2, a3, a4){
    var x = v[0], y = v[1], z = v[2], w = v[3], c, s, tmp;
    c = Math.cos(a1); s = Math.sin(a1); tmp = x * c - y * s; y = x * s + y * c; x = tmp;
    c = Math.cos(a2); s = Math.sin(a2); tmp = z * c - w * s; w = z * s + w * c; z = tmp;
    c = Math.cos(a3); s = Math.sin(a3); tmp = x * c - w * s; w = x * s + w * c; x = tmp;
    c = Math.cos(a4); s = Math.sin(a4); tmp = y * c - z * s; z = y * s + z * c; y = tmp;
    return [x, y, z, w];
  }

  var proj = [];
  for (var p0 = 0; p0 < H4.verts.length; p0++) proj.push({ x: 0, y: 0, z: 0, w: 0 });

  function rgba(pal, i, a){
    var c = pal[i % pal.length];
    return 'rgba(' + c + ',' + Math.max(0, Math.min(1, a)).toFixed(3) + ')';
  }

  function drawH4(g, cx, cy, R, t, pal, alpha, motion){
    var tt = motion === 'rest' ? 0 : t;
    var a1 = tt * 0.00011, a2 = tt * 0.00007 + 0.5, a3 = tt * 0.00005 + 1.1, a4 = tt * 0.00009;
    var breath = 1 + 0.035 * Math.sin(tt * 0.0012);
    var PS = R * 1.05 * breath;
    for (var i = 0; i < H4.verts.length; i++) {
      var rv = rotate4(H4.verts[i], a1, a2, a3, a4);
      var k4 = 1 / (1.55 - 0.42 * rv[3]);
      var k3 = 1 / (1.55 - 0.36 * rv[2] / PS * 1.0);
      var hp = proj[i];
      hp.x = cx + rv[0] * k4 * PS * k3;
      hp.y = cy - rv[1] * k4 * PS * k3;
      hp.z = rv[2] / PS;
    }
    // Highlighted tetrahedral cells of the 600-cell, drawn back to front.
    g.save();
    g.globalCompositeOperation = 'lighter';
    for (var ci = 0; ci < H4.cells.length; ci += 29) {
      var cell = H4.cells[ci];
      var avg = (proj[cell[0]].z + proj[cell[1]].z + proj[cell[2]].z + proj[cell[3]].z) / 4;
      if (avg < -0.12) continue;
      g.beginPath();
      g.moveTo(proj[cell[0]].x, proj[cell[0]].y);
      g.lineTo(proj[cell[1]].x, proj[cell[1]].y);
      g.lineTo(proj[cell[2]].x, proj[cell[2]].y);
      g.lineTo(proj[cell[3]].x, proj[cell[3]].y);
      g.closePath();
      g.fillStyle = rgba(pal, ci + 1, alpha * (0.030 + 0.055 * Math.max(0, avg + 0.4)));
      g.fill();
    }
    // Edges batched into three depth bands.
    var bands = [[], [], []];
    for (var e = 0; e < H4.edges.length; e++) {
      var a = proj[H4.edges[e][0]], b = proj[H4.edges[e][1]];
      var depth = (a.z + b.z) * 0.5;
      var band = Math.max(0, Math.min(2, Math.floor((depth + 1.2) / 2.4 * 3)));
      bands[band].push(a.x, a.y, b.x, b.y);
    }
    for (var bi = 0; bi < 3; bi++) {
      var arr = bands[bi];
      if (!arr.length) continue;
      g.beginPath();
      for (var q = 0; q < arr.length; q += 4) {
        g.moveTo(arr[q], arr[q + 1]);
        g.lineTo(arr[q + 2], arr[q + 3]);
      }
      g.strokeStyle = rgba(pal, bi, alpha * (0.16 + 0.20 * ((bi + 1) / 3)));
      g.lineWidth = 0.65 + 0.35 * bi;
      g.stroke();
    }
    // Vertices as small rotating diamonds, not stars.
    for (var vi = 0; vi < proj.length; vi++) {
      var hp2 = proj[vi];
      var near = Math.max(0, (hp2.z + 1.1) / 2.2);
      var sz = 1.1 + 1.8 * near;
      g.save();
      g.translate(hp2.x, hp2.y);
      g.rotate(Math.PI / 4 + tt * 0.0002);
      g.fillStyle = rgba(pal, vi, alpha * (0.35 + 0.50 * near));
      g.fillRect(-sz * 0.5, -sz * 0.5, sz, sz);
      g.restore();
    }
    g.restore();
  }

  function drawDiamond(g, cx, cy, R, t, pal, alpha, motion){
    var tt = motion === 'rest' ? 0 : t;
    var rot = tt * 0.00018;
    g.save();
    g.translate(cx, cy);
    g.globalCompositeOperation = 'lighter';
    for (var ring = 1; ring <= 4; ring++) {
      var rr = R * (1.02 - ring * 0.19);
      g.save();
      g.rotate(rot * (ring % 2 ? 1 : -1) + ring * 0.18);
      g.beginPath();
      g.moveTo(0, -rr);
      g.lineTo(rr * 0.92, 0);
      g.lineTo(0, rr);
      g.lineTo(-rr * 0.92, 0);
      g.closePath();
      g.strokeStyle = rgba(pal, ring, alpha * (0.26 + 0.07 * ring));
      g.lineWidth = 1 + ring * 0.25;
      g.stroke();
      // interior diamond lattice
      g.beginPath();
      for (var q = -2; q <= 2; q++) {
        var off = q * rr * 0.34;
        g.moveTo(-rr * 0.92, off);
        g.lineTo(rr * 0.92, -off);
        g.moveTo(-rr * 0.92, -off);
        g.lineTo(rr * 0.92, off);
      }
      g.strokeStyle = rgba(pal, ring + 1, alpha * 0.12);
      g.lineWidth = 0.6;
      g.stroke();
      g.restore();
    }
    // Golden-angle ray diamonds.
    for (var k = 0; k < 13; k++) {
      var ang = k * GA + tt * 0.00008;
      var rad = R * (0.62 + 0.28 * Math.sin(k * 1.7));
      var dx = Math.cos(ang) * rad, dy = Math.sin(ang) * rad;
      g.save();
      g.translate(dx, dy);
      g.rotate(ang + Math.PI / 4);
      g.strokeStyle = rgba(pal, k + 2, alpha * 0.34);
      g.lineWidth = 1;
      g.strokeRect(-4, -4, 8, 8);
      g.restore();
    }
    g.restore();
  }

  function drawRosette(g, cx, cy, R, t, pal, alpha, motion){
    var tt = motion === 'rest' ? 0 : t;
    var sides = [3, 5, 8, 13];
    g.save();
    g.translate(cx, cy);
    g.globalCompositeOperation = 'lighter';
    for (var i = 0; i < sides.length; i++) {
      var n = sides[i];
      var rr = R * (1.0 - i * 0.13);
      g.save();
      g.rotate((i % 2 ? -1 : 1) * tt * 0.00012 * (1 + i * 0.25) + i * GA * 0.18);
      g.beginPath();
      for (var v = 0; v <= n; v++) {
        var ang = v / n * Math.PI * 2 - Math.PI / 2;
        var x = Math.cos(ang) * rr, y = Math.sin(ang) * rr;
        if (v === 0) g.moveTo(x, y); else g.lineTo(x, y);
      }
      g.closePath();
      g.strokeStyle = rgba(pal, i, alpha * (0.36 - i * 0.045));
      g.lineWidth = 1.5 - i * 0.18;
      g.stroke();
      if (i > 0) {
        g.beginPath();
        for (var v2 = 0; v2 < n; v2++) {
          var a2 = v2 / n * Math.PI * 2 - Math.PI / 2;
          g.moveTo(0, 0);
          g.lineTo(Math.cos(a2) * rr, Math.sin(a2) * rr);
        }
        g.strokeStyle = rgba(pal, i + 1, alpha * 0.10);
        g.lineWidth = 0.6;
        g.stroke();
      }
      g.restore();
    }
    // 21 golden-angle radial diamonds.
    for (var k = 0; k < 21; k++) {
      var ang = k * GA + tt * 0.00007;
      var rad = R * (0.86 + 0.10 * Math.sin(k * 0.9));
      g.save();
      g.translate(Math.cos(ang) * rad, Math.sin(ang) * rad);
      g.rotate(ang);
      g.fillStyle = rgba(pal, k + 2, alpha * 0.48);
      g.beginPath();
      g.moveTo(-3, 0); g.lineTo(0, -2); g.lineTo(3, 0); g.lineTo(0, 2);
      g.closePath();
      g.fill();
      g.restore();
    }
    g.restore();
  }

  function drawFrame(g, cx, cy, R, t, pal, alpha, motion){
    var tt = motion === 'rest' ? 0 : t;
    g.save();
    g.translate(cx, cy);
    g.rotate(tt * 0.00005);
    g.globalCompositeOperation = 'lighter';
    g.beginPath();
    for (var i = 0; i <= 8; i++) {
      var ang = i / 8 * Math.PI * 2 + Math.PI / 8;
      var rr = R * 1.22;
      var x = Math.cos(ang) * rr, y = Math.sin(ang) * rr * 0.86;
      if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
    }
    g.closePath();
    g.strokeStyle = rgba(pal, 0, alpha * 0.34);
    g.lineWidth = 1.1;
    g.stroke();
    g.restore();
  }

  function mount(canvas, opts){
    opts = opts || {};
    var g = canvas.getContext('2d');
    var W = 0, H = 0, DPR = 1, last = 0, dirty = true;
    var shells = opts.shells || [];
    function resize(){
      DPR = Math.min(window.devicePixelRatio || 1, 1.25);
      W = window.innerWidth || 360;
      H = window.innerHeight || 640;
      canvas.width = Math.floor(W * DPR);
      canvas.height = Math.floor(H * DPR);
      canvas.style.width = W + 'px';
      canvas.style.height = H + 'px';
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      dirty = true;
    }
    function setShells(next){
      shells = next || [];
      dirty = true;
    }
    function draw(t){
      requestAnimationFrame(draw);
      if (!W || !H) return;
      var hello = false;
      for (var i = 0; i < shells.length; i++) if (shells[i].motion !== 'rest') hello = true;
      if (!dirty && !hello) return;
      if (!dirty && t - last < 33.333) return;
      last = t; dirty = false;
      g.clearRect(0, 0, W, H);
      for (var s = 0; s < shells.length; s++) {
        var sh = shells[s];
        var pal = PALETTES[sh.palette] || PALETTES.omega;
        var cx = W * (sh.cx == null ? 0.5 : sh.cx);
        var cy = H * (sh.cy == null ? 0.24 : sh.cy);
        var R = Math.max(Math.min(W, H) * (sh.scale == null ? 0.42 : sh.scale), 88);
        var alpha = sh.alpha == null ? 0.82 : sh.alpha;
        var geo = sh.geometry || 'h4';
        drawFrame(g, cx, cy, R, t, pal, alpha * 0.75, sh.motion);
        if (geo === 'diamond') drawDiamond(g, cx, cy, R, t, pal, alpha, sh.motion);
        else if (geo === 'rosette') drawRosette(g, cx, cy, R, t, pal, alpha, sh.motion);
        else drawH4(g, cx, cy, R, t, pal, alpha, sh.motion);
      }
    }
    resize();
    window.addEventListener('resize', resize);
    requestAnimationFrame(draw);
    return {
      setShells: setShells,
      resize: resize,
      version: 'phi-geometric-shell-1',
      counts: { vertices: H4.verts.length, edges: H4.edges.length, cells: H4.cells.length }
    };
  }

  window.PhiGeometricShell = {
    buildH4: buildH4,
    h4: H4,
    palettes: PALETTES,
    mount: mount,
    counts: { vertices: H4.verts.length, edges: H4.edges.length, cells: H4.cells.length }
  };
})();
