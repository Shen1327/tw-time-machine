"""五頁版需要的其他資料：指數、產業別、ETF 收盤與配息、新聞。全部免費來源，每一塊各自失敗各自保留上一次的好資料。
  python scripts/fetch_extra.py          # 收盤後跑：全部
  python scripts/fetch_extra.py --news   # 盤中跑：只更新新聞
"""
import csv, html, io, json, os, re, sys, time, zipfile, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = os.path.join(ROOT, 'data', 'extra'); os.makedirs(X, exist_ok=True)
TP = timezone(timedelta(hours=8)); NOW = datetime.now(TP)
UA = 'tw-time-machine/1.0 (+https://github.com)'
LOG = []


def load(n, d=None):
    p = os.path.join(X, n)
    return json.load(open(p)) if os.path.exists(p) else d


def save(n, o):
    json.dump(o, open(os.path.join(X, n), 'w'), ensure_ascii=False, separators=(',', ':'))


def get(url, tries=2, wait=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=40) as r:
                b = r.read()
            time.sleep(wait)
            return b.decode('utf-8-sig', 'replace')
        except Exception as e:  # noqa
            err = e; time.sleep(wait * (i + 2))
    raise RuntimeError(f'{url.split("?")[0]} {err}')


def step(name, f):
    try:
        LOG.append((name, 'ok', f()))
    except Exception as e:  # noqa
        LOG.append((name, 'FAIL', f'{type(e).__name__}: {e}'))
    print(*LOG[-1], flush=True)


num = lambda s: float(re.sub(r'[^\d.\-]', '', str(s)) or 'nan')


def roc(s):
    s = re.sub(r'\D', '', str(s))
    if len(s) == 7:
        s = str(int(s[:3]) + 1911) + s[3:]
    return f'{s[:4]}-{s[4:6]}-{s[6:8]}'


def index():
    j = json.loads(get('https://openapi.twse.com.tw/v1/exchangeReport/MI_INDEX'))
    r = next(r for r in j if r.get('指數', '').strip() == '發行量加權股價指數')
    sg = -1 if '-' in r.get('漲跌', '') else 1
    o = dict(d=roc(r.get('日期') or j[0].get('日期')), close=num(r['收盤指數']), chg=sg * abs(num(r['漲跌點數'])), pct=sg * abs(num(r['漲跌百分比'])))
    h = load('index.json', {}); h[o['d']] = {**h.get(o['d'], {}), **o}
    save('index.json', dict(sorted(h.items())[-60:]))
    return o


def otc():
    j = json.loads(get('https://www.tpex.org.tw/openapi/v1/tpex_index'))
    r = sorted(j, key=lambda r: str(r.get('Date')))[-1]; c = num(r['Close']); g = num(r['Change'])
    d = roc(r['Date']); h = load('index.json', {}); h[d] = {**h.get(d, {}), 'd': d, 'otc': round(g / (c - g) * 100, 2), 'otcclose': c}
    save('index.json', dict(sorted(h.items())[-60:]))
    return h[d]


IND = {'01': '水泥', '02': '食品', '03': '塑膠', '04': '紡織纖維', '05': '電機機械', '06': '電器電纜', '08': '玻璃陶瓷', '09': '造紙', '10': '鋼鐵', '11': '橡膠', '12': '汽車', '14': '建材營造', '15': '航運', '16': '觀光餐旅', '17': '金融保險', '18': '貿易百貨', '20': '其他', '21': '化學', '22': '生技醫療', '23': '油電燃氣', '24': '半導體', '25': '電腦及週邊設備', '26': '光電', '27': '通信網路', '28': '電子零組件', '29': '電子通路', '30': '資訊服務', '31': '其他電子', '32': '文化創意', '33': '農業科技', '34': '電子商務', '35': '綠能環保', '36': '數位雲端', '37': '運動休閒', '38': '居家生活'}


def industry():
    m = {}
    for u in ('https://openapi.twse.com.tw/v1/opendata/t187ap03_L', 'https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O'):
        for r in json.loads(get(u)):
            c = str(r.get('公司代號') or r.get('SecuritiesCompanyCode') or '').strip(); k = str(r.get('產業別') or r.get('SecuritiesIndustryCode') or '').strip().zfill(2)
            if c and k in IND:
                m[c] = IND[k]
    if len(m) < 1500:
        raise RuntimeError(f'只有 {len(m)} 家')
    save('industry.json', m)
    return len(m)


def etf():
    E = load('etf.json') or load('etf_seed.json'); W = {e['c']: e for e in E['e']}
    px = {}; d = None
    for r in csv.DictReader(io.StringIO(get('https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL?response=open_data'))):
        d = d or roc(r.get('日期', '')); c = r['證券代號'].strip()
        if c in W:
            px[c] = num(r['收盤價'])
    if len(px) < len(W) - 1:
        raise RuntimeError(f'ETF 收盤只有 {len(px)} 檔')
    for c, p in px.items():
        if p == p and p > 0:
            W[c]['p'] = p
    E['d'] = d; save('etf.json', E)
    return d, len(px)


def dividends():
    """除權除息預告表：新的現金股利記下來，發放月份先用除息日後約 25 天估，頁面會寫是估的。"""
    E = load('etf.json') or load('etf_seed.json'); W = {e['c']: e for e in E['e']}; D = load('dividends.json', {}); new = 0; seen = 0
    for r in csv.DictReader(io.StringIO(get('https://www.twse.com.tw/exchangeReport/TWT48U_ALL?response=open_data'))):
        c = (r.get('股票代號') or '').strip(); seen += 1
        if c not in W:
            continue
        ex = roc(r.get('除權息日期') or r.get('除權除息日期') or ''); a = num(r.get('現金股利'))
        if a == a and a > 0 and ex not in D.setdefault(c, {}):
            D[c][ex] = a; new += 1
            m = (datetime.fromisoformat(ex) + timedelta(days=25)).month
            W[c]['pay'] = [q for q in W[c]['pay'] if q[0] != m] + [[m, a]]; W[c]['est'] = True
    save('dividends.json', D); save('etf.json', E)
    return f'{seen} 列，新增 {new}'


# ---- 新聞 ----
# 每個詞的方向。先看長的詞，找到就把那一段拿掉，避免「跌幅收斂」又被算成跌。
WORDS = {1: '跌幅收斂 由黑翻紅 由貶翻升 影響有限 衝擊有限 貿易休戰 貿易休兵 延長休戰 止跌 反彈 大漲 上漲 走高 收高 收紅 飆 漲停 創新高 創高 新高 買超 回補 升值 利多 優於預期 超預期 成長 年增 月增 看好 上修 調升 降息 擴產 得標 庫藏股 轉盈 回溫 站上 站回 收復 重返 強勁 暢旺 看旺 強強滾 續旺'.split(),
         -1: '漲幅收斂 由紅翻黑 由升轉貶 上沖下洗 重挫 大跌 下跌 走低 收低 收黑 跌破 跌停 暴跌 翻車 賣超 提款 貶值 利空 不如預期 低於預期 衰退 年減 月減 看淡 下修 調降 升息 關稅 制裁 管制 禁令 反制 裁員 虧損 轉虧 停工 火災 強震 開戰 戰爭 疫情 駭客 資安事件 警示 示警 失守 量縮 崩 恐慌 熊市 跌'.split()}
LEX = sorted([(w, s) for s, l in WORDS.items() for w in l], key=lambda x: -len(x[0]))
GROUPS = {'半導體': '半導體 晶片 台積電 聯電 記憶體 晶圓 IC 費半 封測', '電子零組件': 'PCB 被動元件 載板 銅箔 CCL', '電腦及週邊設備': 'AI伺服器 伺服器 廣達 緯創 鴻海 筆電', '航運': '航運 貨櫃 長榮 陽明 萬海 運價', '金融保險': '金控 銀行 壽險 金融股', '生技醫療': '生技 新藥 防疫 疫苗', '通信網路': '網通 低軌衛星 光通訊 CPO 矽光子', '電機機械': '重電 機器人 工具機', '汽車': '電動車 車用 特斯拉', '鋼鐵': '鋼鐵 中鋼', '塑膠': '塑化 台塑 石化'}


def mark(t):
    s = 0; hit = []
    t = re.sub('漲跌幅|跌幅限制|漲停板制度', '', t)
    if re.search('[？?]', t):  # 問句沒有答案，不算分
        return 0, []
    for w, v in LEX:
        if w in t:
            if re.search(r'(未|不|沒|難|恐難|免)' + re.escape(w), t):
                v = -v
            s += v; hit.append(w); t = t.replace(w, '／')
    return (s > 0) - (s < 0), hit[:3]


def once_per_event(L):
    """同一件事很多家都在寫：同一個關鍵詞、同一個方向，最多算兩則，其他列著但不計分。"""
    n = {}
    for a in L:
        if a['m'] and a['w']:
            k = (a['w'][0], a['m']); n[k] = n.get(k, 0) + 1
            if n[k] > 2:
                a['m'] = 0; a['dup'] = 1
    return L


def norm(t):
    return re.sub(r'[\W_]', '', t)


TW = re.compile(r'台股|加權指數|大盤|台積電|外資|投信|三大法人|櫃買|類股|族群|概念股|半導體|記憶體|晶圓|封測|伺服器|載板|外銷訂單|景氣燈號|央行|新台幣|台幣|ETF|航運|金控|鴻海|聯發科|台達電')
WD = re.compile(r'美股|道瓊|那斯達克|標普|費半|費城半導體|聯準會|Fed|鮑爾|川普|關稅|出口管制|晶片法|輝達|NVIDIA|美光|日圓|日股|韓股|陸股|油價|美債|通膨|非農|CPI|貿易戰|休戰', re.I)
FIN = re.compile(r'股|市場|經濟|指數|投資|營收|訂單|出口|關稅|晶片|半導體|升息|降息|匯|利率|產業|供應鏈|訂價|獲利|管制|科技|法人|外資|油價|通膨')
OFF = re.compile('咖啡|飯店|君悅|餐廳|美食|旅遊|演唱會|星座|彩券|球賽|職棒|學者：半導體為台捷')
SITES = {'udn.com': '聯合新聞網', 'money.udn.com': '經濟日報', 'ec.ltn.com.tw': '自由財經', 'news.ltn.com.tw': '自由時報', 'chinatimes.com': '中時新聞網', 'ctee.com.tw': '工商時報', 'cna.com.tw': '中央社', 'cnyes.com': '鉅亨網', 'news.cnyes.com': '鉅亨網', 'ettoday.net': 'ETtoday', 'finance.ettoday.net': 'ETtoday', 'technews.tw': '科技新報', 'finance.technews.tw': '科技新報', 'setn.com': '三立新聞網', 'moneydj.com': 'MoneyDJ', 'tw.stock.yahoo.com': 'Yahoo 股市', 'tw.news.yahoo.com': 'Yahoo 新聞', 'newtalk.tw': '新頭殼', 'nownews.com': 'NOWnews', 'storm.mg': '風傳媒', 'cw.com.tw': '天下雜誌', 'businesstoday.com.tw': '今周刊', 'wealth.com.tw': '財訊', 'bnext.com.tw': '數位時代', 'digitimes.com.tw': 'DIGITIMES', 'taiwannews.com.tw': 'Taiwan News', 'rti.org.tw': '中央廣播電臺', 'news.pts.org.tw': '公視新聞', 'tvbs.com.tw': 'TVBS', 'news.tvbs.com.tw': 'TVBS', 'ebc.net.tw': '東森新聞', 'fnc.ebc.net.tw': '東森財經', 'mirrormedia.mg': '鏡週刊', 'epochtimes.com': '大紀元', 'epochtimes.com.tw': '大紀元', 'news.ustv.com.tw': '非凡新聞'}
SIMP = set('国汇涨发个业时东车长门见经济过为华东'.replace('经济', '经')) - set('個')


def gkg(hours):
    """GDELT 每 15 分鐘一包的公開檔案（可商用，需註明來源並連結），裡面有各新聞網站的標題和網址。"""
    base = 'http://data.gdeltproject.org/gdeltv2/'
    t = datetime.now(timezone.utc) - timedelta(minutes=20); t = t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)
    out = []; okf = bad = 0; hosts = {}
    for i in range(int(hours * 4)):
        k = t - timedelta(minutes=15 * i)
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{base}{k:%Y%m%d%H%M%S}.translation.gkg.csv.zip', headers={'User-Agent': UA}), timeout=40) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
        except Exception as e:  # noqa
            bad += 1; err = e
            if bad >= 6 and not okf:
                raise RuntimeError(f'GDELT 檔案連不上：{err}')
            continue
        okf += 1
        for line in io.TextIOWrapper(z.open(z.namelist()[0]), 'utf-8', 'replace'):
            c = line.rstrip('\n').split('\t')
            if len(c) < 27 or 'srclc:zho' not in c[25]:
                continue
            m = re.search(r'<PAGE_TITLE>(.*?)</PAGE_TITLE>', c[26]); h = re.sub(r'^www\.', '', c[3].lower())
            if not m:
                continue
            host = re.sub(r'^www\.', '', urllib.parse.urlparse(c[4]).hostname or ''); hosts[host] = hosts.get(host, 0) + 1
            name = SITES.get(host) or SITES.get(h) or (host if host.endswith('.tw') else None)
            tt = html.unescape(html.unescape(m.group(1))).strip()
            if not name or not c[4].startswith('http') or any(q in SIMP for q in tt):
                continue
            tt = re.split(r'\s*[|｜]\s*|\s+-\s+', tt)[0].strip(); tt = re.sub(r'\s+', ' ', tt)
            w = bool(WD.search(tt)); l = bool(TW.search(tt))
            if not (8 <= len(tt)) or not (w or l) or not FIN.search(tt):
                continue
            out.append(dict(t=tt[:64], u=c[4], s=host, n=name, at=k.astimezone(TP).isoformat(timespec='minutes'), k='tw' if l else 'w'))
    if not okf:
        raise RuntimeError('GDELT 檔案連不上')
    print(f'GDELT {okf} 包、缺 {bad} 包，中文網站', sorted(hosts.items(), key=lambda x: -x[1])[:25], '符合', len(out))
    return out


def announcements():
    """上市櫃公司每日重大訊息，只留對公司有明顯影響的主旨。"""
    out = []
    for u in ('https://openapi.twse.com.tw/v1/opendata/t187ap04_L', 'https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O'):
        for r in json.loads(get(u)):
            r = {k.strip(): v for k, v in r.items()}
            t = re.sub(r'\s+', '', r.get('主旨') or ''); c = r.get('公司代號') or r.get('SecuritiesCompanyCode'); n = r.get('公司名稱') or r.get('CompanyName'); d = roc(r.get('發言日期') or r.get('Date') or '')
            if re.search('資安|火災|停工|訴訟|虧損|自結|庫藏股|得標|重整|下市|減資|併購|合併|擴產|災|罰|澄清', t):
                out.append(dict(t=f'{n}：{t}'[:70], u='https://mops.twse.com.tw/mops/#/web/t05sr01_1', s='公開資訊觀測站', at=d + 'T00:00+08:00', k='co', c=c))
    return out


def fed():
    out = []
    for i in ET.fromstring(get('https://www.federalreserve.gov/feeds/press_all.xml')).iter('item'):
        at = parsedate_to_datetime(i.findtext('pubDate')).astimezone(TP)
        if NOW - at < timedelta(days=4):
            out.append(dict(t=i.findtext('title').strip()[:110], u=i.findtext('link'), s='美國聯準會', at=at.isoformat(timespec='minutes'), k='w'))
    return out


def news():
    old = load('news.json', {'items': []}); got = []; ok = {}; gat = old.get('gat')
    since = NOW - timedelta(hours=72 if NOW.weekday() in (0, 5, 6) else 24)
    try:
        fresh = (NOW - datetime.fromisoformat(old['gat'])).total_seconds() / 3600 if old.get('gat') else 99
        r = gkg(min(30, max(1, fresh + .5))); ok['gdelt'] = len(r); got += r; gat = NOW.isoformat(timespec='minutes')
    except Exception as e:  # noqa
        ok['gdelt'] = f'FAIL {e}'
    for n, f in (('co', announcements), ('fed', fed)):
        try:
            r = f(); ok[n] = len(r); got += r
        except Exception as e:  # noqa
            ok[n] = f'FAIL {e}'
    print(ok)
    if not any(isinstance(v, int) and v for v in ok.values()):
        raise RuntimeError('全部來源都失敗，保留上次的新聞')
    got += [i for i in old['items'] if i['u'] not in {g['u'] for g in got}]
    got = [i for i in got if i.get('k') == 'co' or i.get('s') == '美國聯準會' or ((TW.search(i['t']) or WD.search(i['t'])) and not OFF.search(i['t']))]
    seen, L = [], []
    for a in sorted(got, key=lambda a: a['at'], reverse=True):
        if datetime.fromisoformat(a['at']) < since:
            continue
        g = {norm(a['t'])[i:i + 2] for i in range(len(norm(a['t'])) - 1)}
        if not g or any(len(g & h) / min(len(g), len(h)) > .5 for h in seen):
            continue
        seen.append(g); a['m'], a['w'] = mark(a['t']); a['g'] = [n for n, ws in GROUPS.items() if any(w in a['t'] for w in ws.split())]; L.append(a)
    L = once_per_event(L)
    hit = [a for a in L if a['m']][:40]; rest = [a for a in L if not a['m']][:10]
    up = sum(a['m'] > 0 for a in hit); dn = sum(a['m'] < 0 for a in hit)
    o = dict(at=NOW.isoformat(timespec='minutes'), gat=gat, up=up, dn=dn, items=hit + rest, src=ok)
    save('news.json', o)
    # 成績單：交易日開盤前最後一次的判讀記下來，收盤後再對答案。只記事前的，不回頭補。
    T = load('track.json', {}); d = f'{NOW:%Y-%m-%d}'
    if NOW.weekday() < 5 and NOW.hour < 9 and up + dn >= 5:
        T[d] = dict(up=up, dn=dn, at=o['at'], say=(up > dn) - (up < dn))
    for k, h in load('index.json', {}).items():
        if k in T and 'pct' in h:
            T[k]['real'] = h['pct']
    save('track.json', T)
    return dict(up=up, dn=dn, n=len(L), src=ok)


if __name__ == '__main__':
    if '--news' not in sys.argv:
        for n, f in (('指數', index), ('上櫃指數', otc), ('產業別', industry), ('ETF 收盤', etf), ('除息預告', dividends)):
            step(n, f)
    step('新聞', news)
    json.dump([list(map(str, l)) for l in LOG], open(os.path.join(X, 'log.json'), 'w'), ensure_ascii=False, indent=1)
