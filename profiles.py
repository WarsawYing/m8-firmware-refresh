"""Fit a user-supplied 3D sRGB CUBE to the M8 full-size JPEG model."""
import argparse
import json
import re
from itertools import product
from pathlib import Path

import numpy as np
from build import PROFILES, verify

M = 0x1d0
T = 0x410
STANDARD = slice(M + 14*18, M + 16*18)
LOW = slice(M + 10*18, M + 12*18)
CURVE = slice(T + 7*2048, T + 8*2048)
GAIN = (13777,14079,14387,14702,15024,15353,15689,16033,16384,
        16743,17109,17484,17867,18258,18658,19066,19484)


def parse(table):
    if len(table) != 31760 or table[:M] != DEFAULT[:M] or table[M+540:T] != DEFAULT[M+540:T]:
        raise ValueError('GAMMA header, length or reserved data')
    curves = np.frombuffer(table, 'u1', offset=T).reshape(15, 2048).astype(int)
    mats = np.frombuffer(table, '<i2', count=270, offset=M).reshape(30,3,3).astype(int)
    if np.any(np.diff(curves) < 0):
        raise ValueError('descending curve')
    return mats, curves


def write_std(table, pair, curve):
    if pair.max()>32767 or pair.min() < -32768 or curve.max()>255 or curve.min()<0:
        raise ValueError('out of range')
    buf = bytearray(table)
    buf[STANDARD] = pair.astype('<i2').tobytes()
    buf[CURVE] = curve.astype('u1').tobytes()
    parse(buf)
    return bytes(buf)


def std(table):
    mats, curves = parse(table)
    return mats[14:16], curves[7]


def shift(pair, a, g, legacy=False):
    if not (-4 <= a <= 4 and -4 <= g <= 4):
        raise ValueError('invalid WB axes')
    m = pair.astype(np.int64)
    m[:,:,0] = (m[:,:,0] * GAIN[8+a-g] + 8192) >> 14
    if legacy:
        m[:,:,2] = (m[:,:,2] * GAIN[8-a-g] + 8192) >> 14
    else:
        m[:,:,2] += (m[:,:,2].sum(0) * (GAIN[8-a-g]-16384) + 16384) >> 15
    return m.clip(-32768,32767)


def render(rgb14, pair, curve):
    raw = np.asarray(rgb14)
    if raw.dtype.kind not in 'iu' or raw.shape[-1] != 3 or np.any((raw<0)|(raw>16383)):
        raise ValueError('expected 14-bit RGB')
    x = raw.astype(np.int32) >> 3
    # first matrix on equality, as in the corrected Blackfin trace
    v = np.where((x[...,2] >= x[...,1])[...,None], x @ pair[0].T, x @ pair[1].T)
    return curve[(v >> 13).clip(0,2047)]


def y422(rgb):
    """Approximate BT.601 full-range with box-averaged chroma; Y0 Y1 Cb Cr."""
    rgb = np.asarray(rgb,dtype=np.int32)
    if rgb.shape[-2] % 2 or rgb.shape[-1] != 3:
        raise ValueError('need pairs')
    p = rgb.reshape(*rgb.shape[:-2],-1,2,3)
    y = (p @ [0x1323,0x2591,0x074c] + 8192) >> 14
    c = 128 + ((p.sum(-2) @ np.array([[-2765,-5427,8192],[8192,-6860,-1332]]).T + 16384) >> 15)
    return np.concatenate((y,c),axis=-1).clip(0,255).astype('u1')


def lab(rgb):
    return lab_unit(np.asarray(rgb)/255)


def lab_unit(x):
    lin = np.where(x <= 0.04045, x/12.92, ((x+0.055)/1.055)**2.4)
    xyz = lin @ np.array([[.4124564,.3575761,.1804375],
                          [.2126729,.7151522,.072175],
                          [.0193339,.119192,.9503041]]).T / [0.95047,1,1.08883]
    d = 6/29
    x,y,z = np.where(xyz>d**3,np.cbrt(xyz),xyz/(3*d*d)+4/29).T
    return np.column_stack((116*y-16,500*(x-y),200*(y-z)))


def de00(lab1, lab2):
    """CIEDE2000, kL=kC=kH=1, angles in radians."""
    l,a,b = lab1.T
    m,c,d = lab2.T
    def f(x):
        return np.sqrt(x**7/(x**7+25**7))
    k = 1 + (1-f((np.hypot(a,b)+np.hypot(c,d))/2))/2
    a,c = k*a,k*c
    c1,c2 = np.hypot(a,b), np.hypot(c,d)
    pi = np.pi
    h1,h2 = np.arctan2(b,a)%(2*pi),np.arctan2(d,c)%(2*pi)
    both = c1*c2!=0
    delta = h2-h1
    dh = np.where(both,delta - np.where(abs(delta)>pi,np.sign(delta)*2*pi,0),0)
    s = h1+h2
    h = np.where(both,s/2 + np.where(abs(delta)>pi,np.where(s<2*pi,pi,-pi),0),s)
    C = (c1+c2)/2
    L = ((l+m)/2-50)**2
    T = 1-.17*np.cos(h-pi/6)+.24*np.cos(2*h)+.32*np.cos(3*h+pi/30)-.20*np.cos(4*h-63*pi/180)
    X = (m-l)/(1+.015*L/np.sqrt(20+L))
    Y = (c2-c1)/(1+.045*C)
    Z = 2*np.sqrt(c1*c2)*np.sin(dh/2)/(1+.015*C*T)
    R = -2*f(C)*np.sin(pi/3*np.exp(-((np.degrees(h)-275)/25)**2))
    return np.sqrt(X*X+Y*Y+Z*Z+R*Y*Z)


KNOTS = [0,16,40,90,175,320,550,900,1400,2047]


def read_cube(path):
    header, values = {}, []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        tokens = line.split('#',1)[0].split()
        if not tokens:
            continue
        if tokens[0] in ('LUT_3D_SIZE','DOMAIN_MIN','DOMAIN_MAX','TITLE'):
            if tokens[0] in header:
                raise ValueError('duplicate header')
            header[tokens[0]] = tokens[1:]
        else:
            if len(tokens)!=3:
                raise ValueError('expected RGB rows')
            values.append([float(x) for x in tokens])
    size = int(header['LUT_3D_SIZE'][0])
    cube = np.array(values)
    if (not 2 <= size <= 65 or cube.shape != (size**3,3)
        or list(map(float,header.get('DOMAIN_MIN',[0]*3))) != [0]*3
        or list(map(float,header.get('DOMAIN_MAX',[1]*3))) != [1]*3
        or not np.all((cube>=0)&(cube<=1))):
        raise ValueError('expected unit-range 3D sRGB CUBE')
    return cube.reshape(size,size,size,3).transpose(2,1,0,3)


def lookup(cube, rgb):
    f = rgb*((len(cube)-1)/255.)
    q = np.minimum(f.astype(int),len(cube)-2)
    w = f-q
    out = np.zeros_like(f)
    for bits in product((0,1),repeat=3):
        out += cube[tuple((q+bits).T)] * np.prod(np.where(bits,w,1-w),axis=1)[:,None]
    return out


def datasets():
    rng = np.random.default_rng(120121)
    # Sample rendered sRGB broadly, then include camera colours that clip.
    rgb = rng.random((33000,3))*255
    v = np.interp(rgb,TONE+np.linspace(0,1e-6,2048),np.arange(2048))
    p = np.linalg.inv(BASE/8192)
    x = v @ p[0].T
    x[x[:,2]<x[:,1]] = v[x[:,2]<x[:,1]] @ p[1].T
    x = np.rint(x).clip(0,2047).astype(int)
    x[:5500] = rng.integers(0,2048,(5500,3))
    x[5500:8000] = rng.integers(1,80,(2500,3))
    # Also disjoint by *rendered* RGB, including clipped colours.
    _, idx = np.unique(render(x*8,BASE,TONE),axis=0,return_index=True)
    x = x[rng.permutation(idx)[:25500]]
    if len(x) != 25500:
        raise RuntimeError('insufficient distinct samples')
    return np.split(8*x + rng.integers(0,8,x.shape),[3000,9000])


def strata(rgb,raw):
    l,a,b = lab(rgb).T
    C = np.hypot(a,b)
    h = np.degrees(np.arctan2(b,a)) % 360
    return dict(skin=(l>=30)&(l<=85)&(C>=12)&(C<=50)&(h>=25)&(h<=70),
                dark=l<25,saturated=C>70,sky=(h>=220)&(h<=290)&(l>=40)&(C>15),
                foliage=(h>=100)&(h<=160)&(C>20), red=((h>=345)|(h<=35))&(C>35),
                m14=raw[:,2]>>3>=raw[:,1]>>3, m15=raw[:,2]>>3<raw[:,1]>>3)


def metrics(old, new, masks):
    def summary(idx):
        a,b = old[idx], new[idx]
        return dict(n=len(a),old=np.percentile(a,[50,95]).tolist(),
                    new=np.percentile(b,[50,95]).tolist(),
                    improved=float(np.mean(b<a)),worse=float(np.mean(b>a)))
    return {key:summary(v) for key,v in dict(all=slice(None),**masks).items()}


def fit(cube, table, train, tune):
    m,t = std(table)
    # Shared R column and exact Q13 row sums make equality continuous by construction.
    start = np.r_[m[0,:,0],m[0,:,2],m[1,:,2],np.zeros(len(KNOTS)-2,int)]
    def decode(x):
        pair = m.copy()
        pair[:,:,0] = x[:3]
        pair[:,:,2] = x[3:9].reshape(2,3)
        pair[:,:,1] = 8192-pair[:,:,0]-pair[:,:,2]
        curve = np.rint(np.interp(np.arange(2048),KNOTS,np.r_[0,x[9:],0])) + t
        return pair,np.maximum.accumulate(curve.clip(t[0],t[-1])).astype(int)
    rgb = render(train,BASE,TONE)
    target = lab(lookup(cube,rgb))
    groups = strata(rgb,train)
    w = 1 + 1.7*groups['skin'] + .5*groups['dark'] + .25*groups['saturated']
    def cost(x):
        pair,curve = decode(x)
        if np.abs(pair).max()>30000 or np.abs(x[9:]).max()>10:
            return np.inf
        e = de00(lab(render(train,pair,curve)),target)
        return np.average(e+.055*e**2,weights=w) + .001*np.mean(x[9:]**2)
    x = start.copy()
    best = cost(x)
    candidates = []
    for step,delta in [(640,4),(384,3),(256,2),(160,2),(96,1),(64,1),(32,1),(16,1),(8,1)]:
        for j in range(len(x)):
            for sign in (-1,1):
                y = x.copy()
                y[j] += sign * (step if j<9 else delta)
                loss = cost(y)
                if loss<best:
                    x,best = y,loss
        candidates.append(write_std(table,*decode(x)))
    rgb = render(tune,BASE,TONE)
    target = lab(lookup(cube,rgb))
    masks = strata(rgb,tune)
    ref = de00(lab(render(tune,m,t)),target)
    bestscore = np.median(ref)+.35*np.percentile(ref,95)
    pick = table
    for cand in candidates:
        e = de00(lab(render(tune,*std(cand))),target)
        stats = metrics(ref,e,masks)
        score = np.median(e)+.35*np.percentile(e,95)
        if (score < bestscore and np.median(e)<np.median(ref)
            and np.percentile(e,95)<=np.percentile(ref,95)
            and all(stats[k]['new'][0]<=stats[k]['old'][0]+.30 for k in ('dark','skin','saturated'))):
            pick,bestscore = cand,score
    return pick,candidates[-1]


def evaluate(cube, table, pick, raw):
    rgb = render(raw,BASE,TONE)
    target = lab(lookup(cube,rgb))
    old,new = [de00(lab(render(raw,*std(b))),target) for b in (table,pick)]
    return metrics(old,new,strata(rgb,raw))


def save(path, table):
    with path.open('xb') as f:
        f.write(table)


def neutral_matrix(params):
    # The projected matrix preserves grays and neutral clipped highlights.
    first_two = params.reshape(3, 2)
    return np.column_stack((first_two, 1 - first_two.sum(axis=1)))


def fit_seed(cube, gamma):
    """Reproduce the original 33-point profile seed before R1 refinement."""
    import sys
    from scipy.optimize import least_squares
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'upstream/LeicaM8-mod/tools'))
    import m8lut

    if len(cube) != 33:
        raise ValueError('--fit-seed requires a 33-point grid')
    SRGB_CURVES = range(5, 10)
    SRGB_MATRICES = range(12, 20)
    GRID = np.linspace(0, 1, 2048)
    i = np.arange(33**3)
    rgb = np.column_stack((i % 33, i // 33 % 33, i // 1089)) / 32
    target = cube.transpose(2, 1, 0, 3).reshape(-1, 3)
    neutral = np.maximum.accumulate(target[np.arange(33)*1123].mean(axis=1))
    def seed_lab(x):
        return lab_unit(np.clip(x, 0, 1))

    stock = np.array([m8lut.curve(gamma, 0, k) for k in SRGB_CURVES]) / 255
    neutral_grid = np.linspace(0, 1, neutral.size)
    tones = np.interp(stock, neutral_grid, neutral)
    # Invert the original camera tone curve so the CUBE sees the stock sRGB JPEG values.
    inverse_knots = stock[2] * (1 - 1e-8) + GRID * 1e-8
    linear = np.interp(rgb, inverse_knots, GRID)
    indices = np.random.default_rng(17).permutation(len(rgb))
    train = indices[:6500]
    lab_train = seed_lab(target[train])
    def project(samples, matrix, curve):
        return np.interp(samples @ matrix.T, GRID, curve)

    def residual(params):
        return (seed_lab(project(linear[train], neutral_matrix(params), tones[2])) - lab_train).ravel()

    optimum = least_squares(
        residual, np.eye(3)[:, :2].ravel(), diff_step=1e-4, ftol=1e-6, max_nfev=300,
    )
    if not optimum.success:
        raise RuntimeError(f'Matrix fit failed: {optimum.message}')
    matrix = neutral_matrix(optimum.x)
    table = bytearray(gamma)
    for index in SRGB_MATRICES:
        start = m8lut.MAT_OFF + 18 * index
        table[start:start + 18] = m8lut.q13((matrix @ m8lut.matrix(gamma, 0, index)).tolist())
    for index, tone in zip(SRGB_CURVES, tones, strict=True):
        start = m8lut.CURVE_OFF + m8lut.CURVE_LEN * index
        table[start:start + m8lut.CURVE_LEN] = np.round(255 * tone).astype(np.uint8).tobytes()

    return table


def main():
    global DEFAULT, BASE, TONE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cube', type=Path)
    parser.add_argument('output', type=Path, help='new uppercase 8.3 profile name')
    parser.add_argument('--base', type=Path, default=Path('build/ver1.4.1/PROFILES/DEFAULT.LUT'))
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--fit-seed', action='store_true', help='use SciPy for an initial 33-point matrix fit')
    group.add_argument('--seed', type=Path, help='optional starting profile for the same look')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Z0-9]{1,8}\.LUT', args.output.name) or args.output.name in PROFILES:
        parser.error('choose a new 1-8 character uppercase alphanumeric name with .LUT extension')
    if args.output.exists() or args.output.is_symlink():
        parser.error('output already exists')
    DEFAULT = args.base.read_bytes()
    verify(DEFAULT, PROFILES['DEFAULT.LUT'], 'base LUT')
    BASE, TONE = std(DEFAULT)
    unit = read_cube(args.cube)
    cube = unit * 255
    if args.fit_seed:
        table = fit_seed(unit, DEFAULT)
    elif args.seed:
        seed = args.seed.read_bytes()
        parse(seed)
        table = bytearray(DEFAULT)
        table[M+12*18:M+20*18] = seed[M+12*18:M+20*18]
        table[T+5*2048:T+10*2048] = seed[T+5*2048:T+10*2048]
    else:
        table = bytearray(DEFAULT)
        i = np.arange(len(cube))
        neutral = cube[i,i,i].mean(1)
        for k in range(5,10):
            off = T + k*2048
            t = np.interp(np.frombuffer(DEFAULT,'u1',2048,off), np.linspace(0,255,len(cube)), neutral)
            table[off:off+2048] = np.maximum.accumulate(t.round()).astype('u1').tobytes()
    train, tune, test = datasets()
    pick, _ = fit(cube, bytes(table), train, tune)
    m, _ = std(pick)
    for a, g in product(range(-4,5), repeat=2):
        w = shift(m, a, g)
        if not (np.array_equal(w[0,:,0], w[1,:,0]) and
                np.array_equal(w[0,:,1:].sum(1), w[1,:,1:].sum(1))):
            raise ValueError('discontinuous matrix pair')
    report = evaluate(cube, bytes(table), pick, test)
    save(args.output, pick)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
