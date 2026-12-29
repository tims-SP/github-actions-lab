#include <stdio.h>
#include <assert.h>
#include <time.h>
#include "Counter.h"
#include "Snapshot.h"
int main(void) {
    Counter* c = Counter_create(1);
    Counter_add(c, 2);
    assert(Counter_get(c) == 3);
    Snapshot s = Counter_snapshot(c);
    assert(s.count == 3 && s.valid);
    for (int r=0;r<7;r++) {
        struct timespec a,b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for(int i=0;i<1000000;i++) Counter_add(c,1);
        clock_gettime(CLOCK_MONOTONIC,&b);
        assert(Counter_get(c) == 3+(r+1)*1000000);
        printf("ns/call %.3f\n", ((b.tv_sec-a.tv_sec)*1e9+b.tv_nsec-a.tv_nsec)/1e6);
    }
    Counter_destroy(c);
    puts("PASS generated C ABI object + record + destruction");
}
