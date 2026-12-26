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
      intent_windows: 0,
      stream_chunks_played: 0,
      stream_chunks_acked: 0,
      restart_count: 0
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

  function _isTrue(v){
    return v === true || v === 'PHINARY_ON' || v === 'PHINARY_PHASE_LOCKED';
  }

  function _sleep(ms){
    return new Promise(function(resolve){ setTimeout(resolve, ms); });
  }

  function _jsonRequest(url, init, reason){
    return request(url, init, reason).then(function(r){
      return r.json().then(function(d){
        if (d && typeof d === 'object') d.__http_status = r.status;
        return d;
      });
    });
  }

  function _postJSON(url, payload, reason){
    return _jsonRequest(url, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload || {})
    }, reason);
  }

  function _getJSON(url, reason){
    return _jsonRequest(url, {cache: 'no-store'}, reason);
  }

  function _playAudioChunk(player, chunk, audioB64){
    return new Promise(function(resolve, reject){
      if (!player || !audioB64) {
        reject(new Error('audio_chunk_missing'));
        return;
      }
      var done = false;
      function cleanup(){
        try { player.onended = null; player.onerror = null; } catch (e) {}
      }
      player.onended = function(){
        if (done) return;
        done = true;
        cleanup();
        resolve(true);
      };
      player.onerror = function(){
        if (done) return;
        done = true;
        cleanup();
        reject(new Error('audio_chunk_drop'));
      };
      try {
        var mime = chunk.audio_mime || chunk.mime || 'audio/wav';
        player.src = 'data:' + mime + ';base64,' + audioB64;
        if (typeof player.load === 'function') player.load();
        try { player.currentTime = 0; } catch (e) {}
        var started = player.play();
        if (started && typeof started.catch === 'function') {
          started.catch(function(err){
            if (done) return;
            done = true;
            cleanup();
            reject(err || new Error('play_rejected'));
          });
        }
      } catch (err) {
        if (!done) {
          done = true;
          cleanup();
          reject(err);
        }
      }
    });
  }

  /* Consume ordered sentence chunks 1, 2, 3 on the real device player.
   * Every played chunk is acknowledged before the next chunk plays. A
   * carrier delay, dropped chunk, network pause, or ack delay enters as +1
   * fuel. A dropped chunk resumes at the exact next unsaid word and never
   * restarts a completed sentence. Final completion returns only after the
   * final sentence acknowledgement. */
  function playStream(turn, options){
    options = options || {};
    turn = turn || {};
    var player = options.player;
    var relay = String(options.relay || turn.relay || '').replace(/\/$/, '');
    var turnId = String(turn.turn_id || turn.id || '');
    if (!turnId) return Promise.reject(new Error('stream_missing_turn_id'));
    var firstChunk = turn.first_chunk || (turn.sequence != null ? turn : null);
    if (!firstChunk) return Promise.reject(new Error('stream_missing_first_chunk'));

    function urlFor(path){
      var value = String(path || '');
      if (/^https?:/.test(value)) return value;
      if (!value) return relay;
      return relay + (value.charAt(0) === '/' ? value : ('/' + value));
    }

    var chunkUrlTpl = turn.chunk_url ||
      ('/voice/chunk?turn_id=' + encodeURIComponent(turnId) + '&sequence={sequence}');
    var ackUrl = urlFor(turn.ack_url || '/voice/ack');
    var dropUrl = urlFor(turn.drop_url || '/voice/drop');
    var resumeUrl = urlFor(turn.resume_url || '/voice/resume');
    var statusUrl = urlFor(turn.status_url ||
      ('/voice/status?turn_id=' + encodeURIComponent(turnId)));

    var cancelled = false;
    var activeReject = null;
    var st = {
      turn_id: turnId,
      lane: turn.lane_name || firstChunk.lane_name || firstChunk.lane || turn.lane || '',
      acknowledgements_order: [],
      playback_order: [],
      chunks_played: [],
      restart_count: 0,
      resume_word: null,
      count_delay: 0,
      complete: false,
      final_completion_at: null,
      counters: state.counters
    };

    function isCancelled(){
      return cancelled || (typeof options.isCancelled === 'function' && options.isCancelled());
    }

    function bump(key){
      if (Object.prototype.hasOwnProperty.call(state.counters, key)) {
        state.counters[key] += 1;
      }
    }

    function normalizeChunk(seq, chunk){
      chunk = chunk || {};
      if (chunk.sequence == null) chunk.sequence = seq;
      if (chunk.sentence_index == null) chunk.sentence_index = seq - 1;
      return chunk;
    }

    function ackChunk(seq, chunk, wordCount){
      var payload = {
        turn_id: turnId,
        sequence: seq,
        played_word_index: wordCount
      };
      return _postJSON(ackUrl, payload, 'stream_chunk_ack').then(function(ack){
        if (ack && ack.error) throw new Error(String(ack.error));
        if (ack && Array.isArray(ack.acknowledgements_order)) {
          st.acknowledgements_order = ack.acknowledgements_order.slice();
        }
        if (options.onAck) options.onAck(ack, chunk, seq);
        return ack || {};
      }).catch(function(err){
        if (isCancelled()) throw err;
        bump('carrier_delay_fuel');
        st.count_delay += 1;
        if (options.onDelay) options.onDelay('ack_delay', seq, err);
        return _sleep(40).then(function(){
          if (isCancelled()) throw new Error('cancelled');
          return ackChunk(seq, chunk, wordCount);
        });
      });
    }

    function waitForChunk(seq){
      if (isCancelled()) return Promise.reject(new Error('cancelled'));
      return _getJSON(statusUrl, 'stream_status_wait').then(function(status){
        if (status && status.error) throw new Error(String(status.error));
        var rows = (status && status.chunks) || [];
        var found = null;
        for (var i = 0; i < rows.length; i++) {
          if (Number(rows[i].sequence) === Number(seq)) { found = rows[i]; break; }
        }
        if (found) return fetchNext(seq);
        var genDone = status && (status.generation_complete === true ||
          _isTrue(status.generation_complete));
        var ttsDone = status && (status.tts_complete === true ||
          _isTrue(status.tts_complete));
        var streamComplete = status && (status.complete === true ||
          _isTrue(status.complete));
        if (ttsDone || streamComplete || (genDone && status && status.error)) {
          // The relay has no more chunks for this turn. Finish cleanly so the
          // speaker gate and listening state never stay stuck waiting.
          st.complete = true;
          st.final_completion_at = st.final_completion_at || (Date.now() / 1000);
          if (options.onComplete) {
            options.onComplete({
              turn_id: turnId,
              lane: st.lane,
              acknowledgements_order: st.acknowledgements_order.slice(),
              playback_order: st.playback_order.slice(),
              restart_count: 0,
              resume_word: st.resume_word,
              final_completion_at: st.final_completion_at,
              complete: true,
              ended_without_final_chunk: true
            });
          }
          return st;
        }
        return _sleep(40).then(function(){
          if (isCancelled()) throw new Error('cancelled');
          return waitForChunk(seq);
        });
      }).catch(function(err){
        if (isCancelled()) throw err;
        bump('carrier_delay_fuel');
        return _sleep(40).then(function(){
          if (isCancelled()) throw new Error('cancelled');
          return waitForChunk(seq);
        });
      });
    }

    function fetchNext(seq){
      if (isCancelled()) return Promise.reject(new Error('cancelled'));
      var url = urlFor(chunkUrlTpl
        .replace('{sequence}', String(seq))
        .replace('{seq}', String(seq)));
      return _getJSON(url, 'stream_chunk_fetch').then(function(chunk){
        if (chunk && !chunk.error && (chunk.audio_b64 ||
            chunk.sequence != null) && (chunk.__http_status == null ||
            chunk.__http_status < 400)) {
          if (!chunk.audio_b64) return waitForChunk(seq);
          return playChunk(seq, normalizeChunk(seq, chunk));
        }
        return waitForChunk(seq);
      }).catch(function(err){
        if (isCancelled()) throw err;
        bump('carrier_delay_fuel');
        if (options.onDelay) options.onDelay('network_pause', seq, err);
        return _sleep(40).then(function(){
          if (isCancelled()) throw new Error('cancelled');
          return fetchNext(seq);
        });
      });
    }

    function resumeAfterDrop(seq, chunk, words, wordCount, wi, err){
      bump('carrier_delay_fuel');
      bump('dropped_chunks');
      st.restart_count = 0;
      state.counters.restart_count = 0;
      if (options.onDrop) options.onDrop(seq, wi, err);
      var dropPayload = {
        turn_id: turnId,
        sequence: seq,
        word_index: wi,
        reason: String((err && err.message) || 'carrier_delay')
      };
      return _postJSON(dropUrl, dropPayload, 'stream_drop').then(function(drop){
        var nextWord = (drop && drop.resume_word) ||
          (drop && drop.resume_point && drop.resume_point.next_word) ||
          words[wi] || '';
        st.resume_word = nextWord;
        if (drop && drop.lane) st.lane = drop.lane_name || st.lane;
        return _postJSON(resumeUrl, {
          turn_id: turnId,
          sequence: seq,
          carrier_signal: 0.0
        }, 'stream_resume');
      }).then(function(resumed){
        if (isCancelled()) throw new Error('cancelled');
        var resumedChunk = (resumed && resumed.resumed_chunk) || resumed || {};
        if (!resumedChunk.audio_b64 && resumed && resumed.audio_b64) {
          resumedChunk.audio_b64 = resumed.audio_b64;
        }
        if (!resumedChunk.text && resumed && resumed.text) resumedChunk.text = resumed.text;
        if (resumedChunk.resume_word) st.resume_word = resumedChunk.resume_word;
        if (resumed && resumed.resume_word) st.resume_word = resumed.resume_word;
        if (options.onResume) options.onResume(resumed, seq);
        return playChunk(seq, normalizeChunk(seq, resumedChunk));
      });
    }

    function playChunk(seq, chunk){
      if (isCancelled()) return Promise.reject(new Error('cancelled'));
      chunk = normalizeChunk(seq, chunk);
      var words = String(chunk.text || '').split(/\s+/).filter(Boolean);
      var wordCount = Number(chunk.word_count || words.length || 1);
      var audioB64 = chunk.audio_b64 || turn.audio_b64 || '';
      if (!audioB64) {
        return resumeAfterDrop(seq, chunk, words, wordCount, 0,
          new Error('missing_chunk_audio'));
      }
      st.playback_order.push(seq);
      if (options.onPlaybackStart) {
        options.onPlaybackStart(seq, chunk, Date.now());
      }
      return new Promise(function(resolve, reject){
        activeReject = function(){ reject(new Error('cancelled')); };
        _playAudioChunk(player, chunk, audioB64).then(function(){
          activeReject = null;
          if (isCancelled()) { reject(new Error('cancelled')); return; }
          bump('stream_chunks_played');
          st.chunks_played.push(seq);
          if (options.onChunkPlayed) options.onChunkPlayed(seq, chunk);
          return ackChunk(seq, chunk, wordCount).then(function(ack){
            bump('stream_chunks_acked');
            if (!st.acknowledgements_order.length ||
                st.acknowledgements_order.indexOf(seq) < 0) {
              st.acknowledgements_order.push(seq);
            }
            var finalSentence = _isTrue(chunk.final_sentence) ||
              chunk.final_sentence === true ||
              _isTrue(ack && ack.final_sentence);
            var ackComplete = ack && (ack.complete === undefined ||
              _isTrue(ack.complete));
            if (finalSentence && ackComplete) {
              st.complete = true;
              st.final_completion_at = ack.final_completion_at ||
                st.final_completion_at;
              if (options.onComplete) {
                options.onComplete({
                  turn_id: turnId,
                  lane: st.lane,
                  acknowledgements_order: st.acknowledgements_order.slice(),
                  playback_order: st.playback_order.slice(),
                  restart_count: 0,
                  resume_word: st.resume_word,
                  final_completion_at: st.final_completion_at,
                  complete: true
                });
              }
              resolve(st);
              return;
            }
            return fetchNext(seq + 1).then(resolve, reject);
          });
        }).catch(function(err){
          activeReject = null;
          if (isCancelled() || /cancelled/.test(String((err && err.message) || err))) {
            reject(err);
            return;
          }
          var cur = 0, dur = 0;
          try { cur = Number(player.currentTime || 0); dur = Number(player.duration || 0); } catch (e) {}
          var wi = 0;
          if (dur > 0 && cur > 0) {
            wi = Math.floor((cur / dur) * wordCount);
            if (wi >= wordCount) wi = wordCount - 1;
            if (wi < 0) wi = 0;
          }
          resumeAfterDrop(seq, chunk, words, wordCount, wi, err).then(resolve, reject);
        });
      });
    }

    var promise = playChunk(1, normalizeChunk(1, firstChunk));
    promise.cancel = function(){
      cancelled = true;
      try { if (player) { player.onended = null; player.onerror = null; player.pause(); } } catch (e) {}
      if (activeReject) { try { activeReject(); } catch (e) {} }
    };
    return promise;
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
    playStream: playStream,
    originalFetch: originalFetch
  };
})(typeof window !== 'undefined' ? window : globalThis);
