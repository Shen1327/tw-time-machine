{
const{$,el,f1,chips,pick,onTab,serif}=T,ST=[.03,.05,.07,.1,.15],LIST=T.once('s/list.json'),CAL=T.once('s/cal.json'),PK={};
const PC=s=>Math.round(s*100)+'%';let cur=null,sl=.07,H=20,mode='sim',salt=0,O=null,real=null,sim=null,anim=0,R=[{s:.05,t:0},{s:.1,t:.2}];
const dec=([u,a])=>{let p=0;const b=[];for(let i=0;i<a.length;i+=4){const c=p+a[i],o=c+a[i+1];b.push([o,Math.max(o,c)+a[i+2],Math.min(o,c)-a[i+3],c].map(x=>x*u/100));p=c}return b};
const rng=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
// 每條路都是 [開,高,低,收] 相對買進價，平鋪在一個陣列裡
function realPaths(b){const I=[];for(let i=0;i+H<b.length;i++){let ok=true;for(let k=i+1;k<=i+H;k++)if(Math.abs(b[k][3]/b[k-1][3]-1)>.105){ok=false;break}if(ok)I.push(i)}
  const P=new Float32Array(I.length*H*4);I.forEach((i,n)=>{for(let k=0;k<H;k++)for(let q=0;q<4;q++)P[(n*H+k)*4+q]=b[i+1+k][q]/b[i][3]});return{P,N:I.length,H}}
function simPaths(b){const r=[];for(let i=1;i<b.length;i++){const c=b[i-1][3];if(Math.abs(b[i][3]/c-1)<=.105)r.push(b[i].map(x=>Math.log(x/c)))}
  const L=r.slice(-100),mu=L.reduce((a,x)=>a+x[3],0)/L.length*.75,N=10000,P=new Float32Array(N*H*4),g=rng(salt*7919+parseInt(cur[0],10)),lim=Math.log(1.1),lom=Math.log(.9),cl=x=>Math.min(lim,Math.max(lom,x-mu));
  for(let n=0;n<N;n++){let s=0,o=0,q=Math.floor(g()*5),i=0;for(let k=0;k<H;k++){if(!k||i>=5){o=Math.floor(g()*(L.length-4));i=k?0:q}const d=L[o+i++],j=(n*H+k)*4;P[j]=Math.exp(s+cl(d[0]));P[j+1]=Math.exp(s+cl(d[1]));P[j+2]=Math.exp(s+cl(d[2]));s+=cl(d[3]);P[j+3]=Math.exp(s)}}return{P,N,H}}
function play({P,N,H},s,t){const S=1-s,G=t?1+t:1e9,at=new Uint8Array(N),kind=new Uint8Array(N),end=new Float32Array(N),net=new Float32Array(N);let stop=0,back=0,take=0,win=0;
  for(let n=0;n<N;n++){let e=0,a=H,z=0,bk=false;for(let k=0;k<H;k++){const j=(n*H+k)*4;if(P[j+2]<=S+1e-6){e=Math.min(P[j],S);a=k+1;z=1;for(let q=k+1;q<H;q++)if(P[(n*H+q)*4+1]>=1-1e-6){bk=true;break}break}if(P[j+1]>=G-1e-6){e=Math.max(P[j],G);a=k+1;z=3;break}}
    if(!z)e=P[(n*H+H-1)*4+3];at[n]=a;kind[n]=z===1&&bk?2:z;end[n]=e;net[n]=e*.995575/1.001425-1;if(z===1){stop++;if(bk)back++}else if(z===3)take++;if(net[n]>0)win++}
  const q=Float32Array.from(net).sort(),Q=p=>q[Math.min(N-1,Math.floor(p*N))];return{N,at,kind,end,stop,back,take,win,med:Q(.5),lo:Q(.05),hi:Q(.95)}}
const src=()=>mode==='sim'?(sim??=simPaths(cur[2])):(real??=realPaths(cur[2])),n0=x=>x.toLocaleString('en-US'),pp=(a,n)=>Math.round(a/n*100)+'%';
function text(){const S=src();O=play(S,sl,0);const h=$('sl');h.textContent='';h.append(el('span','x',`${n0(O.stop)} 次被掃出`),el('span','',mode==='sim'?`重播一萬次，停損 ${PC(sl)}`:`真的走過 ${O.N} 次，停損 ${PC(sl)}`));
  $('ss').textContent=`${cur[1]} ${cur[0]}，買進後最多抱 ${H} 天`;$('sb').textContent=O.stop?`被掃出的那些，有 ${pp(O.back,O.stop)} 在期限內又漲回買進價。`:'這段路上一次都沒有碰到停損。';
  const r=play(real??=realPaths(cur[2]),sl,0),m=play(sim??=simPaths(cur[2]),sl,0);
  $('sv').textContent=`同一檔、同樣停損：重播說 ${pp(m.stop,m.N)} 會被掃出，過去 140 天真的走過的是 ${pp(r.stop,r.N)}。`;
  CAL().then(c=>{const k=c[Math.round(sl*100)];$('sc').textContent=k?`我們考過這個方法：拿過去 ${c.n} 個買進日、全部股票來猜停損 ${Math.round(sl*100)}%，它說 ${k[0]}% 會被掃出，結果是 ${k[1]}%。${k[1]>k[0]+3?'它低估了，實際更容易被掃到。':k[0]>k[1]+3?'它高估了，實際沒那麼容易被掃到。':'這一段算接近。'}`:''}).catch(()=>{})}
const COL=[[179,209,205],[232,64,31],[246,205,110],[179,209,205]];
function draw(upto){const c=$('fan'),w=c.clientWidth,h=c.clientHeight||320;if(!w||!O)return;const S=src(),r=Math.min(2,devicePixelRatio||1),end=[];for(let n=0;n<S.N;n+=Math.max(1,S.N/400|0))for(let k=0;k<H;k++)end.push(S.P[(n*H+k)*4+3]-1);end.sort((a,b)=>a-b);
  const lo=Math.min(-sl*1.3,end[end.length*.005|0]),hi=Math.max(sl*.8,end[end.length*.995|0]),W=w*r|0,Z=h*r|0;c.width=W;c.height=Z;const x=c.getContext('2d'),Y=v=>(hi-v)/(hi-lo)*(Z-28*r)+14*r,X=k=>k/H*W;
  if(mode==='sim'){ // 一萬條路疊成濃淡
    const gw=Math.min(W,520),gh=Math.min(Z,360),A=new Float32Array(gw*gh),B=new Float32Array(gw*gh),yy=v=>Y(v)/Z*gh,last=upto/H*(gw-1);
    for(let n=0;n<S.N;n++){const hit=O.kind[n]===1||O.kind[n]===2,stop=hit?O.at[n]:H,M=hit?B:A;let p=0;for(let k=0;k<stop;k++){const e=hit&&k===stop-1?O.end[n]-1:S.P[(n*H+k)*4+3]-1,a=k/H*(gw-1),b=(k+1)/H*(gw-1),from=Math.ceil(a),to=Math.min(Math.floor(b),last);for(let i=from;i<=to;i++){const y=yy(p+(e-p)*(i-a)/(b-a))|0;if(y>=0&&y<gh)M[y*gw+i]++}p=e}}
    for(const M of[A,B])for(let i=0;i<gw;i++){let p=0,q=M[i];for(let y=0;y<gh;y++){const c=q,n=y+1<gh?M[(y+1)*gw+i]:0;M[y*gw+i]=(p+2*c+n)/4;p=c;q=n}}
    const im=new ImageData(gw,gh),top=new Float32Array(gw),mx=new Float32Array(gw);for(let i=0;i<A.length;i++)top[i%gw]=Math.max(top[i%gw],A[i]+B[i]);for(let i=0;i<gw;i++){let s=0,n=0;for(let k=-14;k<=14;k++)if(top[i+k]>0){s+=top[i+k];n++}mx[i]=Math.max(8,s/(n||1))*.8}for(let i=0;i<A.length;i++){const m=mx[i%gw],a=Math.min(1,Math.pow(A[i]/m,.7)),b=Math.min(1,Math.pow(B[i]/m,.7)),j=i*4;for(let q=0;q<3;q++)im.data[j+q]=Math.min(255,11+(COL[0][q]-11)*a+(COL[1][q]-11)*b*.9);im.data[j+3]=255}
    const o=document.createElement('canvas');o.width=gw;o.height=gh;o.getContext('2d').putImageData(im,0,0);x.imageSmoothingEnabled=true;x.drawImage(o,0,0,W,Z)}
  else{x.fillStyle='#0b0b0c';x.fillRect(0,0,W,Z);for(const z of[0,1,2])for(let n=0;n<S.N;n++)if(O.kind[n]===z){const e=O.at[n],m=Math.min(z?e:H,upto),pt=k=>x.lineTo(X(k+1),Y(k===e-1&&z?O.end[n]-1:S.P[(n*H+k)*4+3]-1));x.strokeStyle=`rgba(${COL[z]},${z?.7:.45})`;x.lineWidth=(z?1.3:1)*r;x.beginPath();x.moveTo(0,Y(0));for(let k=0;k<m;k++)pt(k);x.stroke();if(z===2&&upto>e){x.strokeStyle=`rgba(${COL[z]},.22)`;x.beginPath();for(let k=e-1;k<Math.min(H,upto);k++)pt(k);x.stroke()}}}
  x.font=`${14*r}px "Noto Sans TC","PingFang TC",sans-serif`;x.textAlign='left';for(const[v,t,k]of[[0,'買進價','#f3eee2'],[-sl,`停損 ${PC(sl)}`,'#ff5b3d']]){x.fillStyle=k;x.fillRect(0,Y(v)-r/2,W,r);x.textAlign='right';x.lineWidth=4*r;x.strokeStyle='#0b0b0c';x.lineJoin='round';x.strokeText(t,W-8*r,Y(v)+(v?19:-8)*r);x.fillText(t,W-8*r,Y(v)+(v?19:-8)*r)}}
function run(){cancelAnimationFrame(anim);text();if(matchMedia('(prefers-reduced-motion:reduce)').matches){draw(H);return bars(),cmp()}
  bars();cmp();const t0=performance.now(),tick=t=>{const k=Math.min(1,(t-t0)/1300);draw(H*k);if(k<1)anim=requestAnimationFrame(tick)};anim=requestAnimationFrame(tick)}
function bars(){const D=$('stops');D.textContent='';for(const s of ST){const r=play(src(),s,0),b=el('button'),q=el('span','q');b.setAttribute('aria-pressed',s===sl);b.append(el('b','',Math.round(s*100)+'%'),q);for(const[n,c]of[[r.N-r.stop,'#5b7d7c'],[r.back,'#f6cd6e'],[r.stop-r.back,'#e8401f']]){const i=el('i','',n/r.N>.09?pp(n,r.N):'');i.style.cssText=`flex:${n||.001} 1 0;background:${c}`;q.append(i)}
    b.setAttribute('aria-label',`停損 ${Math.round(s*100)}%：沒碰到 ${pp(r.N-r.stop,r.N)}，被掃後漲回 ${pp(r.back,r.N)}，被掃後沒漲回 ${pp(r.stop-r.back,r.N)}`);b.onclick=()=>{sl=s;run()};D.append(b)}}
function cmp(){const Z=R.map(x=>play(src(),x.s,x.t)),B=$('cmp');B.textContent='';const row=(k,g,c)=>{const t=el('tr');t.append(el('td','',k));Z.forEach(z=>t.append(el('td',c?(c(z)>0?'u':'d'):'',g(z))));B.append(t)},p=x=>(x>0?'+':x<0?'−':'')+Math.abs(x*100).toFixed(1)+'%';
  row('被掃出場',z=>pp(z.stop,z.N));row('掃出後又漲回來',z=>pp(z.back,z.N));row('碰到停利',z=>pp(z.take,z.N));row('最後有賺',z=>pp(z.win,z.N));row('正中間那次',z=>p(z.med),z=>z.med);row('最慘 5% 至少賠',z=>p(z.lo),z=>z.lo)}
async function choose(x){const k=x[2];const p=await(PK[k]??=T.once(`s/${k}.json`))();cur=[x[0],x[1],dec(p[x[0]])];sim=real=null;salt=0;run()}
$('fan').textContent='';chips('sm',[['sim','重播一萬次'],['real','真的走過的']],()=>mode,v=>{mode=v;$('again').hidden=v!=='sim';$('k2').hidden=v==='sim';run()});chips('sd',[[5,'抱 5 天'],[10,'抱 10 天'],[20,'抱 20 天']],()=>H,v=>{H=v;sim=real=null;run()});
$('again').onclick=()=>{salt++;sim=null;run()};
R.forEach((r,k)=>{const d=el('div'),S=(t,L,key)=>{const l=el('label','',t),s=el('select');for(const[v,n]of L){const o=el('option','',n);o.value=v;s.append(o)}s.value=r[key];s.onchange=()=>{r[key]=+s.value;cmp()};l.append(s);return l};d.append(el('b','','甲乙'[k]),S('停損',ST.map(v=>[v,Math.round(v*100)+'%']),'s'),S('停利',[[0,'不設'],[.05,'5%'],[.1,'10%'],[.2,'20%'],[.3,'30%']],'t'));$('rules').append(d)});
pick('sq','sh',LIST,choose,'成交太少或剛上市的沒有放。');
const want=new URLSearchParams(location.search).get('s');
onTab(2,()=>{if(cur)return draw(H);LIST().then(L=>choose(L.find(x=>x[0]===want)||L[0])).catch(()=>{$('sl').textContent='資料沒有載入，請重新整理。'})});
addEventListener('resize',()=>{if(cur&&$('p2').clientWidth)draw(H)});
if(want)$('tabs').children[2].click();
T.stop={play,realPaths,simPaths,dec};
}
