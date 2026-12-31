/* Laboratory only. Run continuations serially from one private join.
 * Each seat writes only its own counter, continuing the tick index.
 * No application thread other than the simulation loop advances in a child.
 * Errors and timeouts invalidate the entire pair. */
#include <signal.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <errno.h>
static unsigned continuation;
static uint64_t anchor;
unsigned long long lab_epoch(void) {return anchor;}
int lab_branch(void) { return continuation; }
static void twin(void) {
    if (drills || pair->cap || pair->frames>36000 || strcmp(env("SBX_TWIN"),"1"))
        fail("paired test only");
    pid_t parent=getpid();
    anchor=ns()/1000000ULL;
    /* Snapshot the single simulation thread. Both arms see the same
     * remaining join queue, even if the launcher receives later messages. */
    fflush(NULL);
    pid_t pid0=fork();
    if(pid0<0) fail("snapshot failed");
    if(pid0) {
        int st=0; pid_t rc;
        do { rc=waitpid(pid0,&st,0); } while(rc<0 && errno==EINTR);
        if(rc!=pid0 || !WIFEXITED(st) || WEXITSTATUS(st)!=0)
            fail("invalid pair");
        __atomic_store_n(&pair->done[seat],1,__ATOMIC_RELEASE);
        frame=pair->frames;
        return;
    }
    if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent) _exit(77);
    parent=getpid();
    for (int i=0;i<2;i++) {
        fflush(NULL);
        pid_t pid=fork();
        if (pid<0) fail("could not start continuation");
        if (!pid) {
            if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent) _exit(77);
            signal(SIGALRM,SIG_DFL);
            alarm(90);
            continuation=i;
            fprintf(stderr,"LAB_CONTINUATION %d\n",i);
            return;
        }
        int status=0;
        pid_t complete;
        do { complete=waitpid(pid,&status,0); } while (complete<0 && errno==EINTR);
        if (complete!=pid || !WIFEXITED(status) || WEXITSTATUS(status)!=0)
            fail("continuation failed");
    }
    _exit(0);
}
