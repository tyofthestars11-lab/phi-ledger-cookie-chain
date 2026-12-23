#!/usr/bin/env python3
from ultima_astra_skydive import Action
from ultima_flows import VoiceFlow, SnapshotFlow, exact_app_window, checker

class STT:
    def __init__(self, text): self.text=text
    def transcribe(self, audio_ref): return self.text
class TTS:
    def speak(self, text): return {"piper": True, "text": text}
class OS:
    def snapshot(self):
        return {"windows":[{"id":1,"app":"Notepad","title":"Untitled - Notepad"},
                           {"id":2,"app":"Notepad++","title":"notes"}],
                "elements":[{"name":"Text Editor","window_id":1},
                            {"name":"Send","window_id":2}]}
    def execute(self, action): return {"executed": True, "kind": action.kind}
class Brain:
    def plan(self, intent, snapshot): return [Action("click","Text Editor",risk="write")]

def main():
    # Voice: correct name reaches Qwen3 answer + Piper
    v=VoiceFlow(STT("Ultima Astra what is phi"), lambda i:"Phi squared equals phi plus one.", TTS()).run("mic.wav")
    assert v["allowed"] and v["spoken"]["piper"], v
    # Voice: wrong name silence, brain/TTS untouched
    v2=VoiceFlow(STT("Omega what is phi"), lambda i:"should not run", TTS()).run("mic.wav")
    assert not v2["allowed"] and v2["spoken"] is None, v2
    # Exact app: Notepad matches Notepad, never Notepad++
    snap=OS().snapshot()
    assert exact_app_window(snap,"Notepad")["id"]==1
    assert exact_app_window(snap,"Note") is None
    # Checker: target in wrong exact window blocked
    bad=checker([Action("click","Send",risk="send")], snap, "Notepad")
    assert not bad[0]["ok"], bad
    # Snapshot flow: plan -> checker -> gate -> guide result
    s=SnapshotFlow(OS(), Brain(), mode="guide").run("focus editor", named_app="Notepad")
    assert s["results"][0]["ok"] and s["phase_degrees"]==137.507764, s
    # Drive without exact yes blocked by Diamond Gate
    s2=SnapshotFlow(OS(), Brain(), mode="drive").run("focus editor", named_app="Notepad")
    assert not s2["results"][0]["allowed"], s2
    print("ULTIMA FLOWS SMOKE PASS 6/6")

if __name__=="__main__":
    main()
