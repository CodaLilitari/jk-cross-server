/* SPDX-License-Identifier: MIT
 * Retail bridge for JK Cross Server without Wine or Microsoft's DirectPlay.
 * It does the work of gateway.c with OpenDPlay, which speaks the same sessions
 * on Linux and macOS. Original game clients need no change.
 */
#define _POSIX_C_SOURCE 200809L
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
#include "opendplay.h"
#include "protocol.h"
#include "surrogate_pool.h"

#define VERSION "0.2.0"
#define MAX_FRAME 65536u
#define MAX_RAW JKDP_MAX_RAW
#define MAX_PEERS ODP_MAX_PLAYERS
#define MAX_POOL JKDP_POOL_LIMIT

static const uint8_t JK_GUID[16] = {0xc0,0x13,0x06,0xbf,0x79,0xde,0xd0,0x11,0x99,0xc9,0x00,0xa0,0x24,0x76,0xad,0x4b};
static const uint8_t MOTS_GUID[16] = {0x60,0x39,0xff,0xa4,0x4f,0x3b,0xd1,0x11,0x96,0xcb,0x44,0x45,0x53,0x54,0x00,0x00};

static odp_context *dp;
static int broker = -1;
static volatile sig_atomic_t stopping;
static uint32_t host_id, pool[MAX_POOL], remote_ids[MAX_PEERS], slot_ids[32];
static unsigned pool_count, remote_count, game_mode;
static uint8_t stream[MAX_FRAME * 2u], session_entry[240];
static size_t stream_used;
static unsigned long long incoming_packets, outgoing_packets, lost_packets;
static odp_session session;
static struct jkdp_identity_history identity_history;
static struct jkdp_pool_rotation pool_rotation;

static uint32_t read32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) | ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static void write32(uint8_t *p, uint32_t n) {
    p[0]=(uint8_t)n; p[1]=(uint8_t)(n>>8); p[2]=(uint8_t)(n>>16); p[3]=(uint8_t)(n>>24);
}
static uint32_t milliseconds(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint32_t)t.tv_sec*1000u+(uint32_t)(t.tv_nsec/1000000);
}
static uint32_t host_alias(uint32_t id,int to_retail) {
    return id==(to_retail?1u:host_id) ? (to_retail?host_id:1u) : id;
}
static int failure(const char *stage,int code) {
    fprintf(stderr,"{\"event\":\"error\",\"stage\":\"%s\",\"code\":%d}\n",stage,code);
    return 0;
}
static void stop(int event) { (void)event; stopping=1; }
static int owned_id(uint32_t id) {
    return id==host_id || jkdp_pool_index(pool,pool_count,id)>=0;
}
static int remote_index(uint32_t id) {
    for(unsigned i=0;i<remote_count;i++) if(remote_ids[i]==id) return (int)i;
    return -1;
}

/* ---- The broker, over an authenticated loopback connection ---- */

static int send_all(const uint8_t *p,size_t n) {
    while(n) {
        ssize_t k=send(broker,p,n,MSG_NOSIGNAL);
        if(k<0 && errno==EINTR) continue;
        if(k<0 && (errno==EAGAIN || errno==EWOULDBLOCK)) {
            struct pollfd wait={broker,POLLOUT,0};
            if(poll(&wait,1,2000)<=0) return 0;
            continue;
        }
        if(k<=0) return 0;
        p+=k; n-=(size_t)k;
    }
    return 1;
}
static int send_frame(uint32_t type,uint32_t src,uint32_t dst,const void *payload,size_t bytes) {
    static uint8_t frame[MAX_FRAME+4u];
    if(bytes>MAX_FRAME-12u) return 0;
    write32(frame,(uint32_t)(12u+bytes)); write32(frame+4,type); write32(frame+8,src); write32(frame+12,dst);
    if(bytes) memcpy(frame+16,payload,bytes);
    return send_all(frame,16u+bytes);
}
static int read_exact(uint8_t *p,size_t n) {
    while(n) {
        ssize_t k=recv(broker,p,n,0);
        if(k<0 && errno==EINTR && !stopping) continue;
        if(k<=0) return 0;
        p+=k; n-=(size_t)k;
    }
    return 1;
}
static int startup_reply(uint32_t wanted,uint8_t *out,size_t *out_size) {
    static uint8_t frame[MAX_FRAME];
    for(int attempts=0;attempts<8;attempts++) {
        uint8_t head[4]; uint32_t n,type;
        if(!read_exact(head,4)) return 0;
        n=read32(head);
        if(n<12 || n>MAX_FRAME || !read_exact(frame,n)) return 0;
        type=read32(frame);
        if(type==wanted) {
            if(n-12>*out_size) return 0;
            memcpy(out,frame+12,n-12); *out_size=n-12;
            return 1;
        }
        if(type>=190) { fprintf(stderr,"{\"event\":\"broker_rejected\",\"type\":%u}\n",type); return 0; }
    }
    return 0;
}
static int connect_broker(const char *address,unsigned port,const char *token,uint8_t info[244]) {
    struct sockaddr_in a={0}; struct timeval timeout={15,0}; size_t n=244; int on=1;
    a.sin_family=AF_INET; a.sin_port=htons((uint16_t)port);
    /* The authenticated internal adapter interface deliberately stays local. */
    if(inet_pton(AF_INET,address,&a.sin_addr)!=1 || (ntohl(a.sin_addr.s_addr)>>24)!=127) return 0;
    broker=socket(AF_INET,SOCK_STREAM,0);
    if(broker<0) return 0;
    setsockopt(broker,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout));
    setsockopt(broker,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout));
    setsockopt(broker,IPPROTO_TCP,TCP_NODELAY,&on,sizeof(on));
    if(connect(broker,(struct sockaddr*)&a,sizeof(a))) return 0;
    if(!send_frame(1,0,0,token,strlen(token)) || !send_frame(2,0,0,NULL,0)) return 0;
    return startup_reply(102,info,&n) && n==244;
}

/* ---- The DirectPlay session ---- */

static void widen(uint16_t *out,size_t room,const char *text) {
    size_t i=0;
    for(;text[i] && i+1<room;i++) out[i]=(uint8_t)text[i];
    out[i]=0;
}
/* The entry holds a UTF-16 title and password and two ANSI names. Retail
 * lists the session as title:episode:map. */
static void describe(const uint8_t *entry,odp_session *out,uint16_t password[33]) {
    size_t n=0;
    memset(out->name,0,sizeof(out->name)); memset(password,0,33*sizeof(password[0]));
    for(size_t i=0;i<32;i++) {
        uint16_t c=(uint16_t)(entry[24+i*2]|entry[25+i*2]<<8);
        if(!c) break;
        out->name[n++]=c;
    }
    for(int part=0;part<2;part++) {
        const uint8_t *text=entry+(part?120:88);
        out->name[n++]=':';
        for(size_t i=0;i<32 && text[i] && n<95;i++) out->name[n++]=text[i];
    }
    for(size_t i=0;i<31;i++) {
        password[i]=(uint16_t)(entry[152+i*2]|entry[153+i*2]<<8);
        if(!password[i]) break;
    }
    out->user[0]=read32(entry+220); out->user[1]=read32(entry+228);
    out->user[2]=(read32(entry+224)&0xffffu)|(read32(entry+236)<<16); out->user[3]=read32(entry+232);
}
static int new_surrogate(unsigned slot,uint32_t *id) {
    char label[32]; uint16_t name[32];
    snprintf(label,sizeof(label),"Transport slot %u",slot+1);
    widen(name,32,label);
    return odp_add_player(dp,name,id);
}
static int open_session(const uint8_t info[244],unsigned requested_pool) {
    const uint8_t *entry=info+4; uint16_t password[33],name[32]; uint8_t payload[MAX_POOL*4],response[4];
    size_t response_size=sizeof(response); int result;
    game_mode=read32(info);
    if(game_mode>1 || read32(entry+16)>16 || read32(entry+16)<2) return failure("mixed_mode_requires_maxPlayers_2_to_16",0);
    memcpy(session.application,game_mode?MOTS_GUID:JK_GUID,16);
    session.max_players=ODP_MAX_PLAYERS;
    describe(entry,&session,password);
    if(!(dp=odp_create())) return failure("Create_context",0);
    widen(name,32,"JK Cross Server");
    result=odp_host(dp,&session,password[0]?password:NULL,name,&host_id);
    /* Every DirectPlay host answers searches on UDP port 47624. */
    if(result) return failure(result==ODP_E_IO?"Open_session_is_UDP_47624_in_use":"Open_session",result);
    if(!jkdp_history_add(&identity_history,host_id)) return failure("Host_identity_not_fresh",0);
    for(unsigned i=0;i<requested_pool;i++) {
        if((result=new_surrogate(i,&pool[i]))) return failure("Create_surrogate",result);
        if(!jkdp_history_add(&identity_history,pool[i])) return failure("Surrogate_identity_not_fresh",0);
        write32(payload+i*4,pool[i]); pool_count++;
    }
    if(!send_frame(8,0,0,payload,pool_count*4u) || !startup_reply(108,response,&response_size)
       || response_size!=4 || read32(response)!=pool_count) return failure("Register_ID_pool",0);
    memcpy(session_entry,entry,sizeof(session_entry));
    printf("{\"event\":\"ready\",\"version\":\"%s\",\"provider\":\"OpenDPlay\",\"mode\":\"%s\",\"host_id\":%u,\"canonical_host_id\":1,\"pool_count\":%u,\"physical_capacity\":%d,\"human_capacity\":%u,\"checksum_seed\":%u}\n",
        VERSION,game_mode?"mots":"jk",host_id,pool_count,ODP_MAX_PLAYERS,read32(entry+16)-1,session.user[0]);
    return 1;
}
static int update_session(const uint8_t *info,size_t bytes) {
    odp_session updated=session; uint16_t password[33]; int result;
    if(bytes!=244 || read32(info)!=game_mode) return failure("updated_session_descriptor",0);
    /* Counts change during ordinary joins. Publish only content and settings. */
    if(!memcmp(session_entry+24,info+28,sizeof(session_entry)-24)) return 1;
    describe(info+4,&updated,password);
    if(memcmp(session_entry+152,info+156,64))
        printf("{\"event\":\"password_change_needs_a_restart\"}\n");
    if((result=odp_update(dp,&updated))) return failure("Update_session",result);
    session=updated; memcpy(session_entry,info+4,sizeof(session_entry));
    printf("{\"event\":\"session_descriptor_updated\"}\n");
    return 1;
}
static int renew_retired_surrogate(void) {
    int ready=jkdp_rotation_begin(&pool_rotation,pool,pool_count),result; uint32_t fresh; uint8_t payload[4];
    if(ready<0) return failure("Unknown_surrogate_retirement",0);
    if(!ready) return 1;
    if(identity_history.count>=JKDP_IDENTITY_LIMIT) return failure("Identity_lifetime_limit_restart_session",0);
    /* True incarnation end only. A transient relay resume never requests
     * retirement. Keep every other local player and the DP session intact. */
    if((result=odp_remove_player(dp,pool_rotation.old_id))) return failure("Destroy_retired_surrogate",result);
    if((result=new_surrogate(pool_rotation.slot,&fresh))) return failure("Create_fresh_surrogate",result);
    if(!jkdp_rotation_created(&pool_rotation,&identity_history,pool,pool_count,fresh))
        return failure("Replacement_identity_not_fresh",0);
    write32(payload,fresh);
    if(!send_frame(10,pool_rotation.old_id,pool_rotation.request,payload,sizeof(payload))) return 0;
    printf("{\"event\":\"surrogate_replacement_requested\",\"old_id\":%u,\"new_id\":%u}\n",pool_rotation.old_id,fresh);
    return 1;
}
static void add_remote(uint32_t id) {
    /* A delayed packet cannot bring back an identity of this session. */
    if(owned_id(id) || remote_index(id)>=0 || jkdp_history_index(&identity_history,id)>=0) return;
    if(id<65 || remote_count>=MAX_PEERS) { failure("remote_capacity_or_id",0); return; }
    if(!jkdp_history_add(&identity_history,id)) {
        failure("Identity_lifetime_limit_or_invalid_id",0); stopping=1; return;
    }
    remote_ids[remote_count++]=id;
    if(!send_frame(3,id,id,NULL,0)) stopping=1;
    printf("{\"event\":\"retail_transport_join\",\"id\":%u}\n",id);
}
static void remove_remote(uint32_t id) {
    int k=remote_index(id);
    if(k<0) return;
    remote_ids[k]=remote_ids[--remote_count];
    if(!send_frame(4,id,0,NULL,0)) stopping=1;
    printf("{\"event\":\"retail_transport_leave\",\"id\":%u}\n",id);
}

/* ---- Game packets ---- */

static void cache_roster(const uint8_t *raw,size_t bytes) {
    unsigned count; size_t at=14;
    if(bytes<14 || raw[0]!=32 || raw[1]) return;
    count=(unsigned)raw[12]|((unsigned)raw[13]<<8);
    if(count>32) return;
    memset(slot_ids,0,sizeof(slot_ids));
    for(unsigned i=0;i<count;i++) {
        uint32_t flags;
        if(at+4>bytes) return;
        flags=read32(raw+at); at+=4;
        if(flags&4) {
            if(at+30>bytes) return;
            slot_ids[i]=read32(raw+at); at+=30;
        }
    }
}
/* Preserve original MotS private-recipient scoping. A physical DP copy is
 * projected only to its addressed native/browser surrogate, never widened to
 * broadcast. DirectPlay already delivers peer-to-peer retail copies itself. */
static int project_mots_chat(uint32_t from,uint32_t to,const uint8_t *raw,size_t bytes) {
    unsigned count,sent=0; size_t list_end; uint32_t destination=host_alias(to,0);
    if(bytes<6) return -1;
    count=(unsigned)raw[4]|((unsigned)raw[5]<<8);
    list_end=6u+4u*count;
    if(!count || count>32 || list_end+8>bytes || read32(raw+list_end+4)!=bytes-list_end-8) return -1;
    if(count==1 && read32(raw+6)==0xffffffffu) return 0;
    for(unsigned i=0;i<count;i++) {
        uint32_t slot=read32(raw+6+i*4),target; uint8_t packet[MAX_RAW]; size_t n=bytes-4u*(count-1u);
        if(slot==0xffffffffu) target=destination;
        else {
            if(slot>=32) return -1;
            target=slot_ids[slot];
            if(!target || (destination && target!=destination) || (target!=1 && !owned_id(target))) continue;
        }
        memcpy(packet,raw,4); packet[4]=1; packet[5]=0; write32(packet+6,slot);
        memcpy(packet+10,raw+list_end,bytes-list_end);
        if(!jkdp_translate(packet,&n,sizeof(packet),host_id,0,1) || !send_frame(5,from,target,packet,n)) return -1;
        sent++;
        if(slot==0xffffffffu) break;
    }
    /* Retail acknowledges reliable receipt before applying recipient filters.
     * Preserve that behavior for a private copy not addressed to this peer. */
    if(!sent && to && owned_id(to) && (raw[2] || raw[3])) {
        uint8_t ack[6]={40,0,0,0,raw[2],raw[3]};
        if(odp_send_from(dp,to,from,ack,sizeof(ack))) return -1;
    }
    return 1;
}
static int pump_directplay(void) {
    static odp_event event; static uint8_t raw[MAX_FRAME];
    for(int count=0;count<256 && !stopping;count++) {
        odp_event_kind kind=odp_poll(dp,&event);
        size_t n=event.size; uint32_t from=event.player,to=event.recipient;
        if(kind==ODP_IDLE) return 1;
        if(kind==ODP_PLAYER_JOINED) { add_remote(from); continue; }
        if(kind==ODP_PLAYER_LEFT) { remove_remote(from); continue; }
        if(kind==ODP_SESSION_LOST) return failure("Session_lost",0);
        if(n<4 || n>MAX_RAW || remote_index(from)<0) continue;
        memcpy(raw,event.data,n);
        if(game_mode && raw[0]==2 && raw[1]==0) {
            int handled=project_mots_chat(from,to,raw,n);
            if(handled<0) continue;
            if(handled>0) { incoming_packets++; continue; }
        }
        if(!jkdp_translate(raw,&n,sizeof(raw),host_id,0,(int)game_mode)) continue;
        if(!send_frame(5,from,host_alias(to,0),raw,n)) return 0;
        incoming_packets++;
    }
    return 1;
}
static int send_game_data(uint32_t from,uint32_t to,const uint8_t *raw,size_t bytes) {
    uint8_t translated[MAX_RAW]; size_t n=bytes; int result;
    from=host_alias(from,1); to=host_alias(to,1);
    if(bytes<4 || bytes>MAX_RAW) return failure("outbound_source_or_size",0);
    if(!owned_id(from)) {
        /* A retail peer's own copy, which DirectPlay has delivered already,
         * or a copy from a sender who has been replaced. */
        if(remote_index(from)>=0 || jkdp_history_index(&identity_history,from)>=0) return 1;
        return failure("outbound_source_or_size",0);
    }
    if(to && remote_index(to)<0) return 1;
    memcpy(translated,raw,bytes);
    if(!jkdp_translate(translated,&n,sizeof(translated),host_id,1,(int)game_mode)) return failure("outbound_management_layout",0);
    cache_roster(raw,bytes);
    result=odp_send_from(dp,from,to,translated,n);
    /* The player has left and its event is still to come, or the network
     * refused one datagram. The game repeats what has to arrive. */
    if(result==ODP_E_NO_PLAYER || result==ODP_E_IO) { lost_packets++; return 1; }
    if(result) return failure("Send",result);
    outgoing_packets++;
    return 1;
}
static int on_frame(const uint8_t *frame,size_t n) {
    uint32_t type=read32(frame),from=read32(frame+4),to=read32(frame+8); const uint8_t *raw=frame+12; size_t bytes=n-12;
    if(type==105) return send_game_data(from,to,raw,bytes);
    if(type==102) return update_session(raw,bytes);
    if(type==103) {
        if(bytes<4 || read32(raw)!=0 || from!=to) return failure("canonical_retail_id_rejected",0);
    } else if(type==113) {
        if(to || bytes || !jkdp_rotation_enqueue(&pool_rotation,&identity_history,pool,pool_count,from))
            return failure("Invalid_surrogate_retirement",0);
    } else if(type==112) {
        int pending=pool_rotation.old_id==from;
        if(bytes!=4 || !jkdp_rotation_ack(&pool_rotation,&identity_history,from,to,read32(raw)))
            return failure("Invalid_surrogate_replacement_ack",0);
        if(pending) printf("{\"event\":\"surrogate_replacement_registered\",\"old_id\":%u,\"new_id\":%u}\n",from,read32(raw));
    } else if(type>=190) return failure("broker_error",(int)type);
    return 1;
}
static int pump_broker(void) {
    size_t consumed=0; ssize_t k;
    if(stream_used==sizeof(stream)) return failure("broker_stream",0);
    k=recv(broker,stream+stream_used,sizeof(stream)-stream_used,MSG_DONTWAIT);
    if(k<0) return errno==EAGAIN || errno==EWOULDBLOCK || errno==EINTR;
    if(!k) { stopping=1; return 1; }   /* The supervisor ends the session this way. */
    stream_used+=(size_t)k;
    while(stream_used-consumed>=4) {
        uint32_t n=read32(stream+consumed);
        if(n<12 || n>MAX_FRAME) return failure("broker_frame",0);
        if(stream_used-consumed<4u+n) break;
        if(!on_frame(stream+consumed+4,n)) return 0;
        consumed+=4u+n;
    }
    memmove(stream,stream+consumed,stream_used-consumed); stream_used-=consumed;
    return 1;
}

int main(int argc,char **argv) {
    const char *address="127.0.0.1",*token=getenv("JK_GATEWAY_TOKEN"),*port_env=getenv("JK_GATEWAY_PORT");
    unsigned long port=port_env && *port_env?strtoul(port_env,NULL,10):46001,requested_pool=15;
    int exit_code=1; uint8_t info[244]; uint32_t last_report; struct sigaction action={0};
    setvbuf(stdout,NULL,_IOLBF,0); setvbuf(stderr,NULL,_IOLBF,0);
    for(int i=1;i<argc;i++) {
        if(!strcmp(argv[i],"--version")) { puts("JK Cross Server retail bridge " VERSION " (OpenDPlay)"); return 0; }
        if(!strcmp(argv[i],"--broker") && i+1<argc) address=argv[++i];
        else if(!strcmp(argv[i],"--port") && i+1<argc) port=strtoul(argv[++i],NULL,10);
        else if(!strcmp(argv[i],"--pool") && i+1<argc) requested_pool=strtoul(argv[++i],NULL,10);
        else { fprintf(stderr,"Usage: retail-bridge [--broker 127.0.0.1] [--port 46001] [--pool 1..15]\n"); return 2; }
    }
    if(!token || strlen(token)<16 || strlen(token)>512 || !port || port>65535 || !requested_pool || requested_pool>MAX_POOL) {
        fprintf(stderr,"A 16..512-byte JK_GATEWAY_TOKEN and valid port/pool are required.\n"); return 2;
    }
    action.sa_handler=stop;
    sigaction(SIGINT,&action,NULL); sigaction(SIGTERM,&action,NULL);
    if(!connect_broker(address,(unsigned)port,token,info)) { failure("Broker_connect_or_info",errno); goto cleanup; }
    if(!open_session(info,(unsigned)requested_pool)) goto cleanup;
    last_report=milliseconds();
    while(!stopping) {
        struct pollfd wait={broker,POLLIN,0};
        if(!pump_broker() || !pump_directplay() || !renew_retired_surrogate()) goto cleanup;
        if(milliseconds()-last_report>=10000) {
            printf("{\"event\":\"stats\",\"retail_clients\":%u,\"received_packets\":%llu,\"sent_packets\":%llu,\"lost_packets\":%llu}\n",
                remote_count,incoming_packets,outgoing_packets,lost_packets);
            if(!send_frame(7,0,0,NULL,0)) goto cleanup;
            last_report=milliseconds();
        }
        poll(&wait,1,2);
    }
    exit_code=0;
cleanup:
    odp_close(dp);
    if(broker>=0) close(broker);
    fprintf(stderr,"{\"event\":\"stopped\",\"exit_code\":%d}\n",exit_code);
    return exit_code;
}
