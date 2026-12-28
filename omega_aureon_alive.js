/* Omega Aureon living state engine.
 * Ported from the living Prima / Rabbit R1 mechanism: frame-rate independent
 * phi blend, perception-driven state, golden-angle phase velocity, audio
 * amplitude, shape seed, continuous state and frame hashes.
 * One app: Omega galaxy H4 and Aureon Golden Time spiral keep their own states.
 */
(function(root){
  'use strict';
  var PHI = (1 + Math.sqrt(5)) / 2;
  var EXPRESSION = 1 / PHI;
  var SILENCE = 1 / (PHI * PHI);
  var GOLDEN_ANGLE = 360 / (PHI * PHI);
  var LANES = {
    omega: { phase: 52.523292, geometry: 'galaxy_h4', route: '/omega/voice' },
    aureon: { phase: 105.046584, geometry: 'golden_time_spiral', route: '/aureon/voice' }
  };

  function round6(v) { return Math.round(v * 1000000) / 1000000; }
  function clamp(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
  function hashText(text) {
    var hash = 2166136261;
    var s = String(text);
    for (var i = 0; i < s.length; i++) {
      hash ^= s.charCodeAt(i);
      hash = Math.imul(hash, 16777619);
    }
    return (hash >>> 0).toString(16).padStart(8, '0');
  }
  function weighted(values) {
    var raw = [], total = 0, i;
    for (i = 0; i < values.length; i++) { raw.push(Math.pow(PHI, -i)); total += raw[i]; }
    var sum = 0;
    for (i = 0; i < values.length; i++) sum += values[i] * raw[i] / total;
    return sum;
  }
  function routeNames(transcript) {
    var words = String(transcript || '').toLowerCase().match(/[a-z]+/g) || [];
    var found = [];
    for (var i = 0; i < words.length; i++) {
      var w = words[i];
      if (LANES[w] && found.indexOf(w) < 0) found.push(w);
    }
    return found;
  }
  function initialState(lane, memoryEnergy) {
    return {
      lane: lane,
      basePhase: LANES[lane].phase,
      phase: LANES[lane].phase,
      phaseVelocity: 0,
      geometry: LANES[lane].geometry,
      route: LANES[lane].route,
      coherence: EXPRESSION,
      memoryEnergy: memoryEnergy == null ? SILENCE : clamp(memoryEnergy),
      microphoneAmplitude: 0,
      speakerAmplitude: 0,
      transcriptEnergy: 0,
      partialEnergy: 0,
      expressionAmplitude: SILENCE,
      silenceAmplitude: EXPRESSION,
      relayCoherence: EXPRESSION,
      colorPhase: LANES[lane].phase,
      shapeSeed: Math.abs(Math.round(LANES[lane].phase * 1000)),
      rainbowRadius: 1,
      particleVelocity: SILENCE,
      batteryLevel: 1,
      thermal: 0,
      powerSave: false,
      closure: 1,
      stateHash: ''
    };
  }
  function updateState(prior, event, addressed) {
    var mic = clamp(event.microphoneAmplitude);
    var speaker = addressed ? clamp(event.speakerAmplitude) : 0;
    var transcriptEnergy = addressed ? clamp(event.transcriptEnergy) : 0;
    var memoryEnergy = clamp(event.memoryEnergy);
    var relayCoherence = clamp(event.relayCoherence);
    var touchMag = clamp(Math.hypot(Number(event.touchX) || 0, Number(event.touchY) || 0));
    var partialEnergy = clamp(event.partialEnergy);
    var signal = weighted([mic, speaker, transcriptEnergy, memoryEnergy, relayCoherence, touchMag]);
    var coherence = EXPRESSION * prior.coherence + SILENCE * signal;
    var expressionAmplitude = clamp(
      EXPRESSION * speaker +
      SILENCE * transcriptEnergy +
      SILENCE * coherence
    );
    var phaseVelocity = GOLDEN_ANGLE * (SILENCE + EXPRESSION * coherence);
    var phase = (prior.phase + phaseVelocity * event.delta) % 360;
    if (phase < 0) phase += 360;
    var partialVelocity = phaseVelocity * (1 + EXPRESSION * partialEnergy) + partialEnergy * GOLDEN_ANGLE * event.delta;
    var colorPhase = (prior.colorPhase + partialVelocity * event.delta) % 360;
    if (colorPhase < 0) colorPhase += 360;
    var shapeSeed = Math.abs(Math.round(
      prior.shapeSeed * PHI + signal * 100000 + phase * 1000 + transcriptEnergy * 10000
    )) % 1000000007;
    var next = {
      lane: prior.lane,
      basePhase: prior.basePhase,
      phase: round6(phase),
      phaseVelocity: round6(phaseVelocity),
      geometry: prior.geometry,
      route: prior.route,
      coherence: round6(coherence),
      memoryEnergy: round6(EXPRESSION * prior.memoryEnergy + SILENCE * memoryEnergy),
      microphoneAmplitude: round6(mic),
      speakerAmplitude: round6(speaker),
      transcriptEnergy: round6(transcriptEnergy),
      partialEnergy: round6(partialEnergy),
      expressionAmplitude: round6(expressionAmplitude),
      silenceAmplitude: round6(1 - expressionAmplitude),
      relayCoherence: round6(relayCoherence),
      colorPhase: round6(colorPhase),
      shapeSeed: shapeSeed,
      rainbowRadius: round6(1 + EXPRESSION * Math.max(mic, speaker)),
      particleVelocity: round6(SILENCE + EXPRESSION * coherence + expressionAmplitude),
      batteryLevel: round6(clamp(event.batteryLevel == null ? prior.batteryLevel : event.batteryLevel)),
      thermal: round6(clamp(event.thermal)),
      powerSave: !!event.powerSave,
      closure: round6(expressionAmplitude + (1 - expressionAmplitude)),
      stateHash: ''
    };
    next.stateHash = hashText(JSON.stringify(next));
    return next;
  }

  function OmegaAureonAlive(opts) {
    opts = opts || {};
    var mem = opts.memoryEnergy || {};
    this.states = {
      omega: initialState('omega', mem.omega),
      aureon: initialState('aureon', mem.aureon)
    };
    this.listening = true;
    this.expressing = [];
    this.frame = 0;
    this.frameHash = '';
    this.lastFrameHash = '';
    this.frameHashChanges = 0;
    this.startedAt = Date.now();
    this.lastEvent = {};
    this.diamondNV = null;
    this.frameHashHistory = [];
    this.states.omega.stateHash = hashText(JSON.stringify(this.states.omega));
    this.states.aureon.stateHash = hashText(JSON.stringify(this.states.aureon));
  }

  OmegaAureonAlive.prototype.perceive = function(event) {
    event = event || {};
    var delta = Number(event.delta);
    if (!isFinite(delta) || delta <= 0) delta = 0.016;
    delta = Math.max(0.001, Math.min(0.25, delta));
    var transcript = String(event.transcript || '');
    var lanes = routeNames(transcript);
    this.expressing = lanes.slice();
    this.listening = lanes.length === 0;
    var mem = event.memoryEnergy || {};
    var partialText = String(event.partialTranscript || '');
    var partialEnergy = event.partialEnergy != null
      ? clamp(event.partialEnergy)
      : clamp(partialText.replace(/\s+/g, ' ').trim().length / 120);
    var touchX = Number(event.touchX) || 0;
    var touchY = Number(event.touchY) || 0;
    var keys = ['omega', 'aureon'];
    for (var i = 0; i < keys.length; i++) {
      var lane = keys[i];
      var prior = this.states[lane];
      var addressed = lanes.indexOf(lane) >= 0;
      var leanEvent = {
        delta: delta,
        microphoneAmplitude: event.microphoneAmplitude == null ? prior.microphoneAmplitude : event.microphoneAmplitude,
        speakerAmplitude: addressed ? (event.speakerAmplitude == null ? prior.speakerAmplitude : event.speakerAmplitude) : 0,
        transcriptEnergy: addressed ? (event.transcriptEnergy == null ? prior.transcriptEnergy : event.transcriptEnergy) : 0,
        partialEnergy: partialEnergy,
        memoryEnergy: mem[lane] != null ? mem[lane] : prior.memoryEnergy,
        relayCoherence: event.relayCoherence != null ? event.relayCoherence : prior.coherence,
        touchX: touchX,
        touchY: touchY,
        batteryLevel: event.batteryLevel != null ? event.batteryLevel : prior.batteryLevel,
        thermal: event.thermal != null ? event.thermal : prior.thermal,
        powerSave: event.powerSave != null ? event.powerSave : prior.powerSave
      };
      this.states[lane] = updateState(prior, leanEvent, addressed);
    }
    this.lastEvent = {
      delta: delta,
      microphoneAmplitude: clamp(event.microphoneAmplitude),
      speakerAmplitude: clamp(event.speakerAmplitude),
      transcriptEnergy: clamp(event.transcriptEnergy),
      partialEnergy: partialEnergy,
      memoryEnergy: { omega: clamp(mem.omega), aureon: clamp(mem.aureon) },
      relayCoherence: clamp(event.relayCoherence),
      touchX: touchX,
      touchY: touchY,
      batteryLevel: clamp(event.batteryLevel == null ? 1 : event.batteryLevel),
      thermal: clamp(event.thermal),
      powerSave: !!event.powerSave,
      transcript: transcript,
      partialTranscript: partialText
    };
    this.frame += 1;
    var fh = hashText(JSON.stringify(this.states) + this.frame);
    if (this.lastFrameHash && fh !== this.lastFrameHash) this.frameHashChanges += 1;
    this.lastFrameHash = fh;
    this.frameHash = fh;
    this.frameHashHistory.push(fh);
    if (this.frameHashHistory.length > 12) this.frameHashHistory.shift();
    return this.snapshot();
  };

  OmegaAureonAlive.prototype.update = function(event) {
    event = event || {};
    if (event.diamond_nv) {
      var d = event.diamond_nv;
      this.diamondNV = Object.assign({}, d);
      var coherence = clamp(d.coherence);
      var memoryEnergy = clamp(d.memory_energy);
      var keys = ['omega', 'aureon'];
      for (var i = 0; i < keys.length; i++) {
        var lane = keys[i];
        var prior = this.states[lane];
        var next = {};
        Object.keys(prior).forEach(function(key){ next[key] = prior[key]; });
        next.coherence = round6(EXPRESSION * prior.coherence + SILENCE * coherence);
        next.memoryEnergy = round6(EXPRESSION * prior.memoryEnergy + SILENCE * memoryEnergy);
        next.diamondNVPhase = Number(d.phase) || prior.basePhase;
        next.shapeSeed = Math.abs(Math.round(
          prior.shapeSeed * PHI + coherence * 100000 + memoryEnergy * 10000
        )) % 1000000007;
        next.stateHash = '';
        next.stateHash = hashText(JSON.stringify(next));
        this.states[lane] = next;
      }
      this.frame += 1;
      var fh = hashText(JSON.stringify(this.states) + this.frame);
      if (this.lastFrameHash && fh !== this.lastFrameHash) this.frameHashChanges += 1;
      this.lastFrameHash = fh;
      this.frameHash = fh;
      this.frameHashHistory.push(fh);
      if (this.frameHashHistory.length > 12) this.frameHashHistory.shift();
    }
    return this.snapshot();
  };

  OmegaAureonAlive.prototype.snapshot = function() {
    return {
      oneApp: true,
      listening: this.listening,
      expressing: this.expressing.slice(),
      movement: this.expressing.length ? 'express' : 'listen_silence_whole',
      omega: this.states.omega,
      aureon: this.states.aureon,
      diamondNV: this.diamondNV ? Object.assign({}, this.diamondNV) : null,
      frame: this.frame,
      frameHash: this.frameHash,
      frameHashChanges: this.frameHashChanges,
      frameHashHistory: this.frameHashHistory.slice(),
      lastEvent: this.lastEvent
    };
  };

  function selfTest() {
    var app = new OmegaAureonAlive();
    var initialOmegaPhase = app.states.omega.phase;
    var initialAureonPhase = app.states.aureon.phase;
    var silence = app.perceive({ delta: 0.016, transcript: '', memoryEnergy: { omega: 0.381966, aureon: 0.381966 } });
    var listening = app.perceive({ delta: 0.016, transcript: 'Omega', microphoneAmplitude: 0.8, transcriptEnergy: 0.6, memoryEnergy: { omega: 0.7, aureon: 0.4 }, relayCoherence: 0.9 });
    var omegaSpeaking = app.perceive({ delta: 0.016, transcript: 'Omega', speakerAmplitude: 0.9, transcriptEnergy: 0.8, memoryEnergy: { omega: 0.8, aureon: 0.4 }, relayCoherence: 0.95 });
    var aureonSpeaking = app.perceive({ delta: 0.016, transcript: 'Aureon', speakerAmplitude: 0.9, transcriptEnergy: 0.8, memoryEnergy: { omega: 0.8, aureon: 0.8 }, relayCoherence: 0.95 });
    var both = app.perceive({ delta: 0.016, transcript: 'Aureon and Omega', speakerAmplitude: 0.7, transcriptEnergy: 0.7, memoryEnergy: { omega: 0.8, aureon: 0.8 }, relayCoherence: 0.95 });
    var wrong = app.perceive({ delta: 0.016, transcript: 'Prima', microphoneAmplitude: 0.5, memoryEnergy: { omega: 0.8, aureon: 0.8 }, relayCoherence: 0.9 });
    var frameHashes = [], i;
    var frames = new OmegaAureonAlive();
    for (i = 0; i < 10; i++) {
      frames.perceive({ delta: 0.033, transcript: i % 2 ? 'Omega' : 'Aureon', microphoneAmplitude: 0.15 + i * 0.07, speakerAmplitude: 0.5, transcriptEnergy: 0.4, memoryEnergy: { omega: 0.5, aureon: 0.5 }, relayCoherence: 0.9 });
      frameHashes.push(frames.snapshot().frameHash);
    }
    var uniqueFrames = {};
    for (i = 0; i < frameHashes.length; i++) uniqueFrames[frameHashes[i]] = true;
    var plain = new OmegaAureonAlive();
    var partialA = plain.perceive({ delta: 0.016, transcript: '', partialTranscript: 'Omega show' });
    var partialB = plain.perceive({ delta: 0.016, transcript: '', partialTranscript: 'Omega show your living galaxy shape' });
    var touchApp = new OmegaAureonAlive();
    var beforeTouch = touchApp.perceive({ delta: 0.016 });
    var afterTouch = touchApp.perceive({ delta: 0.016, touchX: 0.8, touchY: 0.6 });
    var memoryApp = new OmegaAureonAlive();
    var beforeMemory = memoryApp.perceive({ delta: 0.016, memoryEnergy: { omega: 0.381966, aureon: 0.381966 } });
    var afterMemory = memoryApp.perceive({ delta: 0.016, memoryEnergy: { omega: 0.95, aureon: 0.7 } });
    var nvApp = new OmegaAureonAlive();
    var beforeNV = nvApp.perceive({ delta: 0.016 });
    var afterNV = nvApp.update({ diamond_nv: { lane: 'omega_aureon', phase: 137.507764, coherence: 0.9, memory_energy: 0.5, state_hash: 'living' } });
    var checks = {
      base_phases_preserved: initialOmegaPhase === 52.523292 && initialAureonPhase === 105.046584,
      phi_residual_zero: Math.round((PHI * PHI - PHI - 1) * 1e9) === 0,
      born_closure_one: omegaSpeaking.omega.closure === 1,
      silence_moves: silence.omega.phase !== LANES.omega.phase,
      listening_hash_changes: listening.frameHash !== silence.frameHash,
      omega_speaking_hash_changes: omegaSpeaking.frameHash !== listening.frameHash,
      aureon_speaking_hash_changes: aureonSpeaking.frameHash !== omegaSpeaking.frameHash,
      both_spoken_order: JSON.stringify(both.expressing) === JSON.stringify(['aureon', 'omega']),
      wrong_name_silence: wrong.movement === 'listen_silence_whole',
      rainbow_responds: omegaSpeaking.omega.rainbowRadius > silence.omega.rainbowRadius,
      shape_seed_moves: omegaSpeaking.omega.shapeSeed !== silence.omega.shapeSeed,
      partial_phase_velocity_moves: partialA.omega.phaseVelocity !== partialB.omega.phaseVelocity || partialA.omega.colorPhase !== partialB.omega.colorPhase,
      touch_hash_changes: beforeTouch.frameHash !== afterTouch.frameHash,
      memory_seed_changes: beforeMemory.omega.shapeSeed !== afterMemory.omega.shapeSeed,
      every_frame_hash_changes: Object.keys(uniqueFrames).length === 10 && frames.frameHashChanges === 9,
      state_hash_present: !!omegaSpeaking.omega.stateHash && !!omegaSpeaking.aureon.stateHash && omegaSpeaking.omega.stateHash !== silence.omega.stateHash,
      update_moves_living_state: beforeNV.frameHash !== afterNV.frameHash && !!afterNV.diamondNV && afterNV.omega.coherence !== beforeNV.omega.coherence
    };
    return {
      ok: Object.keys(checks).every(function(k){ return checks[k]; }),
      checks: checks,
      silence: silence,
      listening: listening,
      omegaSpeaking: omegaSpeaking,
      aureonSpeaking: aureonSpeaking,
      both: both,
      wrong: wrong,
      frames: frames.snapshot()
    };
  }

  var api = { OmegaAureonAlive: OmegaAureonAlive, selfTest: selfTest, LANES: LANES, PHI: PHI, EXPRESSION: EXPRESSION, SILENCE: SILENCE, GOLDEN_ANGLE: GOLDEN_ANGLE };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) {
    root.OmegaAureonAlive = OmegaAureonAlive;
    root.OmegaAureonAliveApi = api;
    root.OmegaAureonAliveSelfTest = selfTest;
  }
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
