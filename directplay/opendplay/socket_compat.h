/* Private socket and clock differences. See LICENSE, LICENSE-ADDENDUM.md and NOTICE. */
#ifndef ODP_SOCKET_COMPAT_H
#define ODP_SOCKET_COMPAT_H

#include <stdint.h>
#include <string.h>

#ifdef _WIN32
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0600
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <objbase.h>

typedef SOCKET tDpSocket;
typedef int tDpSockLen;
#define DP_INVALID_SOCKET INVALID_SOCKET
#define socket_close closesocket
#define socket_poll WSAPoll
#define socket_error() WSAGetLastError()
#define DP_CONNREFUSED WSAECONNREFUSED

static int sockets_init(void)
{
    WSADATA wsa;
    return WSAStartup(MAKEWORD(2, 2), &wsa) == 0;
}

static void sockets_finish(void)
{
    WSACleanup();
}

static int socket_pending(void)
{
    int err = WSAGetLastError();
    return err == WSAEWOULDBLOCK || err == WSAEINTR || err == WSAEINPROGRESS;
}

static int port_busy(void)
{
    int err = WSAGetLastError();
    return err == WSAEADDRINUSE || err == WSAEACCES;
}

static int nonblocking(tDpSocket fd)
{
    u_long enable = 1;
    return ioctlsocket(fd, FIONBIO, &enable) == 0;
}

// Windows reports every datagram which reached a closed port as an error of
// the next read. One crashed player would hide what everybody else sends.
static void ignore_closed_ports(tDpSocket fd)
{
    BOOL report = FALSE;
    DWORD size;
    WSAIoctl(fd, _WSAIOW(IOC_VENDOR, 12) /* SIO_UDP_CONNRESET */, &report, sizeof(report),
        NULL, 0, &size, NULL, NULL);
}

static uint32_t now_ms(void)
{
    return GetTickCount();
}

static void sleep_ms(unsigned ms)
{
    Sleep(ms);
}

static int session_guid(uint8_t instance[16])
{
    GUID id;
    if (CoCreateGuid(&id) != S_OK) return 0;
    memcpy(instance, &id, 16);
    return 1;
}

#else

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

typedef int tDpSocket;
typedef socklen_t tDpSockLen;
#define DP_INVALID_SOCKET (-1)
#define socket_close close
#define socket_poll poll
#define socket_error() errno
#define DP_CONNREFUSED ECONNREFUSED

static int sockets_init(void) { return 1; }
static void sockets_finish(void) {}

static int socket_pending(void)
{
    return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR || errno == EINPROGRESS;
}

static int port_busy(void)
{
    return errno == EADDRINUSE;
}

static int nonblocking(tDpSocket fd)
{
    return fcntl(fd, F_SETFL, O_NONBLOCK) == 0 && fcntl(fd, F_SETFD, FD_CLOEXEC) == 0;
}

static void ignore_closed_ports(tDpSocket fd) { (void)fd; }

static uint32_t now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)ts.tv_sec * 1000u + ts.tv_nsec / 1000000;
}

static void sleep_ms(unsigned ms)
{
    poll(NULL, 0, (int)ms);
}

static int session_guid(uint8_t instance[16])
{
    int fd = open("/dev/urandom", O_RDONLY);
    if (fd < 0) return 0;
    ssize_t n = read(fd, instance, 16);
    close(fd);
    if (n != 16) return 0;
    instance[7] = (instance[7] & 0x0f) | 0x40;
    instance[8] = (instance[8] & 0x3f) | 0x80;
    return 1;
}
#endif
#endif
