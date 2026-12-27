"""十句股市老話，用全部上市櫃股票的日 K 對答案。算法兩種寫法核對過。"""
import re, warnings
import numpy as np
warnings.filterwarnings('ignore')


def run(days):
    codes = sorted({r[0] for q in days for m in ('tw', 'two') for r in q[m] if re.fullmatch(r'[1-9]\d{3}', r[0]) and '-創' not in r[1]}); at = {c: i for i, c in enumerate(codes)}
    Z = np.full((6, len(days), len(codes)), np.nan)
    for t, q in enumerate(days):
        for m in ('tw', 'two'):
            for r in q[m]:
                if r[0] in at:
                    Z[:, t, at[r[0]]] = r[2:8]
    O, H, L, C, V, A = Z; T, N = C.shape
    def sh(x,k):
        y=np.full_like(x,np.nan)
        if k>0:y[k:]=x[:-k]
        elif k<0:y[:k]=x[-k:]
        else:y=x.copy()
        return y
    def roll(x,n,f):
        y=np.full_like(x,np.nan)
        for t in range(n-1,T):
            w=x[t-n+1:t+1];ok=np.isfinite(w).all(0);y[t]=np.where(ok,f(w,axis=0),np.nan)
        return y
    R=C/sh(C,1)-1; bad=np.abs(R)>.105; R1=np.where(bad,np.nan,R)
    def back(n,x=None): # n 天前到今天的連乘報酬，含壞跳空就變 nan
        return np.where(np.isfinite(roll(R1,n,np.sum)),C/sh(C,n)-1,np.nan)
    liq=sh(roll(A,20,np.mean),0)>=1e7
    clean20=np.isfinite(roll(R1,20,np.sum))
    U=liq&clean20                                  # 可比較的股票日
    def fwd(h):
        ok=np.isfinite(sh(roll(R1,h,np.sum),-h));return np.where(ok,sh(C,-h)/C-1,np.nan)
    F={h:fwd(h) for h in(1,3,5,10,20)}
    avgv=lambda n:sh(roll(V,n,np.mean),1)
    ma=lambda n:roll(C,n,np.mean)
    body=np.abs(C-O)
    def S1(k=.5,n=20): return V<k*avgv(n)
    def S2(r=.05,k=3): return (R1>=r)&(V>=k*avgv(20))&(C>O)
    def S3(m=0): 
        red=(C>O)&(C/O-1>m);up=C>sh(C,1)
        s=lambda x,k:np.nan_to_num(sh(x.astype(float),k)).astype(bool)
        return red&s(red,1)&s(red,2)&up&s(up,1)
    def S4(a=5,b=20):
        x=ma(a);y=ma(b);return (x>y)&(sh(x,1)<=sh(y,1))
    def S5(b=20):
        y=ma(b);return (C<y)&(sh(C,1)>=sh(y,1))
    def S7(k=3,tot=0):
        d=C<sh(C,1);s=d.copy()
        for i in range(1,k): s&=np.nan_to_num(sh(d.astype(float),i)).astype(bool)
        return s&(back(k)<=-tot)
    def S8(n=60): 
        return C>=roll(C,n,np.max)
    def S9(k=2,prev=-.05):
        lo=np.minimum(O,C)-L;up=H-np.maximum(O,C)
        return (lo>=k*body)&(lo>=.02*C)&(up<=body+.003*C)&(back(5)<=prev)
    def S10(): return (R1>=.095)&(C>=H-1e-9)
    rng=np.random.default_rng(7)
    def stat(sig,h,B=4000,bl=10,mask=None):
        f=F[h];ok=U&np.isfinite(f);s=sig&ok
        if mask is not None: s=s&mask[:,None]
        n=s.sum(1);use=n>0
        up=(f>0)
        ps=np.where(use,(up&s).sum(1),0.);pb=np.where(ok.sum(1)>0,(up&ok).sum(1)/np.maximum(ok.sum(1),1),0)
        ms=np.where(use,np.where(s,f,0).sum(1),0.);mb=np.where(ok.sum(1)>0,np.where(ok,f,0).sum(1)/np.maximum(ok.sum(1),1),0)
        X=np.c_[n,ps,n*pb,ms,n*mb].astype(float)
        tot=X.sum(0)
        days=np.where(ok.sum(1)>0)[0];a,b=days.min(),days.max()+1;Y=X[a:b];D=len(Y)
        st=rng.integers(0,D,(B,D//bl+1));idx=((st[:,:,None]+np.arange(bl))%D).reshape(B,-1)[:,:D]
        W=Y[idx].sum(1);dp=(W[:,1]-W[:,2])/W[:,0];dm=(W[:,3]-W[:,4])/W[:,0]
        q=lambda v:[float(x) for x in np.nanpercentile(v,[.25,2.5,97.5,99.75])]
        return dict(n=int(tot[0]),days=int(use.sum()),stocks=int(s.any(0).sum()),up=tot[1]/tot[0],base=tot[2]/tot[0],diff=(tot[1]-tot[2])/tot[0],ci=q(dp),mean=tot[3]/tot[0],bmean=tot[4]/tot[0],cim=q(dm))
    half=np.arange(T)<T//2+10
    say=[('量縮會漲',S1(),[S1(.6),S1(.4),S1(.5,10),S1(.7)]),('爆量長紅，後面還有',S2(),[S2(.05,2),S2(.04,3),S2(.07,3),S2(.05,5)]),
    ('紅三兵，準備漲',S3(),[S3(.01),S3(.005),S3(.02)]),('黃金交叉就買',S4(),[S4(5,10),S4(10,20),S4(5,60),S4(20,60)]),
    ('跌破月線快跑',S5(),[S5(10),S5(60),S5(18),S5(22)]),('連跌三天會反彈',S7(),[S7(4),S7(5),S7(3,.05),S7(3,.1)]),
    ('創新高還有新高',S8(),[S8(20),S8(40),S8(80)]),('長下影線，止跌了',S9(),[S9(3),S9(2,-.08),S9(2,0),S9(1.5)]),('漲停隔天還會漲',S10(),[])]

    sig=roll(R1,20,np.std)
    # 缺口對照：同一天、同樣遠（用各檔自己的波動換算）的價位，一般股票 20 天內碰得到的比例
    def fut(x,h,f):
        y=np.full_like(x,np.nan)
        for t in range(T-h):
            w=x[t+1:t+h+1];y[t]=np.where(np.isfinite(w).all(0),f(w,axis=0),np.nan)
        return y
    def gapv(h=20,g=.01,B=4000,mask=None,bl=10):
        ok=U&np.isfinite(sh(roll(R1,h,np.sum),-h))&(sig>0);mn=(fut(L,h,np.min)/C-1)/sig;mx=(fut(H,h,np.max)/C-1)/sig;pH,pL=sh(H,1),sh(L,1);out=np.zeros((T,3))
        for t in range(1,T-h):
            k=ok[t]&np.isfinite(mn[t])&np.isfinite(mx[t])
            if k.sum()<50 or(mask is not None and not mask[t]):continue
            a=np.sort(mn[t,k]);b=np.sort(mx[t,k]);u=np.where(k&(L[t]>pH[t]*(1+g)))[0];d=np.where(k&(H[t]<pL[t]*(1-g)))[0]
            xu=(pH[t,u]/C[t,u]-1)/sig[t,u];xd=(pL[t,d]/C[t,d]-1)/sig[t,d]
            out[t]=[len(u)+len(d),(mn[t,u]<=xu+1e-9).sum()+(mx[t,d]>=xd-1e-9).sum(),(np.searchsorted(a,xu+1e-9,'right')/len(a)).sum()+(1-np.searchsorted(b,xd-1e-9,'left')/len(b)).sum()]
        ds=np.where(out[:,0]>0)[0];Y=out[ds.min():ds.max()+1];D=len(Y);s=out.sum(0);st=rng.integers(0,D,(B,D//bl+1));idx=((st[:,:,None]+np.arange(bl))%D).reshape(B,-1)[:,:D];W=Y[idx].sum(1);dp=(W[:,1]-W[:,2])/W[:,0]
        return dict(n=int(s[0]),days=len(ds),up=s[1]/s[0],base=s[2]/s[0],diff=(s[1]-s[2])/s[0],ci=[float(x) for x in np.percentile(dp,[.25,2.5,97.5,99.75])])
    g={h:gapv(h) for h in(5,10,20)}

    out = []; DEF={'量縮會漲':'成交量不到前 20 天平均的一半','爆量長紅，後面還有':'漲 5% 以上、量是平常 3 倍以上','紅三兵，準備漲':'連三天收紅，而且一天比一天高','黃金交叉就買':'5 日線往上穿過 20 日線','跌破月線快跑':'收盤跌破 20 日線','連跌三天會反彈':'連續三天收盤下跌','創新高還有新高':'收盤是 60 天以來最高','長下影線，止跌了':'跌了一波後出現長下影線','漲停隔天還會漲':'收在漲停板','跳空缺口必補':'跳空超過 1%'}
    def add(nm, h, r, same, n):
        c = r['ci']; vd = 'hold' if (c[0] > 0 or c[3] < 0) and same else 'maybe' if (c[1] > 0 or c[2] < 0) and same else 'none'
        out.append([nm, h, round(r['up'] * 100, 1), round(r['base'] * 100, 1), int(r['n']), vd, DEF[nm]])
    for nm, s, vs in say:
        h = 1 if nm.startswith('漲停') else 5; r = stat(s, h); sg = np.sign(r['diff']); d = lambda x, m=None: float(stat(x, h, 100, mask=m)['diff'])
        ds = [d(s, half), d(s, ~half)] + ([d(v) for v in vs] if vs else [d(R1 >= .09), d((R1 >= .098) & (C >= H - 1e-9))])
        add(nm, h, r, all(np.sign(x) == sg for x in ds), 0)
    r = gapv(20); ds = [float(gapv(20, .01, 100, m)['diff']) for m in (half, ~half)] + [float(gapv(20, x, 100)['diff']) for x in (.005, .02, .03)]
    add('跳空缺口必補', 20, r, all(np.sign(x) == np.sign(r['diff']) for x in ds), 0)
    F[91] = np.where(np.isfinite(sh(R1, -1)), sh(C, -1) / sh(O, -1) - 1, np.nan); oc = stat(S10(), 91)
    return dict(f=days[0]['d'], t=days[-1]['d'].replace('-', ''), d=len(days), s=out, oc=[round(float(oc['up']) * 100, 1), round(float(oc['base']) * 100, 1)])
