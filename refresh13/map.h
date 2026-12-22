#ifndef M8_MAP13_H
#define M8_MAP13_H
typedef struct {unsigned short x,y;} Point;
typedef struct {unsigned short axis,lo,hi,horizontal;} Line;
typedef struct {unsigned body,np,nl; Point pt[96]; Line line[4];} Map;
typedef struct {unsigned work[2];} Scan;
int scan_band(Map *out, Scan *s, const unsigned char *strip, unsigned block);
#endif
