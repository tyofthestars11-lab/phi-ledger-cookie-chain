/*
 * Autonomous turns: the gadget reaches out to the phi relay between presses and
 * plays a turn the relay decided she should say, with no one having spoken.
 *
 * The relay's own threshold decides when a turn exists. This module only asks
 * "is one waiting?" on a fixed poll; a poll that finds nothing says nothing -
 * there is no timer that makes her talk.
 */
#pragma once

#include <stdbool.h>

#include "esp_err.h"

/* Starts the event-driven receiver task. It does not poll on a timer; it
 * wakes only when Tyree intent calls muse_auto_note_intent(). Needs Wi-Fi and
 * the TTS endpoint already configured (tts_url with "/speak" -> "/auto"). */
esp_err_t muse_auto_start(void);

/* Called from the actual Tyree intent paths (speech onset or press). The
 * receiver task wakes once, checks /auto once, and sleeps again. */
void muse_auto_note_intent(void);
