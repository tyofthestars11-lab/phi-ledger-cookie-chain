/*
 * Willow OS push-to-talk: one recorded voice note goes to Willow's relay,
 * which transcribes it locally, answers, and returns speech to play.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/*
 * Sends 16 kHz mono PCM to <relay>/voice and streams the reply audio to the
 * speaker in small chunks (no large reply buffer). The recording buffer
 * (*pcm_ptr) is freed after upload. On success returns true with *played_frames
 * and the caption text. On failure returns false and puts a short screen
 * message in why; the caller still owns and frees the recording buffer.
 */
bool willow_talk_turn(int16_t **pcm_ptr, size_t frames,
                      char *caption, size_t caption_cap,
                      size_t *played_frames,
                      char *why, size_t why_cap);
