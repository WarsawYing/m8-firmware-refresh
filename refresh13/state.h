#include "map.h"
typedef unsigned char Byte;
typedef unsigned U;
#define W(p,n) (*(const U *)((const Byte *)(p)+(n)))
#define H(p,n) (*(const unsigned short *)((const Byte *)(p)+(n)))
#define PAGE (*(volatile Byte *)0x153200)
#define RAM ((State *)0x153800)
#define SMALL __attribute__((noinline))
enum {HOME,ARMED,READING,NEXT,REVIEW,APPLIED,FAILED,EMPTY,DISABLED,LOADED,IOERR,LATEST,PREVIOUS};
typedef struct {
    const Byte *strip;   // only during a synchronous call to stock_encode
    U mask[8];           // 246 tile columns
    U row,expected;
    Map shot;
    volatile U busy,stage,frames,progress,body;
    Map active,frameset[3],candidate;
    Scan scan;
    U storage[280];
    U iso,ticks,scale;
} State;
_Static_assert(sizeof(State)<=0x1000,"retired test encoder payload");
_Static_assert(sizeof(Map)==428,"map ABI");
extern U claim(volatile U *);
extern void copy(void *,const void *,U);
extern void zero(void *,U);
extern int archive(Map *,U,U,void *);
