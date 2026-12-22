/* Only the encoder owns the private signed 16x8 tile. No in-place DMA edits.
 * A 32-bit neighbourhood per row includes a halo for donors across tile edges. */
#include "state.h"
static SMALL void region(const Map *m,U *mask,U left,U top)
{
    zero(mask,64);
    for(U i=0;i<m->np;i++){
        U x=m->pt[i].x+8-left, y=m->pt[i].y-top;
        if(x<32 && y<16) mask[y]|=1u<<x;
    }
    for(U i=0;i<m->nl;i++){
        const Line *l=m->line+i;
        for(U k=0;k<(l->horizontal?32:16);k++){
            U pos=k+(l->horizontal?left-8:top);
            if(pos<l->lo||pos>l->hi) continue;
            U x=l->horizontal?k:l->axis+8-left;
            U y=l->horizontal?l->axis-top:k;
            if(x<32&&y<16) mask[y]|=1u<<x;
        }
    }
}

static SMALL int donor(const Byte *p,U x,U y,U plane)
{
    return p[7872*y+2*(x&~1u)+(plane?plane+1:(x&1))];
}

/* Choose the smaller gradient at the closest radius with a clean pair.
 * 4:2:2 donors span both component pixels. No pair means keep the sample. */
static SMALL void interpolate(short *dst,U *mask,U left,U c,U y,U plane)
{
    U x=left+c, bits=(plane?3u:1u)<<(c+8);
    const Byte *src=RAM->strip;
    for(U d=1;d<=3;d++){
        U dx=d<<!!plane;
        int best=256,sum=0;
        if(x>=dx && x+dx<3936 && !(mask[y]&((bits>>dx)|(bits<<dx)))){
            int a=donor(src,x-dx,y,plane), b=donor(src,x+dx,y,plane);
            best=a>b?a-b:b-a;
            sum=a+b;
        }
        if(y>=d && y+d<16 && !((mask[y-d]|mask[y+d])&bits)){
            int a=donor(src,x,y-d,plane), b=donor(src,x,y+d,plane);
            if((a>b?a-b:b-a)<best){ best=0; sum=a+b; }
        }
        /* A crossing may lack both orthogonal pairs. Seek a bracket
         * on a diagonal inside the very same DMA stripe. */
        if(best==256 && y>=d && y+d<16 && x>=dx && x+dx<3936 &&
           !(mask[y-d]&(bits>>dx)) && !(mask[y+d]&(bits<<dx))){
            sum=donor(src,x-dx,y-d,plane)+donor(src,x+dx,y+d,plane);
            best=0;
        }
        if(best<256){ *dst=(short)((sum+1)/2-128); return; }
    }
}

void repair(const Byte *ctx,const Byte *band,U left)
{
    State *p=RAM;
    U index=W(ctx,0x1c10);
    if(index>=328 || left>=3936 || left%16 || index/2!=p->row/16 ||
       band!=p->strip+(index%2)*8*7872) return;
    U mask[16];
    region(&p->shot,mask,left,p->row);
    short *tile=(short *)0x5d000000;
    for(U i=0;i<8;i++){
        U y=(index%2)*8+i;
        U bits=(mask[y]>>8)&65535;
        for(U c=0;bits;c++,bits>>=1){
            if(bits&1) interpolate(tile+64*(c/8)+i*8+c%8,mask,left,c,y,0);
            if(!(c&1) && (bits&3)){
                for(U t=1;t<=2;t++)
                    interpolate(tile+64*(t+1)+i*8+c/2,mask,left,c,y,t);
            }
        }
    }
}
