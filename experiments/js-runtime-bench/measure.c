#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <spawn.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <time.h>
#include <errno.h>
extern char **environ;
static double ms(struct timeval v){return v.tv_sec*1000.0+v.tv_usec/1000.0;}
static double t(void){struct timespec s; clock_gettime(CLOCK_MONOTONIC,&s);return s.tv_sec*1000.0+s.tv_nsec/1e6;}
int main(int argc,char **argv){
 if(argc<4)return 125;
 pid_t pid; int status; struct rusage u;
 double start=t();
 int e=posix_spawn(&pid,argv[3],NULL,NULL,argv+3,environ);
 if(e){fprintf(stderr,"posix_spawn: %d\n",e);return 125;}
 FILE *f=fopen(argv[2],"w");if(f){fprintf(f,"%d\n",pid);fclose(f);}
 while(wait4(pid,&status,0,&u)<0){if(errno!=EINTR)return 125;}
 double elapsed=t()-start;
 int rc=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
 f=fopen(argv[1],"w");if(!f)return 125;
 fprintf(f,"{\"wall_ms\":%.6f,\"user_cpu_ms\":%.6f,\"system_cpu_ms\":%.6f,\"peak_rss_kib_wait4\":%ld,\"minor_faults\":%ld,\"major_faults\":%ld,\"voluntary_switches\":%ld,\"involuntary_switches\":%ld,\"exit_code\":%d}\n",elapsed,ms(u.ru_utime),ms(u.ru_stime),u.ru_maxrss,u.ru_minflt,u.ru_majflt,u.ru_nvcsw,u.ru_nivcsw,rc);fclose(f);return rc;
}
