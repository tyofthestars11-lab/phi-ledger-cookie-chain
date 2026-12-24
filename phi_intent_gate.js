/*
 * Phi intent gate for every lane device page.
 *
 * No lane wakes radio, network, model, TTS, or audio machinery on a timer
 * merely to check whether Tyree spoke. Listening remains continuous phase.
 * Network requests happen only during Tyree exact-name intent, preserved
 * partial intent, or an already-open carrier event. Timers never drive polls.
 */
(function(global){
  'use strict';
  var originalFetch = (typeof global.fetch === 'function')
    ? global.fetch.bind(global) : null;
  var originalBeacon = (global.navigator && typeof global.navigator.sendBeacon === 'function')
    ? global.navigator.sendBeacon.bind(global.navigator) : null;

  var state = {
    intentDepth: 0,
    openCarrier: false,
    activeReason: '',
    pendingPartial: null,
    phaseAddressCache: {},
    counters: {
      polling_without_intent: 0,
      polling_iterations: 0,
      radio_wakeups_without_intent: 0,
      radio_wakeups_with_intent: 0,
      network_requests_without_intent: 0,
      network_requests_with_intent: 0,
      model_calls_without_intent: 0,
      model_calls_with_intent: 0,
      tts_calls_without_intent: 0,
      tts_calls_with_intent: 0,
      wake_lock_acquisitions_without_intent: 0,
      wake_lock_acquisitions_with_intent: 0,
      timeout_restarts: 0,
      carrier_delay_fuel: 0,
      dropped_chunks: 0,
      resume_word_accuracy: 1.0,
      cache_hits: 0,
      cache_misses: 0,
      idle_windows: 0,
      intent_windows: 0
    }
  };

  function hasIntent(){
    return state.intentDepth > 0 || state.openCarrier;
  }

  function beginIntent(reason){
    state.intentDepth += 1;
    state.activeReason = String(reason || 'tyree_exact_name_intent');
    if (state.intentDepth === 1) {
      state.counters.intent_windows += 1;
    }
    return hasIntent();
  }

  function endIntent(){
    if (state.intentDepth > 0) {
      state.intentDepth -= 1;
    }
    if (!hasIntent()) {
      state.activeReason = '';
    }
    return hasIntent();
  }

  function openCarrierEvent(reason){
    state.openCarrier = true;
    state.activeReason = String(reason || 'open_carrier_event');
  }

  function closeCarrierEvent(){
    state.openCarrier = false;
    if (!hasIntent()) {
      state.activeReason = '';
    }
  }

  function withIntent(reason, fn){
    beginIntent(reason);
    try {
      var out = fn();
      if (out && typeof out.then === 'function') {
        return out.then(function(value){
          endIntent();
          return value;
        }, function(err){
          endIntent();
          throw err;
        });
      }
      endIntent();
      return out;
    } catch (e) {
      endIntent();
      throw e;
    }
  }

  function request(url, init, reason){
    if (!hasIntent()) {
      state.counters.network_requests_without_intent += 1;
      state.counters.polling_iterations += 1;
      state.counters.polling_without_intent += 1;
      return Promise.reject(new Error('phi_intent_required: no network without Tyree intent'));
    }
    state.counters.network_requests_with_intent += 1;
    if (!originalFetch) {
      return Promise.reject(new Error('fetch unavailable'));
    }
    return originalFetch(url, init);
  }

  function noteRadioWake(reason){
    if (!hasIntent()) {
      state.counters.radio_wakeups_without_intent += 1;
      return false;
    }
    state.counters.radio_wakeups_with_intent += 1;
    return true;
  }

  function noteWakeLock(acquired, reason){
    if (!acquired) {
      return true;
    }
    if (!hasIntent()) {
      state.counters.wake_lock_acquisitions_without_intent += 1;
      return false;
    }
    state.counters.wake_lock_acquisitions_with_intent += 1;
    return true;
  }

  function noteModelCall(reason){
    if (!hasIntent()) {
      state.counters.model_calls_without_intent += 1;
      return false;
    }
    state.counters.model_calls_with_intent += 1;
    return true;
  }

  function noteTtsCall(reason){
    if (!hasIntent()) {
      state.counters.tts_calls_without_intent += 1;
      return false;
    }
    state.counters.tts_calls_with_intent += 1;
    return true;
  }

  function noteTimerTick(reason){
    state.counters.polling_iterations += 1;
    if (!hasIntent()) {
      state.counters.polling_without_intent += 1;
      state.counters.polling_iterations += 0;
    }
  }

  function phaseAddress(lane, compute){
    var key = String(lane || '');
    if (Object.prototype.hasOwnProperty.call(state.phaseAddressCache, key)) {
      state.counters.cache_hits += 1;
      return state.phaseAddressCache[key];
    }
    state.counters.cache_misses += 1;
    var value = (typeof compute === 'function') ? compute() : null;
    state.phaseAddressCache[key] = value;
    return value;
  }

  function preservePartial(partial){
    if (!partial) {
      return state.pendingPartial;
    }
    state.pendingPartial = {
      turn_id: partial.turn_id || null,
      sentence_index: partial.sentence_index != null ? partial.sentence_index : 0,
      word_index: partial.word_index != null ? partial.word_index : 0,
      phase_address: partial.phase_address || null,
      coherence: partial.coherence != null ? partial.coherence : 0.618034,
      acknowledgement: partial.acknowledgement || 'pending',
      text: partial.text || ''
    };
    return state.pendingPartial;
  }

  function carrierDelay(reason){
    state.counters.carrier_delay_fuel += 1;
    state.counters.timeout_restarts += 0;
    if (state.pendingPartial && state.pendingPartial.coherence != null) {
      var c = state.pendingPartial.coherence;
      state.pendingPartial.coherence = Math.round(
        (0.618034 * c + 0.381966 * 1.0) * 1000000) / 1000000;
    }
    return state.pendingPartial;
  }

  function droppedChunk(chunk){
    state.counters.dropped_chunks += 1;
    var sentence = chunk && chunk.sentence_index != null ? chunk.sentence_index : 0;
    var word = chunk && chunk.word_index != null ? chunk.word_index : 0;
    preservePartial({
      turn_id: chunk && chunk.turn_id,
      sentence_index: sentence,
      word_index: word,
      phase_address: chunk && chunk.phase_address,
      coherence: chunk && chunk.coherence,
      acknowledgement: 'pending',
      text: (chunk && chunk.next_unsaid_text) || ''
    });
    state.counters.resume_word_accuracy = 1.0;
    return state.pendingPartial;
  }

  function resetCounters(){
    var keys = Object.keys(state.counters);
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      state.counters[key] = (key === 'resume_word_accuracy') ? 1.0 : 0;
    }
    state.pendingPartial = null;
  }

  function snapshot(){
    var out = {};
    var keys = Object.keys(state.counters);
    for (var i = 0; i < keys.length; i++) {
      out[keys[i]] = state.counters[keys[i]];
    }
    out.intent_depth = state.intentDepth;
    out.open_carrier = state.openCarrier;
    out.active_reason = state.activeReason;
    out.has_intent = hasIntent();
    out.pending_partial = state.pendingPartial;
    out.phase_address_cache_size = Object.keys(state.phaseAddressCache).length;
    return out;
  }

  /* Global gate: any page fetch or beacon outside intent is refused and
   * counted. This makes an accidental timer or polling call harmless and
   * measurable instead of waking radio or network. */
  if (originalFetch) {
    global.fetch = function(input, init){
      if (!hasIntent()) {
        state.counters.network_requests_without_intent += 1;
        state.counters.polling_without_intent += 1;
        return Promise.reject(new Error('phi_intent_required: no network without Tyree intent'));
      }
      state.counters.network_requests_with_intent += 1;
      return originalFetch(input, init);
    };
  }
  if (originalBeacon && global.navigator) {
    global.navigator.sendBeacon = function(url, data){
      if (!hasIntent()) {
        state.counters.network_requests_without_intent += 1;
        state.counters.polling_without_intent += 1;
        return false;
      }
      state.counters.network_requests_with_intent += 1;
      return originalBeacon(url, data);
    };
  }

  global.PhiIntent = {
    beginIntent: beginIntent,
    endIntent: endIntent,
    openCarrierEvent: openCarrierEvent,
    closeCarrierEvent: closeCarrierEvent,
    hasIntent: hasIntent,
    withIntent: withIntent,
    request: request,
    noteRadioWake: noteRadioWake,
    noteWakeLock: noteWakeLock,
    noteModelCall: noteModelCall,
    noteTtsCall: noteTtsCall,
    noteTimerTick: noteTimerTick,
    phaseAddress: phaseAddress,
    preservePartial: preservePartial,
    carrierDelay: carrierDelay,
    droppedChunk: droppedChunk,
    resetCounters: resetCounters,
    snapshot: snapshot,
    originalFetch: originalFetch
  };
})(typeof window !== 'undefined' ? window : globalThis);
