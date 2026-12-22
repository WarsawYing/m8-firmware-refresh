/* User-initiated GUI operations only. The caller owns the shared buffer
 * for this transaction. No card operation in the encoder. */
#include "state.h"

extern void *file_open(const char *, const char *);
extern U file_size(void *);
extern U file_read(void *, void *, U);
extern U file_write(void *, const void *, U);
extern int file_close(void *);

typedef struct {
    U magic,version,generation;
    Map map;
    U crc;
} Record;
_Static_assert(sizeof(Record)==444 && 2*sizeof(Record)<=1120,"card layout");
enum { MAGIC = 0x3350384d, VERSION = 1 };

static SMALL U checksum(const Record *r){
    U crc=~0u;
    const Byte *p=(const Byte *)r;
    for(U i=0;i<sizeof(*r)-4;i++){
        crc^=p[i];
        for(U k=0;k<8;k++) crc=(crc>>1)^((0u-(crc&1))&0xedb88320u);
    }
    return ~crc;
}

static SMALL int valid(const Map *m,U body){
    if(m->body!=body || m->np>96 || m->nl>4 || !(m->np|m->nl)) return 0;
    for(U i=0;i<m->np;i++)
        if(m->pt[i].x>=3936 || m->pt[i].y>=2624) return 0;
    for(U i=0;i<m->nl;i++){
        const Line *l=&m->line[i];
        U a=l->axis;
        if(l->hi<l->lo+31u) return 0;
        if(l->horizontal){
            if(l->horizontal!=1 || a>=2624 || !(a&15) || (a&15)==15 || l->hi>=3936) return 0;
        }else if(a<2 || a>=3934 || l->hi>=2624) return 0;
    }
    return 1;
}

static SMALL int transfer(U slot,Record *r,U writing){
    const char *path=slot?"\\M8PIXEL1.M13":"\\M8PIXEL0.M13";
    void *f=file_open(path,writing?"wb":"rb");
    if(!f) return 0;
    U size=0;
    if(writing) size=file_write(f,r,sizeof(*r));
    else if(file_size(f)==sizeof(*r)) size=file_read(f,r,sizeof(*r));
    return !file_close(f) && size==sizeof(*r);
}

static SMALL int read_slot(U slot,Record *r,U body){
    if(!transfer(slot,r,0) || r->magic!=MAGIC || r->version!=VERSION ||
       r->crc!=checksum(r)) return 0;
    if(r->generation) return valid(&r->map,body);
    /* Generation zero is reserved for the pre-provisioned empty template. */
    const Byte *p=(const Byte *)&r->map;
    for(U k=0;k<sizeof(Map);k++) if(p[k]) return 0;
    return 1;
}

static SMALL int save(U slot,Record *src,Record *dst,Map *m){
    if(src->generation==~0u) return 0;
    dst->generation=src->generation+1;
    copy(&dst->map,m,sizeof(Map));
    dst->crc=checksum(dst);
    if(!transfer(slot,dst,1) || !transfer(slot,src,0)) return 0;
    for(U k=0;k<sizeof(*dst);k++)
        if(((Byte *)src)[k]!=((Byte *)dst)[k]) return 0;
    return 1;
}

int archive(Map *m,U body,U mode,void *work){
    Record *r=(Record *)work;
    if(!body || mode>2 || (mode==2 && !valid(m,body))) return 0;
    int a=read_slot(0,r,body), b=read_slot(1,r+1,body);
    /* A damaged slot still permits recovery, never replacement. */
    if(!(a|b) || (mode && !(a&&b))) return 0;
    if(a && b && r[0].generation && r[0].generation==r[1].generation) return 0;
    U last=b && (!a || r[1].generation>r[0].generation);
    if(mode==2) return save(last^1,r+last,r+(last^1),m);
    Record *chosen=r+(last^mode);
    if(!chosen->generation) return 0;
    copy(m,&chosen->map,sizeof(Map));
    return 1;
}
