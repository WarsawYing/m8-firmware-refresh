#include <stdint.h>
typedef uint32_t U;
typedef uint8_t B;
#define W(p,n) (*(volatile U*)((B*)(p)+(n)))
#define H(p,n) (*(volatile uint16_t*)((B*)(p)+(n)))
#define PTR(a) (*(B* volatile *)(a))
#define FN __attribute__((noinline))
#define TIMER(a) ((a)+0x7104)
#define PAGE (*(volatile B*)0x153200)
#define TAG 0x443134a5u
#define S ((volatile State*)0x154700)
#define LAST_RELEASE (*(volatile U*)0x154730)
#define PATH (S->path)
#define PREVIEW 3
#define WAITING 4
typedef struct {
 B mode, iso, row, draft;
 B down, first, path, held;
 B after_half, ev, queued, sent; // ev: 0 off, 1 initial, 2 final. Sent never implies visible.
 U at, pressed, deadline, serial;
 U lastTop;
 B restore,tries,spare,blocked;
 B guard,badiso,badev,meter; // 0 fresh, 1 released, 2 first press held
} State;
_Static_assert(sizeof(State)==40 && __builtin_offsetof(State,guard)==36,"state");
extern uint64_t stamp(U);
extern U now(void),gate(B*),idle(void),lock(void),unlock(void);
extern B *profile(void),*alloc(B*);
extern void post(B*,B*),alarm14(B*,U,U,U,U,U,U),stop(B*);
extern int body(B*,U,U),native_body(B*,B*),readbody(B*,U*);
extern void panel(B*,int);
extern void evstep(B*,U),draw(int,int,const char*,int),repaint(B*),scan(B*);
extern int oldtimer(B*,B*),oldkey(B*,int);
extern void oldcontent(B*),oldtitle(B*);
static inline B *ctx(void){return PTR(0xd421c);}
static FN int valid(B *p){return (U)p>=0x100000 && (U)p<=0x3fd0000 && !((U)p&3);}
static FN int desk(void){return PTR(0x17fe40)&&PTR(0x17fe40)==PTR(0x17fe44);}
static inline int expired(U t){return (int)(t-S->deadline)>=0;}
static FN U iso(void){
 if(!valid(PTR(0xd4230)))return 0xffff;
 B *p=profile();
 return p?H(p,32):0xffff;
}
static FN U value(U left){
 if(S->badiso || !S->iso || (int)left<=0)return left;
 static const uint16_t norm[]={160,320,640,125,250};
 U i=iso();
 return i>4?left:norm[i];
}
// ARM task. The original code writes the true remaining count on return.
int top14(B *dev,U selector,U n){
 U v=value(n);
 int rc=body(dev,selector,v);
 if(S->iso)S->lastTop=rc?~0u:v;
 return rc;
}
static FN void update(B *c,int force){
 B *card=c+0x1829c;
 if(W(card,8)!=1)return;
 U n=W(card,4),v=value(n);
 if(force||v!=S->lastTop){
  int rc=body(c+0x50c0,8,v);
  S->lastTop=rc?~0u:v;

 }
}
void applied14(B *c){
 if(S->iso && !S->ev)update(c,0);
}
static FN int room(B *q){
 return valid(q) && ((W(q,0x1b8)-W(q,0x1bc)-1)&63)>=4 &&
     ((W(0x173aa4,0x804)-W(0x173aa4,0x800))&511)>=4;
}
// Coalesce requests. Only the main task submits LCD and OVF commands.
static FN int request14(U preview){
 lock();
 B *q=PTR(0xd4208);
 int ok=S->queued;
 if(!ok && room(q)){
  B *m=alloc((B*)0x173aa4);
  if(m){
   W(m,0)=0x272b; W(m,4)=0; W(m,8)=8; W(m,12)=preview; W(m,16)=TAG;
   S->queued=1; post(q,m);ok=1;
  }
 }
 unlock();
 return ok;
}
static inline int notify14(void){return request14(0);}
static FN int metering(B *a);
static FN int ready(B *a);
static FN U currentEV(void){
 B *p=valid(PTR(0xd4230))?profile():0;
 return p?H(p,34):19;
}
static inline int bias(void){
 U v=currentEV();
 return v<=18 && v!=9;
}
int body14(B *c,B *msg){
 if(W(msg,16)!=TAG || W(msg,8)!=8)return native_body(c,msg);
 S->queued=0;
 B *a=PTR(0xd4220);
 U phase=S->ev;
 int ev=!S->badev && phase && phase!=WAITING && valid(a) && H(a,0x2548c)==1 &&
     !a[0x25741] && !(a[0x25744]&1) && desk() && !expired(now());
 if(phase==PREVIEW){
  // Only the main task reads the body for an automatic reminder. Drop
  // stale work, including release, a dial turn or a new shot during I/O.
  U serial=S->serial;
  if(!ev || (U)(now()-(S->deadline-600))>100 || !bias() || !metering(a) ||
     S->ev!=PREVIEW || serial!=S->serial || H(a,0x2548c)!=1 ||
     !ready(a) || (U)(now()-(S->deadline-600))>100)return 0;
 }
 if(!ev && S->sent){
  // An ambiguous ON always needs an explicit OFF. One bounded retry.
  if(!body(c+0x50c0,10,0) || !body(c+0x50c0,10,0))
   S->sent=S->blocked=0;
  else S->blocked=1;
 }else if(ev && S->sent!=phase){
  S->meter=2;
  S->blocked=1;S->sent=phase;
  PATH='E';
  if(!body(c+0x50c0,10,1)){S->blocked=0;PATH='Y';}
 }
 if(!ev && (!W(msg,12)||S->iso))update(c,!W(msg,12));
 S->restore=S->blocked||(!ev && S->lastTop==~0u && W(c,0x182a4)==1);
 return 0;
}
static FN int available(B *a){
 B *t=TIMER(a);
 return !t[0x38] || W(t,0x44)==TAG;
}
static FN void later(B *a,U ms){
 B *t=TIMER(a);
 if(t[0x38])stop(t);
 alarm14(t,0x271e,ms,1,TAG,++S->serial,0);
}
static FN void reset(void){
 S->down=S->first=S->ev=0;
}
void cancel14(B *a){
 U phase=S->ev;
 if(!phase&&!S->sent&&!S->restore){
  if(S->guard)S->first=S->down=0;
  return;
 }
 reset();
 if(TIMER(a)[0x38] && W(TIMER(a),0x44)==TAG)stop(TIMER(a));
 ++S->serial;
 if((phase && phase!=WAITING)||S->sent||S->restore){
  S->restore=1;S->tries=2;
  if(!request14(1) && available(a))later(a,100);
 }
}
void release14(B *a){
 if(S->meter && !a[0x2548c]){
  U t=now();
  LAST_RELEASE=t;
  // An automatic ON may have been cancelled before the next scan.
  // Count the 12 s quiet period only after a credible display window.
  S->meter=!(S->sent==PREVIEW && (S->blocked || (int)(S->deadline-t)>380));
 }
 cancel14(a);
}
int timer14(B *a,B *m){
 if(W(m,8)!=TAG)return oldtimer(a,m);
 if(W(m,12)!=S->serial||!available(a))return 0;
 if(S->restore && !S->ev){
  if(S->tries && !notify14() && --S->tries)later(a,100);
  return 0;
 }
 U t=now();
 if(S->ev==WAITING){
  S->ev=0;
  PATH=(a[0x25744]&1)?'N':'G';
  if(t-S->deadline>100 || H(a,0x2548c)!=1 || !ready(a))return 0;
  S->ev=PREVIEW;
  S->deadline=t+600;
  later(a,600);
  if(!request14(1)){S->ev=0;stop(TIMER(a));}
  return 0;
 }
 // One delayed refresh if the next detent has not already requested it.
 // Never step EV here, and never extend the original deadline.
 if(S->ev==1 && !expired(t) && H(a,0x2548c)==1 && metering(a)){
  t=now();
  S->ev=2;
 }else {cancel14(a);return 0;}
 if(expired(t))cancel14(a);
 else {
  later(a,S->deadline-t);
  notify14();
 }
 return 0;
}
static FN int ready(B *a){
 B *c=ctx();
 return !S->restore && !S->blocked && desk() && !a[0x2548d] && !a[0x2548f] && !a[0x254b0] && !a[0x25741] &&
  !(a[0x25744]&1) && valid(c) && W(c,0x182a4)==1 && (int)W(c,0x182a0)>0 &&
  gate(a+0x254a0) && available(a) && idle();
}
void down14(B *a,U k,B *event){
 if(!desk())return;
 if(k=='a'||k=='S'){
  if(k=='a' && (S->meter==2 || S->ev))return;
  cancel14(a);
  if(k=='a' && !S->badev && !S->queued && !S->restore &&
     H(a,0x2548c)==1 && available(a) && bias()){
   U t=now();
   if(!S->meter || t-LAST_RELEASE>=12000){
    S->meter=0;
    PATH='T';
    S->ev=WAITING;
    S->deadline=t;
    later(a,64);
   }
  }
  return;
 }
 if(!S->guard)return;
 if(k=='w'||k=='c'){S->first=S->down=0;return;}
 if(k=='u'||k=='d'||k=='i'){
  // Same 16.16-second message clock and 200 ms cutoff as 0x9a0d4.
  uint64_t ts=(uint64_t)W(event,12)<<32|W(event,8);
  if(stamp(0)-ts>=13108){cancel14(a);return;}
 }
 if(k=='u'||k=='d'){
  if(H(a,0x2548c))return;
  if(now()-S->pressed>=2000)S->held=S->down=0;
  S->held|=1u<<(k&1);
  if(S->down){S->down=255;return;}
  S->pressed=now(); S->down=k;return;
 }
 cancel14(a);
}
// Optional double tap opens the ISO list without changing ISO.
// The low bit distinguishes ASCII up and down. Limit stale state after a lost release.
int chord14(void){
 S->first=0;
 if(S->held && now()-S->pressed<2000){S->down=255;return 1;}
 S->held=S->down=0;
 return 0;
}
void guard14(B *a,U k){

 U t=now(),age=t-S->at;
 int ok=S->down==k && t-S->pressed<=450 && ready(a) &&
     valid(PTR(0xd4230)) && H(PTR(0xd4230),2)!=5;
 S->down=0;
 if(!ok){S->first=0;return;}
 if(S->first==k && age>=65 && age<=450){
  S->first=0;
  panel(a,0);
 }else{S->first=k;S->at=t;}
}
// 0x33674 records the last body event, including C1 (5), not pressure.
// The shutter flags, live 0x33 result, native warning gate and writer still veto.
static FN int contact_event(B *c){
 U event=W(c,0x17e38);
 return (event==0 || (event==5 && S->after_half==255)) && !*(volatile B*)0x169cc8;
}
static FN int metering(B *a){
 PATH='G';
 if(S->badev || !ready(a) || !room(PTR(0xd4208)))return 0;
 B *c=ctx();
 PATH='B';
 if(!contact_event(c)||!valid(PTR(0xd4230)))return 0;
 U reply[16]; reply[8]=reply[12]=0;
 PATH='R';
 if(readbody(c+0x50c0,reply)||!reply[8])return 0;
 PATH='M';
 if(reply[8]!=1)return 0;
 PATH=reply[12]==3?'L':'P';
 if(reply[12]!=2)return 0;
 if(H(a,0x2548c)!=1 || !ready(a) || !contact_event(c))return 0;
 PATH=S->sent&&!S->blocked?'Y':'Q';
 return 1;
}
void wheel14(B *a,U k){
 if((k!='c'&&k!='w') || !metering(a))return;
 B *p=profile();
 if(!p || H(p,34)>18 || !room(PTR(0xd4208)))return;
 U t=now();
 int live=S->ev && S->ev<PREVIEW && S->sent && S->sent<PREVIEW && !S->blocked && !expired(t);
 if(live && (k=='c'?H(p,34)>0:H(p,34)<18))
  evstep(a,k);
 S->ev=live?2:1;S->deadline=t+1000;
 if(!notify14()){cancel14(a);return;}
 later(a,live?1000:160);
}

// The settings view reuses the existing INFO dialog. No LUT scan on D-mode SET.
void setup14(void){
 S->row=0;
 S->draft=S->mode|(S->iso<<1)|(S->guard<<2);
 PAGE=4;
}
int info14(B *dlg,int key){
 int k=key&255;
 if(PAGE!=4){
  if((PAGE!=0&&PAGE!=2)||k!='u')return oldkey(dlg,key);
  setup14();
 }else if(k=='a'||k=='S'||k=='s'){
  if(k=='s'){
   if(!room(PTR(0xd4208)))return 0;
   S->mode=S->draft&1;S->iso=(S->draft>>1)&1;S->guard=(S->draft>>2)&1;
   S->lastTop=~0u;
   reset();notify14();
  }
  PAGE=0;
  return oldkey(dlg,k=='s'?'i':key);
 }else if(k=='i'){
  if(!idle())return 0;
  scan(dlg-0x138);
 }else if(k=='u'){if(S->row)--S->row;}
 else if(k=='d'){if(S->row<2)++S->row;}
 else if(k=='l'||k=='r'){S->draft^=1u<<S->row;}
 else return 0;
 repaint(dlg);
 return 0;
}
#define WHITE 0x3ffff
#define RED 0x3f800
void title14(B *dlg){
 if(PAGE!=4){oldtitle(dlg);return;}
 draw(8,4,"M8-D     Refresh 1.4",0x4ffff);
 draw(8,216,"SET Save    INFO Looks",WHITE);
}
void content14(B *dlg){
 if(PAGE!=4){oldcontent(dlg);return;}
 int a=S->row?WHITE:RED,b=S->row==1?RED:WHITE,c=S->row==2?RED:WHITE;
 draw(12,36,"M8-D Mode",a);
 draw(185,36,S->draft&1?"< On >":"< Off >",a);
 draw(12,67,"Top LCD",b);
 draw(185,67,S->draft&2?"< ISO >":"< Shots >",b);
 draw(12,98,"ISO Key",c);
 draw(185,98,S->draft&4?"< Double >":"< Single >",c);
 U v=currentEV();
 char part[]="OVF -";
 B code=PATH;
 if(code>='A' && code<='Z')part[4]=code;
 draw(12,128,"EV",WHITE);
 draw(60,128,v<=18?(const char*)PTR(0xda120+8*v):"?",WHITE);
 draw(185,128,part,WHITE);
 draw(12,155,"A    Meter + Dial",WHITE);
 B act=*(volatile B*)0x1531fd;
 const char *name=(const char*)0x153201;
 if(S->badiso||S->badev)draw(12,182,"Check ISO / EV",RED);
 else{
  draw(12,182,"Last LUT",WHITE);
  draw(140,182,act==0?"Built-in":(act==1 && name[0] && !name[8]?name:"Unknown"),WHITE);
 }
}

// Called only for the existing EV panel. The stock handler closes it first.
// Never send a display request while its window still owns the focus.
extern int stockevdown(B*,U);
int evclose14(B *dlg,U key){
 int rc=stockevdown(dlg,key);
 if(key!='a' || !desk())return rc;
 B *a=PTR(0xd4220);
 if(!valid(a)||dlg!=a+0x70a4||H(a,0x2548c)!=1||!bias())return rc;
 B *t=TIMER(a);
 // Only the EV panel's own two-second one-shot can still be pending here.
 if(t[0x38] && t[0x39]==1 && W(t,0x34)==2000 && W(t,0x40)==0x271e &&
    !(W(t,0x44)|W(t,0x48)|W(t,0x4c)))stop(t);
 if(!t[0x38]){
  S->meter=0;
  down14(a,key,0);
 }
 return rc;
}

/* MENU owns its children for its entire lifetime. Attach on first normal
 * display only. Rebuilding the parent drops its links, so inspect the live
 * chain rather than trusting a flag in the retired encoder workspace. */
#define LCD ((B*)0x154800)
#define DARK (LCD+0xe0)
extern void row_ctor(B*,const char*,B*,const char *const*,U,U,U,U),relayout(B*);
static const char *const lcd_choices[]={"Shots","ISO",0};
static const char *const dark_choices[]={"Off","On",0};
static FN int main_menu(B *w){
 B *a=PTR(0xd4220);
 return valid(a) && w==a+0x4a84 && W(w,0)==0xec140;
}
static FN U restricted(B *w){
 return (W(w,0x238)&32) || (w-0x4a84)[0x25741];
}
static FN void make_row(B *r,const char *label,B *w,const char *const *list,U color){
 row_ctor(r,label,w,list,1,color,0,0);
 // Initialize the popup count even before the native first paint.
 W(r,0xa8)=2;
 r[0xc0]=0;
}
static FN void set_hidden(B *row,U hide){
 W(row,32)=(W(row,32)&~32u)|hide;
}
void attach14(B *w){
 if(!main_menu(w))return;
 U n=W(w,0x28);
 if(n!=67 && n!=71)return;
 B *prev=0,*p=(B*)W(w,0x2c);
 U mask=0;
 for(U i=0;i<n;i++){
  if(!valid(p)||W(p,0x30)!=(U)w||W(p,0x40)!=(U)prev)return;
  if(p==LCD)mask|=1;
  if(p==DARK)mask|=2;
  if(p==LCD+0x58)mask|=4;
  if(p==DARK+0x58)mask|=8;
  prev=p;
  p=(B*)W(p,0x3c);
 }
 if(p)return;
 U hide=restricted(w)?32:0;
 if(!mask && n==67 && !hide){
  make_row(LCD,"Top LCD",w,lcd_choices,0x73ae);
  make_row(DARK,"M8-D Mode",w,dark_choices,0x9cd3);
 }else if(mask!=15 || n!=71)return;
 U changed=((W(LCD,32)^hide)|(W(DARK,32)^hide))&32;
 set_hidden(LCD,hide);set_hidden(DARK,hide);
 W(LCD,0x44)=S->iso&1;
 W(DARK,0x44)=S->mode&1;
 if(!mask||changed)relayout(w);
}
// 5CA64 copies the draft before dispatch. Reject late/stale SET and always
// put the effective value back. Let the native handler dismiss its popup.
int select14(B *w,B *r,U event){
 if(!main_menu(w))return 0;
 volatile B *slot=r==LCD?&S->iso:&S->mode;
 U v=W(r,0x44),old=*slot;
 if(!event && v<2 && old!=v && !restricted(w) && !w[0x1f40] &&
   W(w,0xbc)==(U)r && W(r,0xa4)==v && W(r,0xa8)==2 &&
   PTR(0x17fe44)==r+0x58 && W(r,0x30)==(U)w && W(r,0xb4)==(U)(r+0x58) &&
   !(W(w,32)&4) && !(W(r,32)&0x3c) && !(W(r,0x78)&4) &&
   !H(w-0x4a84,0x2548c) && idle() && room(PTR(0xd4208))){
  reset();
  S->lastTop=~0u;
  *slot=v;
  if(!notify14())*slot=old;
 }
 W(r,0x44)=*slot&1;
 return 0;
}
void sync14(B *w,U limit){
 if(W(w,0x28)!=71 || !main_menu(w) || W(LCD,0x30)!=(U)w || W(DARK,0x30)!=(U)w)return;
 U hide=limit?32:0;
 set_hidden(LCD,hide);set_hidden(DARK,hide);
}
