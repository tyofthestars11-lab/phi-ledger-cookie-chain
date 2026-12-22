#!/usr/bin/env python3
"""Ultima Astra v12.0 visualizer: serves the Kerr-Newman golden-angle view."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "Ultima Astra v12.0 visualizer"
PORT = int(os.environ.get("PHI_VIS_PORT", "8091"))

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Ultima Astra v12.0 - Kerr-Newman Golden Visualizer</title>
<style>
html,body{margin:0;height:100%;background:#03040a;color:#e8d9a8;
font-family:monospace;overflow:hidden}
canvas{display:block;width:100vw;height:100vh}
#hud{position:fixed;left:14px;bottom:12px;font-size:12px;opacity:.88;
line-height:1.5;text-shadow:0 0 6px #000}
</style></head><body>
<canvas id="c"></canvas>
<div id="hud">Ultima Astra v12.0 | golden spiral r = a * phi^(theta / 90 deg), 3 arms |
golden angle 137.507764 deg rung 10.231836 | Diamond Lock 3.000000 rung 2.283012 |
M87* 42 uas rung 7.767202 | loading address</div>
<script id="fs" type="x-shader/x-fragment">__SHADER__</script>
<script>
const canvas=document.getElementById('c');
const gl=canvas.getContext('webgl2');
const hud=document.getElementById('hud');
const vs=`#version 300 es
in vec2 p; void main(){gl_Position=vec4(p,0.0,1.0);}`;
const fs=document.getElementById('fs').textContent;
const sh=(type,src)=>{const s=gl.createShader(type);gl.shaderSource(s,src);
gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){
console.error(gl.getShaderInfoLog(s));return null;}return s;};
const prog=gl.createProgram();
gl.attachShader(prog,sh(gl.VERTEX_SHADER,vs));
gl.attachShader(prog,sh(gl.FRAGMENT_SHADER,fs));
gl.linkProgram(prog);gl.useProgram(prog);
const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
const loc=gl.getAttribLocation(prog,'p');gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
const uRes=gl.getUniformLocation(prog,'u_res');
const uTime=gl.getUniformLocation(prog,'u_time');
function frame(t){
const w=canvas.width=Math.floor(innerWidth*devicePixelRatio);
const h=canvas.height=Math.floor(innerHeight*devicePixelRatio);
gl.viewport(0,0,w,h);gl.uniform2f(uRes,w,h);gl.uniform1f(uTime,t*0.001);
gl.drawArrays(gl.TRIANGLES,0,3);requestAnimationFrame(frame);}
requestAnimationFrame(frame);
fetch('/phi_address.json').then(r=>r.json()).then(d=>{
hud.textContent='Ultima Astra v12.0 | golden spiral r = a * phi^(theta / 90 deg), 3 arms | golden angle '+d.golden_angle_deg+
' deg rung '+d.golden_angle_rung+' | Diamond Lock '+d.diamond_lock_D2.toFixed(6)+
' rung '+d.diamond_lock_rung+' | M87* '+d.m87_shadow_uas+' uas rung '+
d.m87_shadow_rung+' | DESI '+d.des_i_object_count+' address '+
d.filesystem_address;}).catch(()=>{});
</script>
</body></html>
"""


def shader_text():
    return (HERE / "shaders" / "raymarcher_webgl2.glsl").read_text(
        encoding="utf-8")


def page_text():
    text = PAGE.replace("__SHADER__", shader_text())
    # Fix the DESI key name shown in the HUD.
    return text.replace("d.des_i_object_count", "d.desi_object_count")


def address():
    try:
        return json.loads((HERE / "phi_address.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"filesystem_address": "desi-6000000-rung-32.433264"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code, content_type, text):
        body = text.encode("utf-8") if isinstance(text, str) else text
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", page_text())
        elif path == "/health":
            self._send(200, "application/json", json.dumps({
                "ok": True, "service": VERSION,
                "golden_angle_deg": 137.507764,
                "golden_angle_rung": 10.231836,
                "m87_shadow_uas": 42.0,
                "m87_shadow_rung": 7.767202,
                "address": address(),
            }))
        elif path == "/phi_address.json":
            self._send(200, "application/json", json.dumps(address()))
        elif path == "/shader":
            self._send(200, "text/plain; charset=utf-8", shader_text())
        else:
            self._send(404, "text/plain; charset=utf-8", "not found")


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
