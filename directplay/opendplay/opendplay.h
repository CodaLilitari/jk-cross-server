/* OpenDPlay. See LICENSE, LICENSE-ADDENDUM.md and NOTICE. */
#ifndef OPENDPLAY_H
#define OPENDPLAY_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ODP_MAX_PLAYERS 32
#define ODP_MAX_DATA 4096
#define ODP_ALL_PLAYERS 0u
#define ODP_JOIN_DISABLED 0x20u
#define ODP_PASSWORD_REQUIRED 0x400u

typedef struct odp_context odp_context;

typedef struct odp_session
{
    uint8_t application[16]; /* GUID bytes in Windows memory order */
    uint8_t instance[16];
    uint16_t name[96];
    uint32_t flags;
    uint32_t max_players;
    uint32_t num_players;
    uint32_t user[4];
} odp_session;

typedef struct odp_player
{
    uint32_t id;
    uint16_t name[32];
} odp_player;

typedef enum odp_result
{
    ODP_PENDING = 1,
    ODP_OK = 0,
    ODP_E_ARGUMENT = -1,
    ODP_E_STATE = -2,
    ODP_E_IO = -3,
    ODP_E_TIMEOUT = -4,
    ODP_E_PASSWORD = -5,
    ODP_E_FULL = -6,
    ODP_E_REFUSED = -7,
    ODP_E_PROTOCOL = -8,
    ODP_E_NO_PLAYER = -9
} odp_result;

typedef enum odp_event_kind
{
    ODP_IDLE = 0,
    ODP_DATA,
    ODP_PLAYER_JOINED,
    ODP_PLAYER_LEFT,
    ODP_SESSION_LOST
} odp_event_kind;

typedef struct odp_event
{
    uint32_t player;
    uint32_t recipient; /* one of our own players, or ODP_ALL_PLAYERS */
    size_t size;
    uint8_t data[ODP_MAX_DATA];
} odp_event;

/* One single-threaded context per machine in a session. No worker thread or
 * shared state. Close after use or a failed join. All strings are NUL-terminated
 * UTF-16 in host byte order. Player names and passwords hold up to 31 units. */
odp_context* odp_create(void);
void odp_close(odp_context* ctx);

/* Call repeatedly with a numeric IPv4 address and an application GUID.
 * Returns 1 with a current session, 0 while searching, or a negative error.
 * A network without a route to the address counts as searching. */
int odp_find(odp_context* ctx, const char* ipv4, const uint8_t application[16], odp_session* session);

/* Start a join using the instance returned by odp_find on this context.
 * A NULL or empty password requests a game without a password. If start
 * returns ODP_OK, call odp_join_poll until it returns ODP_OK with the local
 * player ID, or a negative error. ODP_PENDING means it needs another poll.
 * Close the context to cancel. The join deadline is five seconds.
 * By ODP_OK the others have been told about the local player, except those whose
 * machine does not answer. The caller can load a level then without polling. */
int odp_join_start(odp_context* ctx, const uint8_t instance[16],
                   const uint16_t* password, const uint16_t* name);
int odp_join_poll(odp_context* ctx, uint32_t* id);

/* Blocking convenience wrapper. Other peers must keep polling. */
int odp_join(odp_context* ctx, const uint8_t instance[16], const uint16_t* password,
             const uint16_t* name, uint32_t* id);
int odp_host(odp_context* ctx, const odp_session* session, const uint16_t* password,
             const uint16_t* name, uint32_t* id);

/* Update host metadata for subsequent discovery and join requests. */
int odp_update(odp_context* ctx, const odp_session* session);

/* The count includes the local user, excludes system players, and can exceed
 * capacity but not ODP_MAX_PLAYERS. Pass NULL and zero to count without copying. */
size_t odp_players(const odp_context* ctx, odp_player* players, size_t capacity);

/* True for a recent application ID superseded at the same IP and TCP port,
 * in our initial roster or when the host introduces a replacement peer.
 * Tracks up to ODP_MAX_PLAYERS such IDs. Current and unknown IDs return false. */
int odp_is_previous_player(const odp_context* ctx, uint32_t id);

/* Unreliable peer datagrams. ODP_ALL_PLAYERS excludes the sender. */
int odp_send(odp_context* ctx, uint32_t to, const void* data, size_t size);

/* A host can have more players of its own, for example to stand in for people
 * who reach the game over another transport. They share its sockets. Guests
 * send each broadcast only once to the host's machine. The session's
 * max_players includes them. The player made by odp_host cannot be removed.
 * Our own additions and removals cause no events. */
int odp_add_player(odp_context* ctx, const uint16_t* name, uint32_t* id);
int odp_remove_player(odp_context* ctx, uint32_t id);

/* Like odp_send, from one of our own players. */
int odp_send_from(odp_context* ctx, uint32_t sender, uint32_t to, const void* data, size_t size);

/* Call regularly even when not sending. Drain until ODP_IDLE. The initial
 * roster is available via odp_players immediately after a successful join. */
odp_event_kind odp_poll(odp_context* ctx, odp_event* event);

#ifdef __cplusplus
}
#endif
#endif
