/* OpenDPlay. See LICENSE, LICENSE-ADDENDUM.md and NOTICE.
 *
 * [MC-DPL4CS] sections 2 and 3, TCP/IP peer sessions. A machine owns a
 * system player plus one or more application players. The two unidirectional
 * TCP streams carry management messages. Game datagrams travel peer to peer.
 */
#if defined(__APPLE__) && !defined(_DARWIN_C_SOURCE)
#define _DARWIN_C_SOURCE
#endif
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#include "opendplay.h"

#include "socket_compat.h"
#include <stdlib.h>

enum
{
    DP_ENUM_REPLY = 1, DP_ENUM = 2, DP_REQUEST_ID = 5, DP_ID_REPLY = 7,
    DP_CREATE = 8, DP_DELETE = 11, DP_JOIN = 19, DP_PING = 22, DP_PONG = 23,
    DP_DEAD = 24, DP_REFUSE = 36, DP_ROSTER = 41, DP_FORWARD = 46, DP_ACK = 47
};

enum
{
    DP_FULL = (int)0x8877014A, DP_BAD_PASSWORD = (int)0x88770154,
    DP_DX5 = 7, DP_DIALECT = 14, DP_PORT = 47624, DP_HEADER = 28, DP_CONTROL_SIZE = 16384,
    DP_RECORDS = ODP_MAX_PLAYERS * 2, DP_STREAMS = ODP_MAX_PLAYERS + 4,
    DP_QUIET = 2000 // ms. Less than the five seconds a joiner waits for the host.
};

typedef struct sDpAddress
{
    uint32_t ip; // network byte order
    uint16_t tcp, udp; // host byte order
    uint16_t version;
} tDpAddress;

typedef struct sDpPlayer
{
    odp_player player;
    uint32_t owner;
    tDpAddress address;
    uint32_t seen, ping;
    uint16_t sourcePort;
    enum { DP_UNCHECKED, DP_CHECKED, DP_REFUSED } listener; // return stream
    uint32_t reserved;
    uint64_t waiting; // one bit per record which must acknowledge it first
    uint64_t unaware; // the same, including those which nobody waits for
    uint32_t announced;
    int bRoster, bSilent; // is owed the roster, missed an acknowledgement
    int repeat; // it may have missed news. 1 until it is heard from, then 2
    uint32_t repeated;
} tDpPlayer;

typedef struct sDpStream
{
    tDpSocket fd;
    tDpAddress address;
    uint32_t activity;
    int bConnecting, bRefused;
    size_t used;
    uint8_t data[DP_CONTROL_SIZE];
} tDpStream;

struct odp_context
{
    tDpSocket listener, datagram, discovery;
    tDpAddress local, host;
    tDpStream rx[DP_STREAMS], tx[DP_STREAMS];
    odp_session session;
    uint16_t password[32];
    uint32_t sessionId, nextId, systemId, playerId, hostId, joiningId;
    uint32_t queryTime, replyTime, joinTime;
    int bHost, bFound, bJoined, error;
    tDpPlayer players[DP_RECORDS];
    uint32_t previous[ODP_MAX_PLAYERS]; // application IDs replaced at the same IP and TCP port
    size_t previousCount;
    struct { odp_event_kind kind; uint32_t id; } pending[ODP_MAX_PLAYERS * 2];
    size_t pendingCount;
    int bQuery, bJoining, bLost;
    int bQueue; // others ask to be admitted
    const tDpStream* joining; // from the machine being admitted
    uint16_t name[32];
};

static uint16_t get16(const uint8_t* p)
{
    return p[0] | (p[1] << 8);
}

static uint32_t get32(const uint8_t* p)
{
    return get16(p) | ((uint32_t)get16(p + 2) << 16);
}

static void put16(uint8_t* p, uint16_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

static void put32(uint8_t* p, uint32_t v)
{
    put16(p, (uint16_t)v);
    put16(p + 2, (uint16_t)(v >> 16));
}

static size_t write_string(uint8_t* p, const uint16_t* s, size_t count)
{
    size_t n = 0;
    while (n + 1 < count && s[n])
    {
        put16(p + n * 2, s[n]);
        n++;
    }
    put16(p + n * 2, 0);
    return (n + 1) * 2;
}

static size_t read_string(const uint8_t* p, size_t bytes, uint16_t* s, size_t count)
{
    for (size_t i = 0; i < count && i < bytes / 2; i++)
    {
        s[i] = get16(p + i * 2);
        if (!s[i]) return (i + 1) * 2;
    }
    return 0;
}

static int same_machine(tDpAddress a, tDpAddress b)
{
    return a.ip == b.ip && a.tcp == b.tcp;
}

// DirectX 5 requests dynamic TCP and UDP ports. The later TCP/IP
// provider advertises its listeners in the DirectPlay range.
static int valid_port(uint16_t port, uint16_t version)
{
    if (version == DP_DX5) return port >= 1024;
    return version == DP_DIALECT && port >= 2300 && port <= 2400;
}

static int valid_address(tDpAddress a)
{
    uint32_t ip = ntohl(a.ip);
    return ip && ip < 0xe0000000 && valid_port(a.tcp, a.version)
        && valid_port(a.udp, a.version);
}

static struct sockaddr_in socket_address(uint32_t ip, uint16_t port)
{
    struct sockaddr_in addr = {0};
#ifdef __APPLE__
    addr.sin_len = sizeof(addr);
#endif
    addr.sin_family = AF_INET;
    addr.sin_port = htons(port);
    addr.sin_addr.s_addr = ip;
    return addr;
}

static int configure(tDpSocket fd, int bStream)
{
    int one = 1;
    if (!nonblocking(fd)) return 0;
    if (bStream)
    {
#ifdef SO_NOSIGPIPE
        if (setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof(one))) return 0;
#endif
        setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, (const char*)&one, sizeof(one));
    }
    else ignore_closed_ports(fd);
    return 1;
}

static tDpSocket bind_port(int type, uint16_t first, uint16_t last, uint16_t* pPort)
{
    tDpSocket fd = socket(AF_INET, type, 0);
    if (fd == DP_INVALID_SOCKET) return DP_INVALID_SOCKET;
    if (configure(fd, type == SOCK_STREAM))
    {
#ifndef _WIN32
        int one = 1;
        if (type == SOCK_STREAM)
            setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
#endif
        for (uint16_t port = first; port <= last; port++)
        {
            struct sockaddr_in addr = socket_address(INADDR_ANY, port);
            if (bind(fd, (struct sockaddr*)&addr, sizeof(addr)) == 0)
            {
                if (pPort) *pPort = port;
                return fd;
            }
            if (!port_busy()) break;
        }
    }
    socket_close(fd);
    return DP_INVALID_SOCKET;
}

odp_context* odp_create(void)
{
    odp_context* s = calloc(1, sizeof(*s));
    if (!s) return NULL;
    if (!sockets_init()) { free(s); return NULL; }
    s->listener = s->datagram = s->discovery = DP_INVALID_SOCKET;
    for (int i = 0; i < DP_STREAMS; ++i)
        s->rx[i].fd = s->tx[i].fd = DP_INVALID_SOCKET;
    return s;
}

static int open_sockets(odp_context* s, int bHost)
{
    s->local.version = DP_DIALECT;
    s->listener = bind_port(SOCK_STREAM, 2300, 2349, &s->local.tcp);
    s->datagram = bind_port(SOCK_DGRAM, 2350, 2400, &s->local.udp);
    s->discovery = bHost ? bind_port(SOCK_DGRAM, DP_PORT, DP_PORT, NULL) : DP_INVALID_SOCKET;
    if (s->listener == DP_INVALID_SOCKET || s->datagram == DP_INVALID_SOCKET || (bHost && s->discovery == DP_INVALID_SOCKET)
        || listen(s->listener, DP_STREAMS) != 0)
    {
        if (s->listener != DP_INVALID_SOCKET) socket_close(s->listener);
        if (s->datagram != DP_INVALID_SOCKET) socket_close(s->datagram);
        if (s->discovery != DP_INVALID_SOCKET) socket_close(s->discovery);
        s->listener = s->datagram = s->discovery = DP_INVALID_SOCKET;
        return 0;
    }
    s->bHost = bHost;
    return 1;
}

static void drop(tDpStream* stream)
{
    if (stream->fd != DP_INVALID_SOCKET) socket_close(stream->fd);
    stream->fd = DP_INVALID_SOCKET;
    stream->used = 0;
    stream->bConnecting = 0;
}

// TCP control connections are unidirectional. Do not reuse a stream
// after the other end has closed it (e.g. a new search on the same port).
static int connected(tDpStream* stream)
{
    if (stream->bConnecting) return 1;
    char byte;
    int n = (int)recv(stream->fd, &byte, 1, MSG_PEEK);
    return n < 0 && socket_pending();
}

static int flush(tDpStream* stream)
{
    if (stream->bConnecting)
    {
        struct pollfd event = {stream->fd, POLLOUT, 0};
        int err;
        tDpSockLen len = sizeof(err);
        // WSAPoll says nothing about a failed attempt before Windows 10 2004.
        int ready = socket_poll(&event, 1, 0);
        if (getsockopt(stream->fd, SOL_SOCKET, SO_ERROR, (char*)&err, &len)) return 0;
        if (err)
        {
            stream->bRefused = err == DP_CONNREFUSED;
            return 0;
        }
        if (ready <= 0) return 1;
        stream->bConnecting = 0;
    }
    if (!stream->used) return 1;
#ifdef MSG_NOSIGNAL
    int flags = MSG_NOSIGNAL;
#else
    int flags = 0;
#endif
    int n = (int)send(stream->fd, (const char*)stream->data, (int)stream->used, flags);
    if (n < 0) return socket_pending();
    stream->used -= n;
    memmove(stream->data, stream->data + n, stream->used);
    stream->activity = now_ms();
    return 1;
}

// Address family and integers are little endian. The port and IPv4
// address are in network order, even on machines with BSD sockaddr_in.
static void write_address(uint8_t* p, uint32_t ip, uint16_t port)
{
    memset(p, 0, 16);
    put16(p, 2);
    put16(p + 2, htons(port));
    memcpy(p + 4, &ip, 4);
}

static void header(odp_context* s, uint8_t* p, int command, size_t size)
{
    put32(p, 0xfab00000u | (uint32_t)size);
    write_address(p + 4, 0, s->local.tcp);
    memcpy(p + 20, "play", 4);
    put16(p + 24, command);
    put16(p + 26, DP_DIALECT);
}

static tDpPlayer* lookup(odp_context* s, uint32_t id)
{
    // ID zero is reserved. Looking it up finds a free record.
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* p = &s->players[i];
        if (p->player.id == id) return p;
    }
    return NULL;
}

static int is_machine(const tDpPlayer* p)
{
    return p->owner && p->player.id == p->owner;
}

static int is_remote(odp_context* s, const tDpPlayer* p)
{
    return is_machine(p) && p->owner != s->systemId;
}

// A host can have several players of its own.
static int is_own(const odp_context* s, const tDpPlayer* p)
{
    return p && p->player.id && p->owner == s->systemId && !is_machine(p);
}

static int num_players(odp_context* s)
{
    int count = 0;
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* p = &s->players[i];
        if (p->player.id && !is_machine(p)) ++count;
    }
    return count;
}

static tDpPlayer* machine(odp_context* s, tDpAddress from)
{
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* p = &s->players[i];
        if (is_remote(s, p) && same_machine(p->address, from)) return p;
    }
    return NULL;
}

static int open_stream(tDpStream* out, tDpAddress to)
{
    struct sockaddr_in addr = socket_address(to.ip, to.tcp);
    out->bRefused = 0;
    out->fd = socket(AF_INET, SOCK_STREAM, 0);
    if (out->fd == DP_INVALID_SOCKET) return 0;
    if (!configure(out->fd, 1))
    {
        drop(out);
        return 0;
    }
    if (connect(out->fd, (struct sockaddr*)&addr, sizeof(addr)) && !socket_pending())
    {
        out->bRefused = socket_error() == DP_CONNREFUSED;
        drop(out);
        return 0;
    }
    out->bConnecting = 1;
    out->address = to;
    out->activity = now_ms();
    return 1;
}

// News can get lost with a stream. If the machine is only cut off for a while,
// introduce_again sees to it once it is back. DX5 machines may well close a
// stream after each message. For them only count what has not been sent.
static void broken(odp_context* s, tDpAddress to, int bUnsent)
{
    tDpPlayer* peer = machine(s, to);
    if (peer && (bUnsent || peer->address.version == DP_DIALECT)) peer->repeat = 1;
}

// Either control() or pump() may finish a pending connection. Remember
// the result on the peer and leave roster changes to the polling loop.
static void failed_stream(odp_context* s, tDpStream* out)
{
    tDpPlayer* p = out->bRefused ? machine(s, out->address) : NULL;
    if (p && p->listener == DP_CHECKED) p->listener = DP_REFUSED;
    broken(s, out->address, out->used != 0);
    drop(out);
}

static int control(odp_context* s, tDpAddress to, int command, uint8_t* packet, size_t size)
{
    tDpStream* out = NULL;
    if (!to.ip || !valid_port(to.tcp, to.version)) return 0;
    for (int i = 0; i < DP_STREAMS; ++i)
    {
        tDpStream* it = &s->tx[i];
        if (it->fd == DP_INVALID_SOCKET) out = it;
        else if (same_machine(to, it->address))
        {
            if (!connected(it)) failed_stream(s, it);
            out = it;
            break;
        }
    }
    if (out && size <= sizeof(out->data) - out->used
        && (out->fd != DP_INVALID_SOCKET || open_stream(out, to)))
    {
        header(s, packet, command, size);
        memcpy(out->data + out->used, packet, size);
        out->used += size;
        if (flush(out)) return 1;
        failed_stream(s, out);
        return 0;
    }
    broken(s, to, 1);
    return 0;
}

static void heard(tDpPlayer* peer)
{
    peer->seen = now_ms();
    peer->bSilent = 0;
    peer->listener = DP_UNCHECKED;
    if (peer->repeat) peer->repeat = 2;
}

static void queue_event(odp_context* s, odp_event_kind kind, uint32_t id)
{
    if (s->pendingCount == ODP_MAX_PLAYERS * 2) return;
    s->pending[s->pendingCount].kind = kind;
    s->pending[s->pendingCount++].id = id;
}

static void remove_player(odp_context* s, uint32_t id)
{
    if (!id || id == s->systemId || id == s->playerId) return;
    if (id == s->joiningId) s->joiningId = 0;
    tDpPlayer* leaving = lookup(s, id);
    if (leaving && is_remote(s, leaving) && leaving->address.udp)
    {
        // A new session on this host may immediately reuse these ports.
        for (int i = 0; i < DP_STREAMS; ++i)
            if (same_machine(s->tx[i].address, leaving->address)) drop(&s->tx[i]);
    }
    if (id == s->hostId && !s->bLost)
    {
        s->bLost = 1;
        queue_event(s, ODP_SESSION_LOST, id);
    }
    for (int i = 0; i < DP_RECORDS; i++)
    {
        tDpPlayer* p = &s->players[i];
        if (p->player.id != id && p->owner != id) continue;
        if (!is_machine(p))
            queue_event(s, ODP_PLAYER_LEFT, p->player.id);
        memset(p, 0, sizeof(*p));
        // It can no longer acknowledge anybody, and the slot may be reused.
        for (int j = 0; j < DP_RECORDS; ++j)
        {
            s->players[j].waiting &= ~(UINT64_C(1) << i);
            s->players[j].unaware &= ~(UINT64_C(1) << i);
        }
    }
}

static uint32_t next_id(odp_context* s)
{
    uint32_t id;
    do
    {
        id = s->sessionId ^ s->nextId++;
    } while (id < 65 || id == UINT32_MAX || lookup(s, id));
    return id;
}

// DPSESSIONDESC2 (80 bytes) followed by the UTF-16 session name. Offsets
// in DirectPlay messages are relative to the 'play' signature at byte 20.
static void description(odp_context* s, uint8_t* p, int players)
{
    put32(p, 80);
    put32(p + 4, s->session.flags);
    memcpy(p + 8, s->session.instance, 16);
    memcpy(p + 24, s->session.application, 16);
    put32(p + 40, s->session.max_players);
    put32(p + 44, players);
    put32(p + 56, s->sessionId);
    for (int i = 0; i < 4; i++)
        put32(p + 64 + i * 4, s->session.user[i]);
}

// The CD provider picks a new port on restart. Closing a stream is normal
// for DX5, and another guest may share the same IP. After a silent spell,
// try once to restore the host's return stream to the original listener.
// Only an explicit refusal can shorten the usual keepalive timeout.
static void check_listener(odp_context* s, tDpPlayer* p)
{
    if (!p->sourcePort || p->listener != DP_UNCHECKED || now_ms() - p->seen <= DP_QUIET)
        return;
    tDpStream* out = NULL;
    for (int i = 0; i < DP_STREAMS; ++i)
    {
        tDpStream* it = &s->tx[i];
        if (it->fd == DP_INVALID_SOCKET) out = it;
        else if (same_machine(it->address, p->address)) return;
    }
    if (!out) return;
    p->listener = DP_CHECKED;
    if (!open_stream(out, p->address) && out->bRefused) p->listener = DP_REFUSED;
}

static void advertise(odp_context* s, tDpAddress to)
{
    uint8_t data[112 + sizeof(s->session.name)] = {0};
    int players = num_players(s);
    // Someone who crashed gets their own place back, even in a full game.
    const tDpPlayer* peer = machine(s, to);
    for (int i = 0; peer && now_ms() - peer->seen > DP_QUIET && i < DP_RECORDS; ++i)
        if (s->players[i].owner == peer->owner && !is_machine(&s->players[i])) --players;
    // A CD game can replace OpenJKDF2 on the same PC but will use a
    // different port. Leave a later provider's timeout alone unless a CD
    // player there needs a place. The next search sees the updated count.
    if (to.version == DP_DX5 && (s->session.flags & 0x40)
        && (unsigned)players >= s->session.max_players)
    {
        for (int i = 0; i < DP_RECORDS; ++i)
        {
            tDpPlayer* p = &s->players[i];
            if (is_remote(s, p) && p->address.version == DP_DIALECT && p->address.ip == to.ip)
                check_listener(s, p);
        }
    }
    description(s, data + 28, players);
    put32(data + 108, 92);
    size_t len = write_string(data + 112, s->session.name, 96);
    control(s, to, DP_ENUM_REPLY, data, 112 + len);
}

static void read_session(odp_context* s, tDpAddress from, const uint8_t* data, size_t size)
{
    if (s->bHost || s->bJoined || s->bJoining || s->host.ip != from.ip || size < 114
        || get32(data + 28) != 80 || get32(data + 108) != 92
        || memcmp(data + 52, s->session.application, 16)) return;
    odp_session game = s->session;
    game.flags = get32(data + 32);
    game.max_players = get32(data + 68);
    game.num_players = get32(data + 72);
    // Peer sessions only. No host migration, secure sessions, multicast,
    // DirectPlay Reliable Protocol, or client/server mode.
    if ((game.flags & ~0x4e1u) || !game.max_players || game.max_players > ODP_MAX_PLAYERS
        || game.num_players > game.max_players
        || !read_string(data + 112, size - 112, game.name, 96)) return;
    memcpy(game.instance, data + 36, 16);
    for (int i = 0; i < 4; i++)
        game.user[i] = get32(data + 92 + 4 * i);
    s->session = game;
    s->host = from;
    s->sessionId = get32(data + 84);
    s->bFound = 1;
    s->replyTime = now_ms();
}

static void write_provider(uint8_t* p, tDpAddress a)
{
    // A player on the host's own machine may have joined through 127.0.0.1.
    // Nobody else can use that. A zero IP stands for the sender's address.
    if (ntohl(a.ip) >> 24 == 127) a.ip = 0;
    write_address(p, a.ip, a.tcp);
    write_address(p + 16, a.ip, a.udp);
}

static int read_provider(tDpAddress* a, const uint8_t* p, uint32_t ip)
{
    if (get16(p) != 2 || get16(p + 16) != 2) return 0;
    a->ip = ip;
    a->tcp = ntohs(get16(p + 2));
    a->udp = ntohs(get16(p + 18));
    return valid_address(*a);
}

// DPLAYI_PACKEDPLAYER. The provider fills in zero IPs from the TCP peer.
static int announce(odp_context* s, tDpAddress to, int command, const tDpPlayer* player)
{
    uint8_t data[48 + 80 + 64 + 64 + 4] = {0};
    uint8_t* p = data + 48;
    size_t nameSize = player->player.name[0] ? write_string(p + 48, player->player.name, 32) : 0;
    put32(data + 32, player->player.id);
    put32(data + 40, 28);
    put32(p, 80 + nameSize);
    put32(p + 4, command == DP_JOIN ? 9 : is_machine(player) ? 5 : 8);
    put32(p + 8, player->player.id);
    put32(p + 12, nameSize);
    put32(p + 20, 32);
    put32(p + 32, player->owner);
    put32(p + 36, 48);
    put32(p + 40, player->address.version);
    write_provider(p + 48 + nameSize, player->address);
    size_t size = 128 + nameSize;
    if (command == DP_JOIN)
    {
        put32(data + 44, size - 20);
        size += write_string(data + size, s->password, 32);
        // Microsoft TCP/IP checks the advertised Reserved1 value here.
        put32(data + size, s->sessionId);
        size += 4;
    }
    if (command == DP_CREATE) size += 6;
    return control(s, to, command, data, size);
}

static int read_player(tDpPlayer* player, const uint8_t* data, size_t size, tDpAddress from, int bForward)
{
    if (size < 128 || get32(data + 40) != 28) return 0;
    const uint8_t* p = data + 48;
    uint32_t shortSize = get32(p + 12);
    uint32_t longSize = get32(p + 16);
    if (shortSize > 64 || longSize > 512 || size < 128 + shortSize + longSize
        || get32(p + 20) != 32 || get32(p + 36) != 48
        || get32(p) != 80 + shortSize + longSize) return 0;
    player->player.id = get32(p + 8);
    player->owner = get32(p + 32);
    if (!player->player.id || !player->owner || player->player.id != get32(data + 32)
        || !!(get32(p + 4) & 1) != is_machine(player)) return 0;
    if (shortSize && read_string(p + 48, shortSize, player->player.name, 32) != shortSize)
        return 0;
    const uint8_t* provider = p + 48 + shortSize + longSize;
    if (bForward)
    {
        uint32_t ip;
        memcpy(&ip, provider + 4, 4);
        if (ip) from.ip = ip;
    }
    uint32_t version = bForward ? get32(p + 40) : from.version;
    if (version != DP_DIALECT && version != DP_DX5) return 0;
    player->address.version = version;
    player->seen = player->ping = now_ms();
    return read_provider(&player->address, provider, from.ip)
        && (bForward || player->address.tcp == from.tcp);
}

// SUPERENUMPLAYERSREPLY uses a compact record, not the packed record above.
// Include names and a one-byte service provider data length.
static void send_roster(odp_context* s, tDpPlayer* joiner)
{
    uint8_t data[DP_CONTROL_SIZE] = {0};
    put32(data + 44, 36);
    put32(data + 48, 116);
    description(s, data + 56, num_players(s));
    size_t pos = 136 + write_string(data + 136, s->session.name, 96);
    put32(data + 36, pos - 20);
    uint32_t count = 0;
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        const tDpPlayer* p = &s->players[i];
        if (!p->player.id || !p->address.udp || p->waiting) continue;
        int bName = p->player.name[0] != 0;
        uint32_t flags = 4;
        if (p->owner == s->systemId) flags |= 8;
        if (is_machine(p)) flags |= p->owner == s->systemId ? 3 : 1;
        // At most 64 records of 117 bytes each.
        put32(data + pos, 16);
        put32(data + pos + 4, flags);
        put32(data + pos + 8, p->player.id);
        put32(data + pos + 12, 4 | bName);
        put32(data + pos + 16, is_machine(p) ? p->address.version : p->owner);
        pos += 20;
        if (bName) pos += write_string(data + pos, p->player.name, 32);
        data[pos++] = 32;
        write_provider(data + pos, p->address);
        pos += 32;
        count++;
    }
    put32(data + 28, count);
    control(s, joiner->address, DP_ROSTER, data, pos);
}

// A Microsoft host can keep scoring a player after it has introduced
// another machine at the same endpoint. Keep one roster's worth of IDs.
static void remember_previous(odp_context* s, uint32_t id)
{
    if (s->previousCount == ODP_MAX_PLAYERS)
    {
        --s->previousCount;
        memmove(s->previous, s->previous + 1, s->previousCount * sizeof(s->previous[0]));
    }
    s->previous[s->previousCount++] = id;
}

static int read_roster(odp_context* s, const uint8_t* data, size_t size)
{
    if (size < 136 || get32(data + 44) != 36 || get32(data + 32)
        || memcmp(data + 64, s->session.instance, 16)
        || memcmp(data + 80, s->session.application, 16)) return 0;
    uint32_t count = get32(data + 28);
    uint32_t offset = get32(data + 36);
    if (!count || count > DP_RECORDS || offset < 116 || offset > size - 20) return 0;
    size_t pos = 20 + offset;
    tDpPlayer records[DP_RECORDS] = {0};
    uint32_t host = 0, users = 0;
    const tDpPlayer* self = NULL;
    for (uint32_t i = 0; i < count; ++i)
    {
        if (size - pos < 20 || get32(data + pos) != 16) return 0;
        tDpPlayer* p = &records[i];
        uint32_t flags = get32(data + pos + 4);
        uint32_t mask = get32(data + pos + 12);
        p->player.id = get32(data + pos + 8);
        uint32_t ownerOrVersion = get32(data + pos + 16);
        p->owner = flags & 1 ? p->player.id : ownerOrVersion;
        if (flags & 1)
        {
            if (ownerOrVersion != DP_DIALECT && ownerOrVersion != DP_DX5) return 0;
            p->address.version = ownerOrVersion;
        }
        if (!p->player.id || !p->owner || (mask & ~3u) != 4
            || is_machine(p) != !!(flags & 1)) return 0;
        for (uint32_t j = 0; j < i; j++)
            if (records[j].player.id == p->player.id) return 0;
        pos += 20;
        if (mask & 1)
        {
            size_t n = read_string(data + pos, size - pos, p->player.name, 32);
            if (!n) return 0;
            pos += n;
        }
        if (mask & 2)
        {
            uint16_t longName[256];
            size_t n = read_string(data + pos, size - pos, longName, 256);
            if (!n) return 0;
            pos += n;
        }
        if (size - pos < 33 || data[pos++] != 32) return 0;
        uint32_t ip;
        memcpy(&ip, data + pos + 4, 4);
        // Application records inherit their owning system's address below.
        if ((flags & 1) && !read_provider(&p->address, data + pos, ip ? ip : s->host.ip)) return 0;
        pos += 32;
        p->seen = p->ping = now_ms();
        if (p->player.id == s->systemId && (flags & 1)) self = p;
        if (!(flags & 1)) users++;
        if (flags & 2)
        {
            if (host || !(flags & 1) || !same_machine(p->address, s->host)) return 0;
            host = p->owner;
        }
    }
    if (!host || !self || users >= ODP_MAX_PLAYERS) return 0;
    for (uint32_t i = 0; i < count; i++)
    {
        uint32_t j = 0;
        while (j < count && records[j].player.id != records[i].owner) ++j;
        if (j == count || !is_machine(&records[j])) return 0;
        // Users cannot redirect traffic away from the owning machine.
        records[i].address = records[j].address;
    }
    // Another machine at our own address is the one which crashed there before.
    // Not every host knows that. It would answer our pings with our own voice.
    s->previousCount = 0;
    for (uint32_t i = 0; i < count; ++i)
        if (records[i].owner != s->systemId && same_machine(records[i].address, self->address))
        {
            // The host can still include these IDs in its game data.
            if (!is_machine(&records[i])) remember_previous(s, records[i].player.id);
            memset(&records[i], 0, sizeof(records[i]));
        }
    memcpy(s->players, records, sizeof(records));
    s->hostId = host;
    return 1;
}

// The host passes on that someone is gone. A machine which says goodbye itself
// may not reach everybody, e.g. a guest which is still joining or cut off for a
// moment. It is not known how a DX5 guest takes the same news twice.
static void relay_delete(odp_context* s, uint32_t owner, uint32_t id, int bGoodbye)
{
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        const tDpPlayer* p = &s->players[i];
        uint8_t packet[48] = {0};
        if (!is_remote(s, p) || p->owner == owner || !p->address.udp || p->waiting
            || (bGoodbye && p->address.version == DP_DX5)) continue;
        put32(packet + 32, id);
        control(s, p->address, DP_DELETE, packet, sizeof(packet));
    }
}

// The host speaks for a machine which went away without telling anyone.
static void expel(odp_context* s, uint32_t owner)
{
    const tDpPlayer* leaving = lookup(s, owner);
    if (leaving && leaving->address.udp)
    {
        // Players first, then their system player, as in odp_close.
        for (int i = 0; i < DP_RECORDS; ++i)
        {
            const tDpPlayer* p = &s->players[i];
            if (p->owner == owner && !is_machine(p)) relay_delete(s, owner, p->player.id, 0);
        }
        relay_delete(s, owner, owner, 0);
    }
    remove_player(s, owner);
}

// [MC-DPL4CS] 2.2.55. Someone takes part who does not belong to this game, or
// not any more. It has been cut off for too long, or took too long to join.
static void dismiss(odp_context* s, tDpAddress to)
{
    uint8_t packet[DP_HEADER] = {0};
    // It is not known what a DX5 guest makes of it.
    if (s->bHost && to.version == DP_DIALECT) control(s, to, DP_DEAD, packet, sizeof(packet));
}

static int has_player(odp_context* s, uint32_t owner)
{
    for (int i = 0; i < DP_RECORDS; ++i)
        if (s->players[i].owner == owner && !is_machine(&s->players[i])) return 1;
    return 0;
}

static int copy_name(uint16_t out[32], const uint16_t* in)
{
    memset(out, 0, sizeof(uint16_t) * 32);
    if (!in) return 1;
    for (size_t i = 0; i < 32; ++i)
        if (!(out[i] = in[i])) return 1;
    return 0;
}

static int reply_status(uint32_t error)
{
    if (error == (uint32_t)DP_BAD_PASSWORD) return ODP_E_PASSWORD;
    if (error == (uint32_t)DP_FULL) return ODP_E_FULL;
    return ODP_E_REFUSED;
}

static void reply_id(odp_context* s, tDpAddress from, uint32_t flags)
{
    uint8_t reply[68] = {0};
    tDpPlayer* peer = machine(s, from);
    uint32_t id = 0;
    // Only one process at a time can own this address. Its previous owner
    // crashed or gave up, unless it is still talking to us (e.g. two machines
    // behind one NAT). Do not make a returning player wait for the timeout.
    if (flags == 9 && peer && peer->address.udp
        && (!has_player(s, peer->owner) || now_ms() - peer->seen > DP_QUIET))
    {
        expel(s, peer->owner);
        peer = NULL;
    }
    if (!(s->session.flags & 0x21) && (unsigned)num_players(s) < s->session.max_players)
    {
        if (flags == 9 && !peer)
        {
            peer = lookup(s, 0);
            if (peer)
            {
                id = s->joiningId = next_id(s);
                peer->player.id = peer->owner = id;
                peer->address = from;
                peer->seen = peer->ping = now_ms();
            }
        }
        else if (flags == 9 && !peer->address.udp)
        {
            // Asked again before joining, e.g. while we were busy ourselves.
            id = peer->owner;
            peer->seen = now_ms();
        }
        else if (flags == 8 && peer && peer->address.udp && !peer->waiting)
        {
            if (!peer->reserved) peer->reserved = next_id(s);
            id = peer->reserved;
        }
    }
    put32(reply + 28, id);
    if (!id) put32(reply + 64, DP_FULL);
    control(s, from, DP_ID_REPLY, reply, sizeof(reply));
}

static void introduce_again(odp_context* s, const tDpPlayer* to)
{
    for (int i = 0; i < DP_RECORDS; ++i)
        if (s->players[i].unaware >> (to - s->players) & 1)
            announce(s, to->address, DP_FORWARD, &s->players[i]);
    // Guests introduce their own player. The host has it or gave us up.
    if (!s->bHost && to->owner != s->hostId)
        announce(s, to->address, DP_CREATE, lookup(s, s->playerId));
}

static void accept_join(odp_context* s, tDpPlayer* peer, const uint8_t* data, size_t size)
{
    tDpPlayer joining = {0};
    if (!peer || peer->address.udp || !read_player(&joining, data, size, peer->address, 0)
        || !is_machine(&joining) || joining.owner != peer->owner) return;

    uint32_t offset = get32(data + 44);
    // DX5 omits the trailing session identifier and the empty password.
    int dx5 = joining.address.version == DP_DX5;
    size_t pos = 48 + get32(data + 48);
    uint16_t password[32] = {0};
    if (offset)
    {
        if (offset != pos - 20 || pos >= size) return;
        size_t n = read_string(data + pos, size - pos, password, 32);
        if (!n) return;
        pos += n;
    }
    else if (!dx5) return;
    if (size - pos != (dx5 ? 0u : 4u)) return;
    uint32_t error = 0;
    if ((!dx5 && get32(data + pos) != s->sessionId) || (s->session.flags & 0x21)
        || (unsigned)num_players(s) >= s->session.max_players)
        error = DP_FULL;
    else if (s->password[0] && memcmp(s->password, password, sizeof(password)))
        error = DP_BAD_PASSWORD;
    if (error)
    {
        uint8_t reply[32] = {0};
        put32(reply + 28, error);
        control(s, peer->address, DP_REFUSE, reply, sizeof(reply));
        remove_player(s, peer->owner);
        return;
    }
    *peer = joining;
    peer->bRoster = 1;
    peer->announced = now_ms();
    // Existing machines must learn the new address before the new machine
    // can send its CREATEPLAYER. They acknowledge the forwarded system ID.
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* p = &s->players[i];
        if (p == peer || !is_remote(s, p) || !p->address.udp || p->waiting) continue;
        if (p->address.version == DP_DX5 || peer->address.version == DP_DX5)
        {
            // A DX5 peer on either side needs CREATE, without an ACK.
            announce(s, p->address, DP_CREATE, peer);
            continue;
        }
        peer->unaware |= UINT64_C(1) << i;
        if (announce(s, p->address, DP_FORWARD, peer) && !p->bSilent)
            peer->waiting |= UINT64_C(1) << i;
    }
}

static void acknowledge(odp_context* s, uint32_t id)
{
    uint8_t ack[32] = {0};
    put32(ack + 28, id);
    control(s, s->host, DP_ACK, ack, sizeof(ack));
}

static void forward_join(odp_context* s, const uint8_t* data, size_t size)
{
    tDpPlayer joining = {0};
    if (!read_player(&joining, data, size, s->host, 1) || !is_machine(&joining)) return;
    tDpPlayer* peer = lookup(s, joining.owner);
    if (peer)
    {
        if (!is_remote(s, peer) || !same_machine(peer->address, joining.address)) return;
    }
    else
    {
        // The newcomer owns this address now. An older record belongs to a
        // process which is gone, or to a join which the host gave up on.
        tDpPlayer* stale = machine(s, joining.address);
        if (stale && stale->owner == s->hostId) return;
        if (stale)
        {
            // Guests already in the game need the same information as the
            // returning guest when the host repeats its old player list.
            for (int i = 0; i < DP_RECORDS; ++i)
            {
                tDpPlayer* p = &s->players[i];
                if (p->owner == stale->owner && !is_machine(p))
                    remember_previous(s, p->player.id);
            }
            remove_player(s, stale->owner);
        }
        peer = lookup(s, 0);
        if (!peer) return;
        *peer = joining;
    }
    if (get16(data + 24) != DP_CREATE) acknowledge(s, joining.owner);
}

static void accept_player(odp_context* s, tDpPlayer* peer, const uint8_t* data, size_t size)
{
    tDpPlayer user = {0};
    if (!peer || !peer->address.udp || peer->waiting
        || !read_player(&user, data, size, peer->address, 0) || is_machine(&user)
        || user.owner != peer->owner || lookup(s, user.player.id)) return;
    // The host decides who fits in. A guest may still count someone who left.
    unsigned limit = s->bHost ? s->session.max_players : ODP_MAX_PLAYERS;
    if ((s->bHost && user.player.id != peer->reserved) || (unsigned)num_players(s) >= limit) return;
    tDpPlayer* slot = lookup(s, 0);
    if (!slot) return;
    user.address = peer->address;
    peer->reserved = 0;
    if (s->joiningId == peer->owner) s->joiningId = 0;
    *slot = user;
    queue_event(s, ODP_PLAYER_JOINED, user.player.id);
}

static void request_id(odp_context* s, uint32_t flags)
{
    uint8_t data[32] = {0};
    put32(data + 28, flags);
    if (!control(s, s->host, DP_REQUEST_ID, data, sizeof(data))) s->error = ODP_E_IO;
}

static void receive_id(odp_context* s, const uint8_t* data, size_t size)
{
    uint32_t id = get32(data + 28);
    // Not an answer to us. An earlier attempt from this port asked as well.
    if (s->systemId && !s->hostId) return;
    if (size == 68 && get32(data + 64))
    {
        s->error = reply_status(get32(data + 64));
        return;
    }
    tDpPlayer* p = lookup(s, 0);
    if (!id || !p || lookup(s, id))
    {
        s->error = ODP_E_PROTOCOL;
        return;
    }
    p->player.id = id;
    p->address = s->local;
    if (!s->systemId)
    {
        p->owner = s->systemId = id;
        if (!announce(s, s->host, DP_JOIN, p)) s->error = ODP_E_IO;
        return;
    }
    p->owner = s->systemId;
    memcpy(p->player.name, s->name, sizeof(s->name));
    s->playerId = id;
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* peer = &s->players[i];
        if (!is_remote(s, peer)) continue;
        // Another guest may just have crashed. Only the host is essential.
        if (!announce(s, peer->address, DP_CREATE, p) && peer->owner == s->hostId)
        {
            s->error = ODP_E_IO;
            return;
        }
    }
    s->bJoined = 1;
    s->joinTime = now_ms();
}

static int frame_header(tDpAddress* from, const uint8_t* data, size_t size)
{
    if (size < DP_HEADER || get32(data) != (0xfab00000u | (uint32_t)size)
        || get16(data + 4) != 2 || memcmp(data + 20, "play", 4)) return 0;
    from->version = get16(data + 26);
    from->tcp = ntohs(get16(data + 6));
    if (!valid_port(from->tcp, from->version)) return 0;
    return get16(data + 24);
}

static void receive_control(odp_context* s, tDpAddress from, const uint8_t* data, size_t size, int command)
{
    if (!s->bJoined && !s->bJoining)
    {
        if (s->bQuery && command == DP_ENUM_REPLY) read_session(s, from, data, size);
        return;
    }
    if (s->error) return;
    if (!s->bJoined && same_machine(s->host, from))
    {
        if (command == DP_REFUSE && size == 32)
            s->error = reply_status(get32(data + 28));
        else if (command == DP_ID_REPLY && (size == 68 || (from.version == DP_DX5 && size == 64)))
            receive_id(s, data, size);
        else if (command == DP_ROSTER && s->systemId && !s->hostId)
        {
            if (read_roster(s, data, size)) request_id(s, 8);
            else s->error = ODP_E_PROTOCOL;
        }
        // A Microsoft host introduces us to a player who crashed here before
        // and keeps us waiting for the answer. It would take 90 seconds.
        else if (command == DP_FORWARD && size >= 128 && get32(data + 32) == s->systemId)
            acknowledge(s, s->systemId);
    }
    // From the roster on we take part, even before our own player exists. A
    // Microsoft host introduces the next machine right away. That one is kept
    // waiting until we acknowledge it.
    tDpPlayer* peer = machine(s, from);
    if (s->bHost && command == DP_REQUEST_ID && size == 32)
    {
        reply_id(s, from, get32(data + 28));
        return;
    }
    if (!peer)
    {
        if (command == DP_CREATE || command == DP_PING) dismiss(s, from);
        return;
    }
    heard(peer);
    if (s->bHost && command == DP_JOIN)
        accept_join(s, peer, data, size);
    else if (s->bHost && command == DP_ACK && size == 32)
    {
        tDpPlayer* joining = lookup(s, get32(data + 28));
        if (joining)
        {
            joining->waiting &= ~(UINT64_C(1) << (peer - s->players));
            joining->unaware &= ~(UINT64_C(1) << (peer - s->players));
        }
    }
    else if (!s->bHost && peer->owner == s->hostId && (command == DP_FORWARD
        || (command == DP_CREATE && size >= 128 && (get32(data + 52) & 1))))
        forward_join(s, data, size);
    else if (command == DP_CREATE)
        accept_player(s, peer, data, size);
    else if (command == DP_DELETE && size == 48)
    {
        uint32_t id = get32(data + 32);
        tDpPlayer* p = id ? lookup(s, id) : NULL;
        if (p && (p->owner == peer->owner || peer->owner == s->hostId))
        {
            if (s->bHost) relay_delete(s, p->owner, id, 1);
            remove_player(s, id);
        }
    }
    else if (command == DP_DEAD && peer->owner == s->hostId)
        remove_player(s, s->hostId);
    else if (command == DP_PING && size == 36)
    {
        uint8_t reply[36] = {0};
        put32(reply + 28, s->systemId);
        put32(reply + 32, get32(data + 32));
        control(s, from, DP_PONG, reply, sizeof(reply));
    }
}

static void accept_streams(odp_context* s)
{
    for (int i = 0, count = 0; i < DP_STREAMS && count < 4; ++i)
    {
        tDpStream* in = &s->rx[i];
        if (in->fd != DP_INVALID_SOCKET) continue;
        struct sockaddr_in addr;
        tDpSockLen len = sizeof(addr);
        tDpSocket fd = accept(s->listener, (struct sockaddr*)&addr, &len);
        if (fd == DP_INVALID_SOCKET) break;
        ++count;
        if ((!s->bHost && !s->bJoined && !s->bJoining && addr.sin_addr.s_addr != s->host.ip)
            || !configure(fd, 1))
        {
            socket_close(fd);
            continue;
        }
        in->fd = fd;
        in->address.ip = addr.sin_addr.s_addr;
        in->address.tcp = 0;
        in->activity = now_ms();
    }
}

static int read_stream(odp_context* s, tDpStream* in);

// TCP reads may split a header or contain several complete frames.
static int parse_stream(odp_context* s, tDpStream* in)
{
    size_t pos = 0;
    while (in->used - pos >= 4)
    {
        const uint8_t* data = in->data + pos;
        uint32_t size = get32(data) & 0xfffffu;
        if (size < DP_HEADER || size > DP_CONTROL_SIZE) return 0;
        if (size > in->used - pos) break;
        tDpAddress from = in->address;
        int command = frame_header(&from, data, size);
        if (!command || (in->address.tcp && in->address.tcp != from.tcp)) return 0;
        for (int i = 0; !in->address.tcp && i < DP_STREAMS; ++i)
        {
            // Its previous stream broke while we were busy. Older news first.
            tDpStream* previous = &s->rx[i];
            if (previous->fd != DP_INVALID_SOCKET && same_machine(previous->address, from)
                && !read_stream(s, previous)) drop(previous);
        }
        in->address.tcp = from.tcp;
        // A join publishes the new machine to every existing participant
        // and sends a roster back. Finish the first player's creation
        // before admitting another machine, so the roster and the last
        // available slot agree for simultaneous joiners. The machine being
        // admitted can still start over.
        if (s->bHost && s->joiningId && command == DP_REQUEST_ID
            && size == 32 && get32(data + 28) == 9
            && machine(s, from) != lookup(s, s->joiningId))
        {
            s->bQueue = 1;
            break;
        }
        // Another guest's stream can be ahead of the host's, which brings us
        // the roster and introduces its machine. Leave a player's CREATE
        // buffered until then. Its address alone does not tell, since the
        // host may have yet to say that the previous owner is gone.
        if (!s->bHost && (s->bJoined || s->bJoining) && !same_machine(s->host, from)
            && (!s->hostId || (command == DP_CREATE && size >= 128
                && !(get32(data + 52) & 1) && !lookup(s, get32(data + 80)))))
            break;
        receive_control(s, from, data, size, command);
        if (command == DP_REQUEST_ID && s->joiningId
            && machine(s, from) == lookup(s, s->joiningId)) s->joining = in;
        pos += size;
    }
    in->used -= pos;
    if (pos && in->used) memmove(in->data, in->data + pos, in->used);
    return 1;
}

static int read_stream(odp_context* s, tDpStream* in)
{
    int n = (int)recv(in->fd, (char*)in->data + in->used, (int)(sizeof(in->data) - in->used), 0);
    if (!n)
    {
        // A CD peer may close its sending stream immediately. A complete
        // DX5 frame still buffered here is waiting for another admission
        // or introduction. Keep it until consumed, never a partial frame.
        if (in->used < DP_HEADER || get16(in->data + 26) != DP_DX5
            || (get32(in->data) & 0xfffffu) > in->used
            || now_ms() - in->activity > 10000) return 0;
        return parse_stream(s, in) && in->used != 0;
    }
    if (n < 0)
    {
        if (!socket_pending()) return 0;
    }
    else
    {
        in->activity = now_ms();
        in->used += n;
    }
    return parse_stream(s, in);
}

static void discover(odp_context* s)
{
    for (int i = 0; i < 8; ++i)
    {
        uint8_t data[1024];
        struct sockaddr_in addr;
        tDpSockLen len = sizeof(addr);
        int n = (int)recvfrom(s->discovery, (char*)data, sizeof(data), 0, (struct sockaddr*)&addr, &len);
        if (n < 0 && socket_pending()) break;
        tDpAddress from = {addr.sin_addr.s_addr, 0, 0, 0};
        // A search may carry a password. Answer anyway. The listing says
        // that the game needs one and accept_join checks it.
        if (n >= 52 && frame_header(&from, data, n) == DP_ENUM
            && !memcmp(data + 28, s->session.application, 16))
            advertise(s, from);
    }
}

// A dead machine never acknowledges a newcomer, and one which is loading a
// level not for a while. Do not wait long for those who have been silent.
static int awaited(odp_context* s, const tDpPlayer* newcomer)
{
    uint32_t now = now_ms(), since = now - newcomer->announced;
    for (int i = 0; since <= DP_QUIET && i < DP_RECORDS; ++i)
        if (newcomer->waiting >> i & 1
            && (since <= DP_QUIET / 4 || now - s->players[i].seen <= DP_QUIET)) return 1;
    return 0;
}

static void send_ping(odp_context* s, const tDpPlayer* peer, uint32_t id, uint32_t tick, int command)
{
    uint8_t data[36];
    header(s, data, command, sizeof(data));
    put32(data + 28, id);
    put32(data + 32, tick);
    struct sockaddr_in addr = socket_address(peer->address.ip, peer->address.udp);
    sendto(s->datagram, (const char*)data, sizeof(data), 0, (struct sockaddr*)&addr, sizeof(addr));
}

static void pump(odp_context* s)
{
    if (s->bHost) discover(s);
    accept_streams(s);
    s->bQueue = 0;
    for (int i = 0; i < DP_STREAMS; ++i)
    {
        tDpStream* in = &s->rx[i];
        tDpStream* out = &s->tx[i];
        if (in->fd != DP_INVALID_SOCKET && (!read_stream(s, in)
            || (now_ms() - in->activity > 10000 && !machine(s, in->address))))
        {
            drop(in);
            // The machine being admitted crashed or gave up. DX5 machines are
            // left to the timeout. They may use another stream each time.
            const tDpPlayer* peer = in == s->joining ? machine(s, in->address) : NULL;
            if (peer && peer->owner == s->joiningId && peer->address.version == DP_DIALECT)
                expel(s, peer->owner);
        }
        if (out->fd == DP_INVALID_SOCKET) continue;
        if (!connected(out) || !flush(out)) failed_stream(s, out);
        else if (now_ms() - out->activity > 10000 && !machine(s, out->address)) drop(out);
    }
    if (!s->bJoined) return;
    uint32_t now = now_ms();
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* p = &s->players[i];
        if (!is_remote(s, p)) continue;
        if (p->bRoster && !awaited(s, p))
        {
            // A machine which was busy finds the introduction on its stream
            // when it returns. Do not wait for it again until it does.
            for (int j = 0; j < DP_RECORDS; ++j)
                if (p->waiting >> j & 1) s->players[j].bSilent = 1;
            p->waiting = 0;
            p->bRoster = 0;
            p->seen = now;
            send_roster(s, p);
        }
        if (p->waiting || !p->address.udp || s->joiningId == p->owner)
        {
            // Give up on it sooner when others are waiting for their turn. Once
            // it knows the identifier of its player it takes itself for joined.
            if (!p->waiting && now - p->seen > (s->bQueue && !p->reserved ? DP_QUIET : 5000))
                expel(s, p->owner);
            continue;
        }
        if (p->repeat == 2 && now - p->repeated > 1000)
        {
            p->repeat = 0;
            p->repeated = now;
            introduce_again(s, p);
        }
        if (!(s->session.flags & 0x40)) continue;
        if (p->listener == DP_REFUSED || now - p->seen > 60000)
        {
            // Microsoft's provider lets only the host watch the others.
            if (s->bHost) expel(s, p->owner);
            else remove_player(s, p->owner);
        }
        else if (now - p->ping >= 5000)
        {
            p->ping = now;
            send_ping(s, p, s->systemId, now, DP_PING);
        }
        else if (s->bHost && p->address.version == DP_DX5)
            check_listener(s, p);
    }
}

static int send_datagram(odp_context* s, tDpAddress to, const uint8_t* data, size_t size)
{
    struct sockaddr_in addr = socket_address(to.ip, to.udp);
    int n = (int)sendto(s->datagram, (const char*)data, (int)size, 0, (struct sockaddr*)&addr, sizeof(addr));
    return n == (int)size ? ODP_OK : ODP_E_IO;
}

int odp_find(odp_context* s, const char* ipv4, const uint8_t application[16], odp_session* session)
{
    tDpAddress dest = {0, 0, DP_PORT, 0};
    if (!s || !session || !application || !ipv4 || inet_pton(AF_INET, ipv4, &dest.ip) != 1
        || !dest.ip || ntohl(dest.ip) >= 0xe0000000u) return ODP_E_ARGUMENT;
    if (s->bJoined || s->bJoining || s->bHost) return ODP_E_STATE;
    if (s->listener == DP_INVALID_SOCKET && !open_sockets(s, 0)) return ODP_E_IO;
    if (!s->bQuery || s->host.ip != dest.ip || memcmp(s->session.application, application, 16))
    {
        s->bFound = s->bQuery = 0;
        s->host = dest;
        memcpy(s->session.application, application, 16);
    }
    uint32_t now = now_ms();
    if (!s->bQuery || now - s->queryTime >= 1500)
    {
        uint8_t data[52] = {0};
        header(s, data, DP_ENUM, sizeof(data));
        memcpy(data + 28, application, 16);
        put32(data + 48, 0x42);
        // Without a route to this address there is nobody to find, for now.
        send_datagram(s, dest, data, sizeof(data));
        s->queryTime = now;
        s->bQuery = 1;
    }
    pump(s);
    if (s->bFound && now_ms() - s->replyTime > 6000) s->bFound = 0;
    if (s->bFound) *session = s->session;
    return s->bFound;
}

int odp_join_start(odp_context* s, const uint8_t instance[16],
                   const uint16_t* password, const uint16_t* name)
{
    if (!s || !instance || !name) return ODP_E_ARGUMENT;
    if (!s->bFound || s->bJoined || s->bJoining || s->bHost
        || memcmp(instance, s->session.instance, 16)) return ODP_E_STATE;
    if (!copy_name(s->name, name) || !copy_name(s->password, password)) return ODP_E_ARGUMENT;
    // The host decides whether there is room. The listing may be out of date.
    if (s->session.flags & 0x21) return ODP_E_FULL;

    s->bJoining = 1;
    s->joinTime = now_ms();
    request_id(s, 9);
    return s->error;
}

int odp_join_poll(odp_context* s, uint32_t* id)
{
    if (!s || !id) return ODP_E_ARGUMENT;
    if (!s->bJoining) return ODP_E_STATE;
    if (!s->bJoined && now_ms() - s->joinTime >= 5000 && !s->error) s->error = ODP_E_TIMEOUT;
    if (!s->error) pump(s);
    if (s->bLost && !s->error) s->error = ODP_E_TIMEOUT; // the host left meanwhile
    if (s->error) return s->error;
    if (!s->bJoined) return ODP_PENDING;
    // The game may load a level next and not poll meanwhile. Connections to
    // the other guests take a moment. Let them hear of us first, but do not
    // wait long for a machine which is gone.
    for (int i = 0; i < DP_STREAMS && now_ms() - s->joinTime < DP_QUIET / 4; ++i)
        if (s->tx[i].fd != DP_INVALID_SOCKET && s->tx[i].used) return ODP_PENDING;
    s->bJoining = 0;
    // Whoever came or went during the join is in odp_players already, or not.
    s->pendingCount = 0;
    *id = s->playerId;
    return ODP_OK;
}

int odp_join(odp_context* s, const uint8_t instance[16], const uint16_t* password,
             const uint16_t* name, uint32_t* id)
{
    if (!id) return ODP_E_ARGUMENT;
    int status = odp_join_start(s, instance, password, name);
    if (status != ODP_OK) return status;
    while ((status = odp_join_poll(s, id)) == ODP_PENDING)
        sleep_ms(2);
    return status;
}

static int valid_session(const odp_session* session)
{
    if (!session || session->max_players < 1 || session->max_players > ODP_MAX_PLAYERS
        || !session->name[0] || (session->flags & ~0x4e1u)) return 0;
    for (size_t i = 1; i < 96; ++i)
        if (!session->name[i]) return 1;
    return 0;
}

int odp_host(odp_context* s, const odp_session* session, const uint16_t* password,
             const uint16_t* name, uint32_t* id)
{
    if (!s || !valid_session(session) || !id || !name) return ODP_E_ARGUMENT;
    if (s->listener != DP_INVALID_SOCKET || s->bHost) return ODP_E_STATE;
    if (!copy_name(s->password, password) || !copy_name(s->name, name)) return ODP_E_ARGUMENT;
    s->session = *session;
    if (!session_guid(s->session.instance) || !open_sockets(s, 1)) return ODP_E_IO;
    s->session.flags = 0xc0 | (session->flags & 0x21) | (s->password[0] ? ODP_PASSWORD_REQUIRED : 0);
    // DirectPlay games sometimes store player IDs in signed 32-bit fields.
    s->sessionId = (get32(s->session.instance) & 0x7fffffffu) | 0x10000000u;
    s->nextId = 0x10000;
    s->hostId = s->systemId = next_id(s);
    s->players[0].player.id = s->players[0].owner = s->systemId;
    s->players[0].address = s->local;
    s->playerId = next_id(s);
    s->players[1].player.id = s->playerId;
    s->players[1].owner = s->systemId;
    s->players[1].address = s->local;
    memcpy(s->players[1].player.name, s->name, sizeof(s->name));
    *id = s->playerId;
    s->bJoined = 1;
    return ODP_OK;
}

int odp_update(odp_context* s, const odp_session* session)
{
    if (!s || !valid_session(session)) return ODP_E_ARGUMENT;
    if (!s->bHost || !s->bJoined) return ODP_E_STATE;
    if (session->max_players < (unsigned)num_players(s)
        || memcmp(s->session.application, session->application, 16)) return ODP_E_ARGUMENT;
    memcpy(s->session.name, session->name, sizeof(s->session.name));
    memcpy(s->session.user, session->user, sizeof(s->session.user));
    s->session.max_players = session->max_players;
    s->session.flags = (s->session.flags & ~0x21u) | (session->flags & 0x21);
    return ODP_OK;
}

size_t odp_players(const odp_context* s, odp_player* players, size_t capacity)
{
    size_t count = 0;
    if (!s || !s->bJoined) return 0;
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        const tDpPlayer* p = &s->players[i];
        if (!p->player.id || is_machine(p)) continue;
        if (players && count < capacity) players[count] = p->player;
        ++count;
    }
    return count;
}

int odp_is_previous_player(const odp_context* s, uint32_t id)
{
    if (!s || !s->bJoined || !id) return 0;
    for (size_t i = 0; i < s->previousCount; ++i)
    {
        if (s->previous[i] != id) continue;
        // A new player may have been assigned the old identifier.
        for (int j = 0; j < DP_RECORDS; ++j)
            if (s->players[j].player.id == id) return 0;
        return 1;
    }
    return 0;
}

int odp_add_player(odp_context* s, const uint16_t* name, uint32_t* id)
{
    tDpPlayer own = {0};
    if (!s || !name || !id || !copy_name(own.player.name, name)) return ODP_E_ARGUMENT;
    if (!s->bHost || !s->bJoined) return ODP_E_STATE;
    if ((unsigned)num_players(s) >= s->session.max_players) return ODP_E_FULL;
    tDpPlayer* slot = lookup(s, 0);
    if (!slot) return ODP_E_FULL;
    own.player.id = next_id(s);
    own.owner = s->systemId;
    own.address = s->local;
    *slot = own;
    // Machines which still wait for the roster find the new player in it.
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        const tDpPlayer* p = &s->players[i];
        if (is_remote(s, p) && p->address.udp && !p->waiting && !p->bRoster)
            announce(s, p->address, DP_CREATE, slot);
    }
    *id = own.player.id;
    return ODP_OK;
}

int odp_remove_player(odp_context* s, uint32_t id)
{
    if (!s || !id) return ODP_E_ARGUMENT;
    if (!s->bHost || !s->bJoined || id == s->playerId) return ODP_E_STATE;
    tDpPlayer* own = lookup(s, id);
    if (!is_own(s, own)) return ODP_E_NO_PLAYER;
    relay_delete(s, s->systemId, id, 0);
    memset(own, 0, sizeof(*own));
    return ODP_OK;
}

int odp_send(odp_context* s, uint32_t to, const void* data, size_t size)
{
    return odp_send_from(s, s ? s->playerId : 0, to, data, size);
}

int odp_send_from(odp_context* s, uint32_t sender, uint32_t to, const void* data, size_t size)
{
    if (!s || !data || !size || size > ODP_MAX_DATA) return ODP_E_ARGUMENT;
    if (!s->bJoined || s->bLost) return ODP_E_STATE;
    if (!sender || !is_own(s, lookup(s, sender))) return ODP_E_NO_PLAYER;
    uint8_t packet[8 + ODP_MAX_DATA];
    put32(packet, sender);
    put32(packet + 4, to);
    memcpy(packet + 8, data, size);
    if (to)
    {
        tDpPlayer* p = lookup(s, to);
        if (!p || is_machine(p) || p->owner == s->systemId) return ODP_E_NO_PLAYER;
        return send_datagram(s, p->address, packet, size + 8);
    }
    int result = ODP_OK;
    for (int i = 0; i < DP_RECORDS; ++i)
    {
        tDpPlayer* peer = &s->players[i];
        if (!is_remote(s, peer) || !peer->address.udp || peer->waiting) continue;
        if (send_datagram(s, peer->address, packet, size + 8)) result = ODP_E_IO;
    }
    return result;
}

static int from_peer(tDpPlayer* peer, tDpAddress from)
{
    if (!peer || peer->address.ip != from.ip || !peer->address.udp) return 0;
    // Keep both versions' actual source port as evidence of a working
    // connection. Later providers must always use their advertised port.
    if (peer->address.version != DP_DX5 && peer->address.udp != from.udp) return 0;
    // The DX5 TCP/IP provider has a separate, unadvertised send socket.
    // Learn it once per machine, only for a known IP and player ID.
    if (from.udp < 1024) return 0;
    if (!peer->sourcePort) peer->sourcePort = from.udp;
    return peer->sourcePort == from.udp;
}

odp_event_kind odp_poll(odp_context* s, odp_event* event)
{
    if (!s || !event || !s->bJoined) return ODP_IDLE;
    pump(s);
    event->size = 0;
    event->player = event->recipient = 0;
    if (s->pendingCount)
    {
        odp_event_kind kind = s->pending[0].kind;
        event->player = s->pending[0].id;
        memmove(s->pending, s->pending + 1, --s->pendingCount * sizeof(s->pending[0]));
        return kind;
    }
    if (s->bLost) return ODP_IDLE;
    for (int i = 0; i < 16; ++i)
    {
        uint8_t data[8 + ODP_MAX_DATA + 1];
        struct sockaddr_in addr;
        tDpSockLen len = sizeof(addr);
        int n = (int)recvfrom(s->datagram, (char*)data, sizeof(data), 0, (struct sockaddr*)&addr, &len);
        // An error belongs to one datagram. The next one may be fine.
        if (n < 0 && socket_pending()) break;
        if (n <= 8 || n > 8 + ODP_MAX_DATA) continue;
        tDpAddress from = {addr.sin_addr.s_addr, 0, ntohs(addr.sin_port), 0};
        int command = n == 36 ? frame_header(&from, data, n) : 0;
        if (command == DP_PING || command == DP_PONG)
        {
            tDpPlayer* peer = machine(s, from);
            if (!peer && command == DP_PING) dismiss(s, from);
            if (!from_peer(peer, from)) continue;
            heard(peer);
            if (command == DP_PING)
                send_ping(s, peer, s->systemId, get32(data + 32), DP_PONG);
            continue;
        }
        uint32_t id = get32(data);
        uint32_t to = get32(data + 4);
        if (!id || (to && !is_own(s, lookup(s, to)))) continue;
        tDpPlayer* p = lookup(s, id);
        if (!p || is_machine(p) || p->owner == s->systemId) continue;
        tDpPlayer* peer = lookup(s, p->owner);
        if (!from_peer(peer, from)) continue;
        heard(peer);
        event->player = id;
        event->recipient = to;
        event->size = n - 8;
        memcpy(event->data, data + 8, event->size);
        return ODP_DATA;
    }
    return ODP_IDLE;
}

void odp_close(odp_context* s)
{
    if (!s) return;
    int notify = 0;
    if (s->systemId)
    {
        uint8_t packet[48] = {0};
        for (int i = 0; i < DP_RECORDS; ++i)
        {
            tDpPlayer* peer = &s->players[i];
            if (!is_remote(s, peer) || !peer->address.udp || peer->waiting) continue;
            for (int j = 0; j < DP_RECORDS; ++j)
            {
                if (!is_own(s, &s->players[j])) continue;
                put32(packet + 32, s->players[j].player.id);
                control(s, peer->address, DP_DELETE, packet, sizeof(packet));
            }
            put32(packet + 32, s->systemId);
            notify |= control(s, peer->address, DP_DELETE, packet, sizeof(packet));
        }
    }
    // The Windows provider processes deletes on a worker thread. Closing
    // both streams immediately can make it discard the last frame. Flush
    // queued messages, then give all peers one short, shared grace period.
    if (notify)
    {
        uint32_t start = now_ms();
        while (now_ms() - start < 150)
        {
            int waiting = 0;
            for (int i = 0; i < DP_STREAMS; ++i)
            {
                tDpStream* out = &s->tx[i];
                if (out->fd == DP_INVALID_SOCKET || !machine(s, out->address)) continue;
                if (!flush(out)) { drop(out); continue; }
                char byte;
                if (recv(out->fd, &byte, 1, MSG_PEEK) != 0) waiting = 1;
            }
            if (!waiting) break;
            sleep_ms(5);
        }
    }
    for (int i = 0; i < DP_STREAMS; ++i)
    {
        drop(&s->rx[i]);
        drop(&s->tx[i]);
    }
    if (s->listener != DP_INVALID_SOCKET) socket_close(s->listener);
    if (s->datagram != DP_INVALID_SOCKET) socket_close(s->datagram);
    if (s->discovery != DP_INVALID_SOCKET) socket_close(s->discovery);
    free(s);
    sockets_finish();
}
