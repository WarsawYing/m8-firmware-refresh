#include "state.h"
extern void old_key(void *,int),old_content(void *),old_title(void *);
extern void redraw(void *);
extern void tick(Byte *,U,U,U,U,U,U);
static int idle(void);
extern U queue_count(const volatile Byte *,U);
static SMALL void schedule(Byte *dlg){
    if(RAM->stage==ARMED || RAM->stage==READING || !idle())
        tick(dlg+0x60,0x271e,250,1,0,0,0);
}
extern void draw_text(int,int,const char *,int),fill_box(int,int,int,int,int);
extern int edit_format(char *,const char *,...);
extern int fallback_timer(Byte *,void *);
extern void *try_buffer(void *,U);
extern void free_buffer(void *);
#define WHITE 0x3ffff
#define GREY 0x3bdf7
#define GOLD 0x3fd20
/* Application job owner, producer at +9680, writer at producer+8960.
 * An open writer, retained handle or queued current job vetoes GUI I/O. */
static SMALL int idle(void){
    volatile Byte *owner=*(volatile Byte *volatile *)0xd421c;
    if((U)owner<0x100000 || (U)owner>0x3fe0000 || ((U)owner&3)) return 0;
    volatile Byte *writer=owner+0x9680+0x8960;
    return !*(volatile U *)(owner+0x17e2c) && !writer[0x4220] &&
        !*(volatile U *)(writer+0x42b4) && !queue_count(owner+0x16550,0);
}
static SMALL int storage(State *p,U mode){
    void *obj=*(void **)0xd422c;
    if(!p->body||!obj||!try_buffer(obj,0)) return 0;
    int ok=idle() && archive(&p->candidate,p->body,mode,p->storage);
    free_buffer(obj);
    if(ok) copy(&p->active,&p->candidate,sizeof(Map));
    return ok;
}
static SMALL void home_action(State *p,int k){
        if(!idle()) return;
        if(k=='s'){
            p->frames=p->progress=0;
            p->stage=ARMED;
        }else if(k=='u'){
            p->active.body=0;
            p->stage=DISABLED;
        }else if(p->body && (k=='r'||k=='d')) p->stage=k=='r'?LATEST:PREVIOUS;
}

static SMALL void action(State *p,int k){
    U stage=p->stage;
    if(k=='l'||k=='i'){
        p->stage=HOME;
        PAGE=0;
        return;
    }
    if(stage==ARMED||stage==READING) return;
    if(stage==REVIEW){
        if(k=='s' && idle()){
            if(storage(p,2)) p->stage=APPLIED;
            else p->stage=IOERR;
        }else if(k=='r' && idle()){
            copy(&p->active,&p->candidate,sizeof(Map));
            p->stage=LOADED;
        }
    }else if(stage==NEXT){
        if(k=='s' && idle()){p->progress=0;p->stage=ARMED;}
    }else if(stage==HOME){
        home_action(p,k);
    }else if(stage==LATEST || stage==PREVIOUS){
        if(k=='s' && idle()) p->stage=storage(p,stage==PREVIOUS)?LOADED:IOERR;
    }else if(k=='s') p->stage=HOME;
}

void key13(void *dlg,int key){
    int k=key&255;
    State *p=RAM;
    if(PAGE!=3){
        if(PAGE==1||k!='d'){old_key(dlg,key);return;}
        PAGE=3;
    }else{
        if(k!='i' && k!='l' &&
           (p->stage==ARMED || p->stage==READING || !idle())) return;
        if(claim(&p->busy)) return;
        action(p,k);
        p->busy=0;
        if(k=='i'){old_key(dlg,key);return;}
    }
    if(PAGE==3) schedule(dlg);
    redraw(dlg);
}

int timer13(Byte *app,void *event){
    Byte *dlg=app+0x70a4;
    if(PAGE==3 && W(dlg,0)==0x2b2a0 && *(Byte **)0x17fe44==dlg && !(dlg[32]&4)){
        redraw(dlg);
        schedule(dlg);
        return 0;
    }
    return fallback_timer(app,event);
}

void title13(void *dlg){
    if(PAGE!=3){old_title(dlg);return;}
    static const char title[]="JPG Pixel Mapping";
    draw_text(8,4,title,0x4ffff);
    static const char footer[]="LEFT Back    INFO Exit";
    draw_text(8,216,footer,GREY);
}

static SMALL void counts(const Map *m){
    char buf[40];
    edit_format(buf,"Pixels %u    Lines %u",m->np,m->nl);
    draw_text(8,91,buf,WHITE);
}

static SMALL void guide(State *p,U stage){
    U k=p->frames;
    char buf[32];
    edit_format(buf,"Dark frame %u / 3",k+(stage!=NEXT));
    draw_text(8,42,buf,0x4ffff);
    draw_text(8,88,stage==NEXT?"SET Prepare next shot":
              stage==ARMED?"Cap on. Press shutter":"Scanning JPG",GOLD);
    if(stage==NEXT && k>0 && k<=3){
        char summary[40];
        Map *f=&p->frameset[k-1];
        edit_format(summary,"Pixels %u    Lines %u",f->np,f->nl);
        draw_text(8,124,summary,WHITE);
    }else draw_text(8,124,!k && stage==ARMED?"Full JPG   Try ISO 160  1/500":
                    "Full JPG   Keep ISO + speed",WHITE);
    U bars=stage==NEXT?164:p->progress;
    fill_box(8,174,294,9,0x4208);
    if(bars && bars<=164) fill_box(8,174,(bars*460)>>8,9,0xf800);
}
static SMALL void message(State *p,U stage){
        const char *msg=stage==APPLIED?"Saved and verified":
            stage==LOADED?"JPG map on":
            stage==DISABLED?"JPG map off":
            stage==IOERR?"SD / body check failed":
            stage==EMPTY?"No stable defects":"Check cap / exposure";
        draw_text(8,52,msg,0x4ffff);
        if(stage==LOADED||stage==APPLIED) counts(&p->active);
        else draw_text(8,96,p->active.body?"JPG map on":"Factory only",WHITE);
        draw_text(8,163,"SET Return",GOLD);
}

static SMALL void result(State *p,U stage){
    if(stage==PREVIOUS||stage==LATEST){
        draw_text(8,66,stage==LATEST?"Load latest?":"Load previous?",0x4ffff);
        draw_text(8,140,"SET Load",GOLD);
    }else if(stage==REVIEW){
        draw_text(8,42,"Review correction",0x4ffff);
        counts(&p->candidate);
        draw_text(8,139,"SET Save + apply",GOLD);
        draw_text(8,171,"RIGHT Apply in RAM",WHITE);
    }else{
        message(p,stage);
    }
}
static SMALL void home(State *p){
        draw_text(8,32,p->active.body?"JPG map on":"Factory only",0x4ffff);
        draw_text(8,59,"Full JPG   Try ISO 160  1/500",GREY);
        static const char start[]="SET Start";
        draw_text(8,84,start,GOLD);
        draw_text(8,107,"UP Factory only",WHITE);
        if(p->body){
            draw_text(8,137,"RIGHT Load latest",WHITE);
            draw_text(8,167,"DOWN Load previous",WHITE);
        }else draw_text(8,153,"Shoot JPG to unlock load",GREY);
}

void content13(void *dlg){
    if(PAGE!=3){
        old_content(dlg);
        if(PAGE!=1) draw_text(8,195,"DOWN Pixel mapping",GREY);
        return;
    }
    State *p=RAM;
    U stage=p->stage;
    if(stage!=READING && stage!=ARMED && !idle()){
        draw_text(8,75,"Card busy",GOLD);
        return;
    }
    if(stage==HOME){
        home(p);
    }else if(stage<=NEXT) guide(p,stage);
    else result(p,stage);
}
