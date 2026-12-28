"""這次要不要抓收盤資料？看的是「缺不缺」，不看排程是哪一條，因為 GitHub 的排程常常晚好幾個小時，也會整條漏掉。
最近一個已經收盤的交易日（台北 15:05 之後算收盤）還沒有個股或加權指數就印 1，否則印 0。"""
import json, os, sys
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def last_closed(now, holidays):
    d = now - timedelta(hours=15, minutes=5)
    while d.weekday() > 4 or f'{d:%Y%m%d}' in holidays:
        d -= timedelta(days=1)
    return d


def need(now, holidays, have, index):
    d = last_closed(now, holidays)
    return f'{d:%Y%m%d}' not in have or 'close' not in index.get(f'{d:%Y-%m-%d}', {})  # 加權指數常比個股晚公布


if __name__ == '__main__':
    p = lambda *a: os.path.join(ROOT, 'data', *a)
    rd = lambda f, e: json.load(open(f)) if os.path.exists(f) else e
    print(int(need(datetime.now(timezone(timedelta(hours=8))), set(rd(p('holidays.json'), [])),
                   {f[:8] for f in os.listdir(p('daily'))}, rd(p('extra', 'index.json'), {}))))
