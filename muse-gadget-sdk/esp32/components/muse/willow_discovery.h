/*
 * Relay discovery for Willow OS on the AIPI Lite.
 *
 * The relay can move if the PC's Wi-Fi address changes. The device first asks
 * UDP port 8089 by broadcast and by multicast 224.0.0.1 (the same probe the
 * R1 app uses), so it does not rely on a fixed address. If that fails, it
 * tries the saved address, then a local subnet scan on port 8088. A found
 * relay is saved as a cache for the next boot.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>

/* Return the discovered relay base URL, for example http://<relay-host>:8088,
 * with no trailing slash. Uses a short cache; call
 * willow_discovery_invalidate() when a request to the relay fails so the next
 * call discovers it again. */
bool willow_discovery_base(char *out, size_t cap);

/* Forget the cached relay base so the next call runs discovery again. */
void willow_discovery_invalidate(void);
