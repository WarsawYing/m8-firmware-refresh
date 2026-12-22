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
typedef struct {
 B mode, iso, row, draft;
 B down, first, unlocked, hint;
 B peek, ev, queued, shown;
 U at, pressed, deadline, serial;
 U lastTop;
 B restore,tries,ack,blocked;
 B guard,badiso,badev,pad;
} State;
_Static_assert(sizeof(State)==40 && __builtin_offsetof(State,guard)==36,"state");
extern uint64_t stamp(U);
extern U now(void),gate(B*),idle(void),lock(void),unlock(void);
extern B *profile(void),*alloc(B*);
extern void post(B*,B*),alarm14(B*,U,U,U,U,U,U),stop(B*);
extern int body(B*,U,U),native_body(B*,B*),readbody(B*,U*);
extern void panel(B*,int);
extern void step(U),evstep(B*,U),draw(int,int,const char*,int),repaint(B*),scan(B*),showset(B*,int);
extern int oldtimer(B*,B*),oldkey(B*,int);
extern void oldcontent(B*),oldtitle(B*);
static inline B *ctx(void){return PTR(0xd421c);}
static inline int valid(B *p){return (U)p>=0x100000 && (U)p<=0x3fd0000 && !((U)p&3);}
static inline int desk(void){return PTR(0x17fe40)&&PTR(0x17fe40)==PTR(0x17fe44);}
static inline int expired(U t){return (int)(t-S->deadline)>=0;}
static FN U iso(void){
 if(!valid(PTR(0xd4230)))return 0xffff;
 B *p=profile();
 return p?H(p,32):0xffff;
}
static FN U value(U left){
 if(S->badiso || (!S->mode && !S->iso) || (int)left<=0)return left;
 int flash=S->hint, temp=flash||S->unlocked||S->peek||S->first;
 if(temp && expired(now()))temp=flash=0;
 if(temp? (S->peek?S->iso:0) : !S->iso)return left;
 static const uint16_t norm[]={160,320,640,125,250};
 static const B shortform[]={16,32,64,12,25};
 U i=iso();
 return i>4?left:(flash?shortform[i]:norm[i]);
}
// ARM task. The original code writes the true remaining count on return.
int top14(B *dev,U selector,U n){
 U v=value(n);
 int rc=body(dev,selector,v);
 if(S->mode||S->iso)S->lastTop=rc?~0u:v;
 return rc;
}
static FN void update(B *c,int force){
 B *card=c+0x1829c;
 if(W(card,8)!=1){S->ack=0;return;}
 U n=W(card,4),v=value(n);
 if(force||v!=S->lastTop){
  int rc=body(c+0x50c0,8,v);
  S->lastTop=rc?~0u:v;
  S->ack=!S->badiso && !rc && S->unlocked && (int)n>0;
 }
}
void applied14(B *c){
 if((S->iso||S->unlocked) && !S->ev)update(c,0);
}
static FN int room(B *q){
 return valid(q) && ((W(q,0x1b8)-W(q,0x1bc)-1)&63)>=4 &&
     ((W(0x173aa4,0x804)-W(0x173aa4,0x800))&511)>=4;
}
// Coalesce requests. Only the main task submits LCD and OVF commands.
static FN int notify14(void){
 lock();
 B *q=PTR(0xd4208);
 int ok=S->queued;
 if(!ok && room(q)){
  B *m=alloc((B*)0x173aa4);
  if(m){
   W(m,0)=0x272b; W(m,4)=0; W(m,8)=8; W(m,12)=0; W(m,16)=TAG;
   S->queued=1; post(q,m);ok=1;
  }
 }
 unlock();
 return ok;
}
int body14(B *c,B *msg){
 if(W(msg,16)!=TAG || W(msg,8)!=8)return native_body(c,msg);
 S->queued=0;
 B *a=PTR(0xd4220);
 int ev=!S->badev && S->ev && S->mode && valid(a) && H(a,0x2548c)==1 && desk() && !expired(now());
 if(!ev && S->shown){
  // An ambiguous ON always needs an explicit OFF. One bounded retry.
  if(!body(c+0x50c0,10,0) || !body(c+0x50c0,10,0))
   S->shown=S->blocked=0;
  else S->blocked=1;
 }else if(ev && !S->shown){
  S->blocked=1;S->shown=1;
  if(!body(c+0x50c0,10,1))S->blocked=0;
 }
 if(!ev)update(c,1);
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
 S->ack=S->down=S->first=S->unlocked=S->hint=S->peek=S->ev=0;
}
void cancel14(B *a){
 if(!S->mode && !S->shown && !S->restore){
  if(S->guard)S->first=S->down=0;
  return;
 }
 int dirty=S->first||S->unlocked||S->peek||S->ev||S->shown||S->restore;
 reset();
 if(TIMER(a)[0x38] && W(TIMER(a),0x44)==TAG)stop(TIMER(a));
 ++S->serial;
 if(dirty){
  S->restore=1;S->tries=2;
  if(!notify14() && available(a))later(a,100);
 }
}
int timer14(B *a,B *m){
 if(W(m,8)!=TAG)return oldtimer(a,m);
 if(W(m,12)!=S->serial||(!S->mode&&!S->restore)||!available(a))return 0;
 if(S->restore && !S->ev && !S->unlocked && !S->first && !S->peek){
  if(S->tries && !notify14() && --S->tries)later(a,100);
  return 0;
 }
 U t=now();
 if(S->hint && !expired(t)){
  S->hint=0;
  later(a,S->deadline-t);
  notify14();
 }else cancel14(a);
 return 0;
}
static FN int ready(B *a){
 B *c=ctx();
 return !S->restore && !S->blocked && desk() && !a[0x2548d] && !a[0x2548f] && !a[0x254b0] && !a[0x25741] &&
  !(a[0x25744]&1) && valid(c) && W(c,0x182a4)==1 && (int)W(c,0x182a0)>0 &&
  gate(a+0x254a0) && available(a) && idle();
}
void down14(B *a,U k,B *event){
 if((!S->mode&&!S->guard&&!S->restore)||!desk())return;
 if(k=='a'||k=='S'){cancel14(a);return;}
 if(k=='w'||k=='c'){if(!S->mode)S->first=S->down=0;return;}
 if(k=='u'||k=='d'||k=='i'){
  // Same 16.16-second message clock and 200 ms cutoff as 0x9a0d4.
  uint64_t ts=(uint64_t)W(event,12)<<32|W(event,8);
  if(stamp(0)-ts>=13108){cancel14(a);return;}
 }
 if(k=='u'||k=='d'){
  if(S->down){S->down=255;return;}
  S->pressed=now(); S->down=k;return;
 }
 cancel14(a);
 if(S->mode && k=='i' && !a[0x2548c] && ready(a)){
  S->peek=1; S->deadline=now()+3000;
  later(a,3000);notify14();
 }
}
static FN void adjust(B *a,U k){
 U t=now(),age=t-S->at,i=iso();
 int ok=S->down==k && t-S->pressed<=450 && ready(a) && !S->badiso && i<5;
 S->down=0;
 if(!ok || S->peek){cancel14(a);return;}
 if(S->unlocked && !expired(t)){
  if(age<65)return;
  if(!S->ack||!room(PTR(0xd4208))){cancel14(a);return;}
  if(k=='u'?i>0:i<4)step(k=='u'?'c':'w');
  S->hint=0;
 }else if(S->first==k && age>=65 && age<=450){
  S->unlocked=S->hint=1;S->first=0;
 }else{
  S->unlocked=S->hint=0;S->first=k;
 }
 S->ack=0;S->at=t;S->deadline=t+(S->unlocked?2300:900);
 if(!notify14()){cancel14(a);return;}
 later(a,S->hint?400:S->deadline-t);
}
// Optional normal-mode double tap opens the original ISO list without a step.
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
U late14(B *a,U k){
 if(a[0x2548d]||!desk())return 0;
 if(k=='u'||k=='d'){adjust(a,k);return 0;}
 cancel14(a);
 if(k=='v')return 2;
 if(k=='s'&&!a[0x254b0]&&!a[0x2548f]&&gate(a+0x254a0))return 1;
 return 0;
}
void wheel14(B *a,U k){
 if(S->badev || (k!='c'&&k!='w') || !ready(a) || !room(PTR(0xd4208)))return;
 B *c=ctx();
 if(W(c,0x17e38)!=0||!valid(PTR(0xd4230)))return;
 U reply[16]; reply[8]=reply[12]=0;
 if(readbody(c+0x50c0,reply)||reply[8]!=1||reply[12]!=2)return;
 B *p=profile();
 if(!p || H(p,34)>18 || !room(PTR(0xd4208)))return;
 U t=now();
 if(S->ev && S->shown && !S->blocked && !expired(t) && (k=='c'?H(p,34)>0:H(p,34)<18))
  evstep(a,k);
 S->ev=1;S->deadline=t+1000;
 if(!notify14()){cancel14(a);return;}
 later(a,1000);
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
 }else if(k=='m'&&S->mode){
  B *a=dlg-0x70a4;
  PAGE=0;oldkey(dlg,'i');
  if(desk()&&!H(a,0x2548c))showset(a+0x425c,1);
  return 0;
 }else if(k=='u'){if(S->row)--S->row;}
 else if(k=='d'){if(S->row<2)++S->row;}
 else if(k=='l'||k=='r'){if(S->row!=2||!(S->draft&1))S->draft^=1u<<S->row;}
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
 draw(185,98,S->draft&5?"< Double >":"< Single >",c);
 draw(12,128,S->draft&1?"ISO x2    EV Meter + dial":"ISO list    UP / DOWN",WHITE);
 draw(12,155,S->mode?"MENU   Camera settings":"Half press cancels",WHITE);
 B act=*(volatile B*)0x1531fd;
 const char *name=(const char*)0x153201;
 if(S->badiso||S->badev)draw(12,182,"Check ISO / EV in SET",RED);
 else{
  draw(12,182,"Last LUT",WHITE);
  draw(140,182,act==0?"Built-in":(act==1 && name[0] && !name[8]?name:"Unknown"),WHITE);
 }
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
