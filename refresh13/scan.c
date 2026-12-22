/* Calibration only. Consume one complete, read-only Y0 Y1 Cb Cr stripe.
 * A map is provisional until all 164 stripes and the inter-frame vote pass.
 * Caller starts with zeroed Scan and an empty output (body already set).
 * No global job pointer, RAW access, I/O or allocation here. */
#include "map.h"

enum { W=3936, H=2624, BANDS=H/16, MIN_LINE=32, PROMOTE=8, LIGHT=12 };
#define LOCAL static __attribute__((noinline))

/* Keep recent short column runs as ordinary points. On the eighth hit
 * remove just that run, preserving raster order. Long columns never need
 * a per-column counter array or thousands of point entries. */
LOCAL int hit(Map *m, unsigned x, unsigned y)
{
    for (unsigned i=0; i<m->nl; ++i) {
        Line *l=&m->line[i];
        if (!l->horizontal && l->axis==x && l->hi+1u==y) {
            l->hi=y;
            return 1;
        }
    }
    unsigned row=y;
    for (unsigned i=m->np; i; ) {
        const Point *p=&m->pt[--i];
        if (p->y+1u < row) break;
        if (p->x!=x || p->y+1u!=row) continue;
        --row;
        if (y-row==PROMOTE-1) {
            if (m->nl==4 || x<2 || x>=W-2) return 0;
            Line *l=&m->line[m->nl++];
            l->axis=x; l->lo=row; l->hi=y; l->horizontal=0;
            unsigned dst=i;
            for (; i<m->np; ++i)
                if (m->pt[i].x!=x) m->pt[dst++]=m->pt[i];
            m->np=dst;
            return 1;
        }
    }
    if (m->np==96) return 0;
    m->pt[m->np++]=(Point){x,y};
    return 1;
}

LOCAL int run(Map *m, unsigned y, unsigned first, unsigned end)
{
    if (end-first>=PROMOTE) {
        if (end-first<MIN_LINE || m->nl==4 || !(y&15) || (y&15)==15)
            return 0;  /* no vertical donor across a DMA boundary */
        /* One horizontal run also covers crossings of existing columns.
         * Do not split a continuous column at each crossing. */
        for(unsigned i=0;i<m->nl;i++){
            Line *v=&m->line[i];
            if(!v->horizontal && v->hi+1u==y && v->axis>=first && v->axis<end)
                v->hi=y;
        }
        Line *l=&m->line[m->nl++];
        l->axis=y; l->lo=first; l->hi=end-1; l->horizontal=1;
    } else {
        for (unsigned x=first; x<end; ++x)
            if (!hit(m,x,y)) return 0;
    }
    return 1;
}

LOCAL int row_hits(Map *m, const unsigned char *p, unsigned y)
{
    unsigned start=0, end=0;
    for (unsigned x=0; x<W; x+=2,p+=4) {
        /* One aligned little-endian load screens the common dark pair.
         * After adding 16, chroma 112..143 has top bits 100. A carry
         * from Cb always makes Cb fail the mask, forcing the exact path. */
        unsigned pair;
        __builtin_memcpy(&pair,__builtin_assume_aligned(p,4),4);
        if (((pair+0x10100000u)&0xe0e0f8f8u)==0x80800000u) continue;
        /* Dark-field test; favour Y for locating an off-colour pair to
         * avoid doubling a bright column just because it shares chroma. */
        unsigned mask=(p[0]>=LIGHT) | ((p[1]>=LIGHT)<<1);
        if (!mask) {
            if ((unsigned)(p[2]-112)<32 && (unsigned)(p[3]-112)<32)
                continue;
            mask=3;
        }
        unsigned left=x+(mask==2);
        if (left!=end) {
            if (!run(m,y,start,end)) return 0;
            start=left;
        }
        end=x+1+(mask!=1);
    }
    return run(m,y,start,end);
}

int scan_band(Map *m, Scan *s, const unsigned char *strip, unsigned block)
{
    if (!m || !s || !strip || ((unsigned long)strip & 3) ||
        block>=BANDS || s->work[0]!=block ||
        m->np>96 || m->nl>4) return 0;
    s->work[0]=BANDS; /* poison the sequence on a partial stripe */
    for (unsigned r=0; r<16; ++r, strip+=2*W) {
        /* Shift the phase across rows. Reject dim veiling light as well as
         * strong leakage, without counting every pixel of a valid line. */
        for (unsigned x=r*2; x<W; x+=32) {
            const unsigned char *p=strip+2*x;
            if ((p[0]|p[1])>=8 && ++s->work[1]>2048) return 0;
        }
        if (!row_hits(m,strip,block*16+r)) return 0;
    }
    if (block==BANDS-1) {
        for (unsigned i=0; i<m->nl; ++i) {
            const Line *l=&m->line[i];
            if (l->hi+1u-l->lo<MIN_LINE) return 0;
        }
    }
    s->work[0]=block+1;
    return 1;
}
