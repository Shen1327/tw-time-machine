"""把每日資料組成五頁版要的小檔案，寫到 --out（預設 site5/）。只讀 data/，不連網路。"""
import json, os, re, shutil, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data', 'daily'); X = os.path.join(ROOT, 'data', 'extra')
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(ROOT, 'site5')
os.makedirs(os.path.join(OUT, 's'), exist_ok=True)
load = lambda n, d=None: json.load(open(os.path.join(X, n))) if os.path.exists(os.path.join(X, n)) else d


def save(n, o):
    json.dump(o, open(os.path.join(OUT, n), 'w'), ensure_ascii=False, separators=(',', ':'))


days = [json.load(open(os.path.join(D, f))) for f in sorted(os.listdir(D)) if f.endswith('.json')][-140:]
IND, IDX = load('industry.json', {}), load('index.json', {})
ok = lambda r: re.fullmatch(r'[1-9]\d{3}', r[0]) and '-創' not in r[1]


def day(a, b):
    p = {r[0]: r[5] for m in ('tw', 'two') for r in a[m]}; out = []
    for m in ('tw', 'two'):
        for r in b[m]:
            if ok(r) and p.get(r[0]) and abs(r[5] / p[r[0]] - 1) <= .105 and r[6]:
                out.append([r[0], r[1], r[5], round((r[5] / p[r[0]] - 1) * 100, 2), r[7] / 1e8, IND.get(r[0], '其他')])
    return out


# 第一頁
H = []
for a, b in zip(days[-11:-1], days[-10:]):
    x = np.array([r[3] for r in day(a, b)]); h, _ = np.histogram(np.clip(x, -10, 10), np.arange(-10.125, 10.2, .25))
    H.append(dict(d=b['d'], h=h.tolist(), u=int((x > 0).sum()), n=int((x < 0).sum()), m=round(float(np.median(x)), 2), l=int((x >= 9.5).sum()), t=len(x)))
T = day(days[-2], days[-1]); g = {}
for r in T:
    if r[4] >= .1 and r[5] != '其他':
        g.setdefault(r[5], []).append(r)
G = []
for k, v in g.items():
    if len(v) >= 8:
        v.sort(key=lambda r: -r[3]); G.append([k, round(float(np.mean([r[3] for r in v])), 2), len(v), sum(r[3] > 0 for r in v), [[r[1], r[3]] for r in v[:3]], [[r[1], r[3]] for r in v[-3:][::-1]]])
G.sort(key=lambda x: -x[1])
save('day.json', dict(idx=IDX.get(days[-1]['d']), days=H, g=G, hot=[[r[1], r[2], r[3], round(r[4])] for r in sorted(T, key=lambda r: -r[4])[:10]]))
save('all.json', [[r[0], r[1], r[2], r[3], r[5]] for r in sorted(T, key=lambda r: -r[4])])

# 停損頁和猜 K 線：日 K 壓小、20 檔一包
B, N, A = {}, {}, {}
for q in days:
    for m in ('tw', 'two'):
        for r in q[m]:
            if re.fullmatch(r'\d{4}', r[0]) and '-創' not in r[1]:
                B.setdefault(r[0], []).append(r[2:6]); N[r[0]] = r[1]; A.setdefault(r[0], []).append(r[7])
now = {r[0] for m in ('tw', 'two') for r in days[-1][m]}


def enc(b):
    v = [round(x * 100) for r in b for x in r]; u = next((k for k in (500, 100, 50, 10, 5) if all(x % k == 0 for x in v)), 1); o_ = []; p = 0
    for o, h, l, c in b:
        o, h, l, c = (round(x * 100) // u for x in (o, h, l, c)); o_ += [c - p, o - c, h - max(o, c), min(o, c) - l]; p = c
    return [u, o_]


L = sorted((c for c in B if len(B[c]) >= 80 and c in now and np.mean(A[c][-20:]) >= 1e7), key=lambda c: -np.mean(A[c][-20:]))
shutil.rmtree(os.path.join(OUT, 's')); os.makedirs(os.path.join(OUT, 's'))
for k in range(0, len(L), 20):
    save(f's/{k // 20}.json', {c: enc(B[c]) for c in L[k:k + 20]})
save('s/list.json', [[c, N[c], i // 20] for i, c in enumerate(L)])

# 重播一萬次準不準：用過去的日子考它（抽樣，和網頁同樣做法）
rng = np.random.default_rng(1); ST = [.03, .05, .07, .10, .15]; P, R, dates = [], [], set(); HH = 20; n = len(days)
for c in L:
    if len(B[c]) != n:
        continue
    b = np.array(B[c]); rel = b[1:] / b[:-1, 3:4]
    for t in range(60, n - HH, 2):
        s = rel[max(0, t - 100):t]; f = b[t + 1:t + 1 + HH]
        if (np.abs(s[:, 3] - 1) > .105).any() or (np.abs(rel[t:t + HH, 3] - 1) > .105).any():
            continue
        lg = np.clip(np.log(s) - .75 * np.log(s[:, 3]).mean(), np.log(.9), np.log(1.1)); K = 200
        st = rng.integers(0, len(s) - 4, (K, 5)); ix = (st[:, :, None] + np.arange(5)).reshape(K, -1)[:, :HH]; p = lg[ix]
        lo = np.exp(np.minimum.accumulate(np.c_[np.zeros(K), np.cumsum(p[:, :, 3], 1)[:, :-1]] + p[:, :, 2], 1)[:, -1]); m = f[:, 2].min() / b[t, 3]
        P.append([(lo <= 1 - x).mean() for x in ST]); R.append([m <= 1 - x for x in ST]); dates.add(t)
P, R = np.mean(P, 0) * 100, np.mean(R, 0) * 100
save('s/cal.json', {**{str(round(x * 100)): [round(float(p)), round(float(r))] for x, p, r in zip(ST, P, R)}, 'n': len(dates)})
print('考重播', {round(x * 100): (round(float(p)), round(float(r))) for x, p, r in zip(ST, P, R)}, len(dates), '個日子')

# ETF 與新聞
e = load('etf.json') or load('etf_seed.json'); save('etf.json', e)
nw = load('news.json')
if nw:
    save('news.json', {**nw, 'track': load('track.json', {})})
if '--news' not in sys.argv:
    import sayings; save('k.json', sayings.run(days)); print([(x[0], x[5]) for x in json.load(open(os.path.join(OUT, 'k.json')))['s']])
print(days[-1]['d'], len(T), '檔', len(L), '檔可重播', sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(OUT) for f in fs) // 1024, 'KB')
