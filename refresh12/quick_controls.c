/* Refresh 1.2. Based on the pinned ver1 quick_controls.c. */
typedef unsigned char u8;
typedef signed short s16;
typedef unsigned int u32;

#define WORD(p,o) (*(u32 *)((u8 *)(p)+(o)))
#define BYTE(p,o) (*((u8 *)(p)+(o)))
#define APP (*(u8 **)0xd4220)
#define DESKTOP (*(void **)0x17fe40)
#define FOCUS (*(void **)0x17fe44)
#define PICK ((u8 *)0x1531fc)
#define DIALOG (APP + 0x70a4)
#define VT_EV  0x2c828u
#define VT_ISO 0x2c880u
#define WHITE 0x3ffff
#define AMBER 0x3fd20
enum { ISO, GRID, LOOK };
enum { OK = 1, UNKNOWN = 2, BUSY = 4, TRANSFER = 5 };
enum { CURRENT_B = 1, MAKE_MONO = 2 };
/* Last 22 bytes of the retired ldimg filename buffer. Zero-initialized BSS.
 * Only the GUI task uses this state. Never store a card pointer in it. */
struct quick { char a[9], b[9]; u8 axes, pending, flags, page; };
_Static_assert(sizeof(struct quick) == 22, "ldimg scratch budget");
#define Q ((struct quick *)(PICK+106))
extern void iso_step(int), close_dialog(void *), restart_timer(void *), redraw(void *);
extern void iso_paint(void *), show_menu(void *, int);
extern void show_window(void *, int), show_set(void *, int), stock_popup_key(void *, int);
extern void stock_info_key(void *, int), load_index(void), load_name(const char *);
extern void ev_step(void *, int), edit_format(char *, const char *, ...);
extern int gate(void *);
extern void draw_text(int, int, const char *, int);
extern void fill_box(int, int, int, int, int);
extern char *copy_name(char *,const char *);
extern const char *result_text[];

static int axis(int nibble) { return (nibble & 7) - (nibble & 8); }
static int clamp(int v) { return v < -4 ? -4 : v > 4 ? 4 : v; }
static const char *slot(int b) {
    const char *name = b ? Q->b : Q->a;
    return *name ? name : "DEFAULT";
}

/* Only the two sRGB Standard matrices change. Always start with the bytes
 * just read from the card. The fixed mono rows come from v3 sRGB Low. */
void transform(s16 *table) {
    s16 *m = (s16 *)((u8 *)table + 0x1d0) + 14*9;
    if (Q->flags & MAKE_MONO) {
        extern const s16 mono_rows[18];
        for (int i=0; i<18; ++i) m[i] = mono_rows[i];
        return;
    }
    if (!Q->pending) return;
    static const unsigned short gain[] = {
        13777,14079,14387,14702,15024,15353,15689,16033,16384,
        16743,17109,17484,17867,18258,18658,19066,19484
    };
    int a=clamp(axis(Q->pending)), g=clamp(axis(Q->pending >> 4));
    // Project both B deltas onto the same integer. Shared R and G+B
    // then remain equal on B=G for continuous source tables (no clipping).
    for (int i=0; i<9; i+=3) {
        int delta=((m[i+2]+m[i+11])*(gain[8-a-g]-16384)+16384)>>15;
        for (int j=i;j<=i+9;j+=9) {
            int r=(m[j]*gain[8+a-g]+8192)>>14, b=m[j+2]+delta;
            m[j]=r < -32768 ? -32768 : r > 32767 ? 32767 : r;
            m[j+2]=b < -32768 ? -32768 : b > 32767 ? 32767 : b;
        }
    }
}

static void apply_slot(int b, int axes) {
    int mono=b && !Q->b[0];
    Q->pending=axes;
    if (mono) Q->flags |= MAKE_MONO;
    load_name(slot(b));
    Q->flags &= ~MAKE_MONO;
    if (PICK[2] == OK) {
        Q->axes=axes;
        Q->flags=b ? CURRENT_B : 0;
        if (mono) {
            copy_name((char *)PICK+5,"B&W");
            PICK[14]=255;
        }
    }
    Q->pending=Q->axes;
}

static void bind_slot(int b) {
    // Only reuse a success in the same list, before any movement/reopen.
    if (PICK[2]!=OK) {
        Q->pending=Q->axes;
        load_index();
    }
    if (PICK[2]==OK) {
        copy_name(b ? Q->b : Q->a,(char *)PICK+5);
        Q->flags=b ? CURRENT_B : 0;
    }
}

void apply_info(void) { bind_slot(0); }
void info_key(void *dlg,int key) {
    if ((key=='l'||key=='s') && PICK[4]==1 && PICK[0]<PICK[3]) {
        bind_slot(key=='l');
        redraw(dlg);
    } else stock_info_key(dlg,key);
}

static int same(const char *x,const char *y) {
    while (*x && *x==*y) { ++x; ++y; }
    return *x==*y;
}
void row_label(int x,int y,const char *name,int colour) {
    draw_text(x,y,name,colour);
    if (same(name,slot(0))) draw_text(192,y,"A",WHITE);
    if (same(name,Q->b)) draw_text(224,y,"B",WHITE);
}

static void coordinates(char *value,int axes) {
    int a=axis(axes),g=axis(axes>>4);
    edit_format(value,"%c%d  %c%d",a<0?'B':'A',a<0?-a:a,g<0?'M':'G',g<0?-g:g);
}
extern void native_content(void *);
void info_content(void *dlg) {
    native_content(dlg);
    char buf[32];

    if (PICK[4]!=1) {
        draw_text(8,145,"2.014   Refresh 1.2   R1",WHITE);
        edit_format(buf,"A %s   B %s",slot(0),Q->b[0]?Q->b:"B&W");
        draw_text(8,176,buf,WHITE);
    } else if (!PICK[2]) {
        coordinates(buf,Q->axes);
        draw_text(206,4,buf,WHITE);
    }
}

static void show_quick(void *app,int page) {
    u8 *menu=(u8 *)app+0x6f6c;
    u8 *dlg=menu+0x138;
    Q->page=page;
    show_menu(menu,1);
    BYTE(app,0x2548f)=1;
    menu[0x99]=0;
    WORD(dlg,0)=VT_ISO;
    show_window(dlg,1);
    if (page!=GRID) restart_timer(dlg);
}

int shortcut(u8 *app,int key) {
    if (key!='u' && key!='d' && key!='l' && key!='r') return 0;
    u8 *settings=*(u8 **)0xd4230;
    if (!DESKTOP || FOCUS!=DESKTOP || app[0x2548c] || app[0x2548d] || (WORD(app,0x25744)&1) ||
        app[0x254b0] || app[0x25741] || app[0x2548f] || !settings ||
        *(unsigned short *)(settings+2)==5 || !gate(app+0x254a0)) return 0;
    if (key=='l') {
        u8 *menu=app+0x425c, *row=menu+0x308, *popup=row+0xe0;
        show_set(menu,1);
        WORD(popup,0x4c)=WORD(row,0x44); /* Leica WB row, 0x58280 */
        show_window(popup,1);
    } else if (key=='r') {
        apply_slot(!(Q->flags & CURRENT_B),Q->axes);
        show_quick(app,LOOK);
    } else {
        iso_step(key=='u' ? 'w' : 'c');
        show_quick(app,ISO);
    }
    return 1;
}

void popup_key(void *popup,int key) {
    u8 *menu=APP+0x425c;
    if (key=='r' && popup==menu+0x3e8) {
        show_window(popup,0);
        show_set(menu,0);
        Q->pending=Q->axes;
        PICK[2]=0;
        show_quick(APP,GRID);
    } else stock_popup_key(popup,key);
}

static void move_grid(int key) {
    int a=axis(Q->pending), g=axis(Q->pending>>4);
    switch (key) {
    case 's':
        if ((Q->flags & CURRENT_B) && !Q->b[0] && PICK[1]!=UNKNOWN) {
            Q->axes=Q->pending;
            PICK[2]=OK;
        } else if (Q->pending!=Q->axes || PICK[1]==UNKNOWN) {
            int wanted=Q->pending;
            apply_slot(Q->flags & CURRENT_B,wanted);
            Q->pending=wanted;
        } else PICK[2]=OK;
        return;
    case 'l': --a; break;
    case 'r': ++a; break;
    case 'u': ++g; break;
    case 'd': --g; break;
    default: return;
    }
    Q->pending=(clamp(a)&15) | ((clamp(g)&15)<<4);
    PICK[2]=0;
}

void quick_key(void *dlg,int key) {
    int page=WORD(dlg,0)==VT_EV ? -1 : Q->page;
    if (page==GRID) {
        if (key=='i' || key=='a' || key=='S') { close_dialog(dlg); return; }
        move_grid(key);
    } else if (key=='w' || key=='c') {
        WORD(dlg,0)=VT_EV;
        ev_step(dlg,key);
        restart_timer(dlg);
    } else if (key=='u' || key=='d') {
        Q->page=ISO;
        WORD(dlg,0)=VT_ISO;
        iso_step(key=='u' ? 'w' : 'c');
        restart_timer(dlg);
    } else if (page==LOOK && key=='r') {
        // Cache only within this transient dialog, never across re-entry.
        if (PICK[2]==OK && same(Q->a,Q->b) && Q->b[0]) Q->flags ^= CURRENT_B;
        else apply_slot(!(Q->flags & CURRENT_B),Q->axes);
        restart_timer(dlg);
    } else {
        close_dialog(dlg);
        return;
    }
    redraw(dlg);
}

void quick_press(void *dlg,int key) {
    if (key=='a' || key=='S') close_dialog(dlg);
}

int grid_timer(void *dlg) {
    return WORD(dlg,0)==VT_ISO && Q->page==GRID && FOCUS==dlg;
}

void quick_title(void *dlg) {
    int ev=WORD(dlg,0)==VT_EV;
    const char *title=ev ? "Exposure compensation" :
        Q->page==GRID ? "White balance shift" : Q->page==LOOK ? "Picture profile" : "ISO";
    const char *foot=ev || Q->page==ISO ? "UP/DN: ISO   Dial: EV" :
        Q->page==LOOK ? "RIGHT Switch / Retry" : "SET Apply   INFO Cancel";
    fill_box(0,0,320,25,0);
    draw_text(8,4,title,WHITE);
    draw_text(8,218,foot,0x394b2);
}

void quick_paint(void *dlg) {
    if (Q->page==ISO) { iso_paint(dlg); return; }
    int status=PICK[2];
    const char *message=result_text[status<=5 ? status : 0];
    if (Q->page==LOOK) {
        if (status==OK) draw_text(12,32,(Q->flags & CURRENT_B) ? "B" : "A",WHITE);
        draw_text(12,60,status==OK ? (char *)PICK+5 : message,0x4ffff);
        if (status!=OK && PICK[1]==UNKNOWN) draw_text(12,105,"LUT unknown",AMBER);
        return;
    }
    int a=axis(Q->pending), g=axis(Q->pending>>4);
    char value[16];
    coordinates(value,Q->pending);
    if (PICK[1]==UNKNOWN) message="LUT unknown";
    fill_box(151,103,11,11,0xffff);
    for (int y=-4; y<=4; ++y)
        for (int x=-4; x<=4; ++x)
            fill_box(153+x*14,105-y*14,7,7,x==a && y==g ? 0xf800 : 0x528a);
    draw_text(58,98,"Blue",WHITE); draw_text(230,98,"Amber",WHITE);
    draw_text(130,26,"Green",WHITE); draw_text(123,171,"Magenta",WHITE);
    draw_text(12,194,value,AMBER); draw_text(124,194,message,AMBER);
}
