#include "state.h"
extern int stock_encode(const Byte *,const Byte *,void *,U);

static SMALL int contains(const Map *m,Point pt){
    for(U i=0;i<m->np;i++)
        if(m->pt[i].x==pt.x && m->pt[i].y==pt.y) return 1;
    return 0;
}

static SMALL int intersect(const Map *m,Line *line){
    for(U i=0;i<m->nl;i++){
        const Line *l=m->line+i;
        if(l->axis!=line->axis||l->horizontal!=line->horizontal) continue;
        U lo=l->lo>line->lo?l->lo:line->lo;
        U hi=l->hi<line->hi?l->hi:line->hi;
        if(hi>=lo+31){line->lo=lo;line->hi=hi;return 1;}
    }
    return 0;
}

/* Candidate never aliases the table used by an in-flight JPG. */
static SMALL U vote(State *p){
    Map *a=p->frameset,*out=&p->candidate;
    zero(out,sizeof(Map));
    out->body=a->body;
    for(U j=0;j<2;j++){
        for(U i=0;i<a[j].np;i++){
            Point pt=a[j].pt[i];
            if(!contains(a+2,pt) && (j || !contains(a+1,pt))) continue;
            if(contains(out,pt)) continue;
            if(out->np==96) return FAILED;
            out->pt[out->np++]=pt;
        }
    }
    for(U i=0;i<a->nl;i++){
        Line line=a->line[i];
        if(intersect(a+1,&line)&&intersect(a+2,&line))
            out->line[out->nl++]=line;
    }
    return out->nl||out->np?REVIEW:EMPTY;
}

/* The first photograph supplies the reference exposure. No auto ISO or
 * shutter changes by the patch. Keep the original EXIF numerator and scale. */
static SMALL int same_recipe(State *p,const Byte *job,U first){
    U iso=H(job,0x66), ticks=W(job,0x68), scale=W(job,0x6c);
    if(!ticks || !scale || (iso!=160 && iso!=320 && iso!=640 && iso!=1250 && iso!=2500))
        return 0;
    if(first){p->iso=iso;p->ticks=ticks;p->scale=scale;}
    return p->iso==iso && p->ticks==ticks && p->scale==scale;
}
static SMALL void dark(State *p,const Byte *job,const Byte *strip,U n){
    U frame=p->frames;
    if(frame>=3 || (p->stage==ARMED?n!=0:n==0) || p->progress!=n ||
       !p->body || W(job,0xcc)!=p->body || job[0x21a] ||
       !same_recipe(p,job,!frame && !n)){
        p->stage=FAILED;
        return;
    }
    Map *m=p->frameset+frame;
    if(!n){
        zero(&p->scan,sizeof(Scan));
        zero(m,sizeof(Map));
        m->body=p->body;
        p->stage=READING;
    }
    if(!scan_band(m,&p->scan,strip,n)){p->stage=FAILED;return;}
    p->progress=n+1;

}

static SMALL void mark(State *p,const Byte *strip,U x){
    p->mask[x>>9]|=1u<<((x>>4)&31);
    p->strip=strip;
}

static SMALL void prepare(State *p,const Byte *strip,U n){
    const Map *m=&p->shot;
    U y=n*16;
    p->row=y;
    zero(p->mask,32);
    for(U i=0;i<m->np;i++)
        if(m->pt[i].y/16==n) mark(p,strip,m->pt[i].x);
    for(U i=0;i<m->nl;i++){
        const Line *l=m->line+i;
        if(l->horizontal){
            if(l->axis/16==n)
                for(U x=l->lo/16;x<=l->hi/16;x++) mark(p,strip,x*16);
        }else if(l->lo<y+16 && l->hi>=y) mark(p,strip,l->axis);
    }
}

/* Called from the sole full-size capture encoder call site. GUI may change
 * active between strips. Only block zero snapshots it. No job is retained. */
static SMALL void begin(State *p,const Byte *job,const Byte *strip,U n){
    if(!n){
        U body=W(job,0xcc);
        if(p->body && p->body!=body){
            p->active.body=0;
            p->stage=FAILED;
        }
        p->body=body;
        if(p->stage!=ARMED && p->stage!=READING && body && body==p->active.body){
            copy(&p->shot,&p->active,sizeof(Map));
            p->expected=1;
        }
    }
    if((!n && p->stage==ARMED) || p->stage==READING) dark(p,job,strip,n);
}

int encode13(const Byte *ctx,const Byte *strip,void *dest,U n){
    State *p=RAM;
    p->strip=0;
    if(!n) p->expected=0;
    const Byte *job=(const Byte *)W(ctx-0x47c0,0x4634);
    int held=0;
    if(job && strip && !((U)strip&3) && W(ctx,12)==1 && W(ctx,0x68)==3936 &&
       W(ctx,0x6c)==2624 && W(ctx,0x18)==246 && W(ctx,0x24)==8 && n<164){
        if(!n || p->stage==READING){
            if(!claim(&p->busy)){
                begin(p,job,strip,n);
                held=n==163 && p->stage==READING;
                if(!held) p->busy=0;
            }else if(p->stage==ARMED || p->stage==READING) p->stage=FAILED;
        }
        if(p->expected==n+1 && W(job,0xcc)==p->shot.body){
            prepare(p,strip,n);
            p->expected=n+2;
        }
    }else if(p->stage==READING || (!n && p->stage==ARMED)){
        p->stage=FAILED;
    }
    int r=stock_encode(ctx,strip,dest,n);
    p->strip=0;
    if(r){
        p->expected=0;
        if(p->stage==READING) p->stage=FAILED;
    }
    if(held){
        if(!r){
            p->frames++;
            p->stage=p->frames==3?vote(p):NEXT;
        }
        p->busy=0;
    }
    return r;
}
