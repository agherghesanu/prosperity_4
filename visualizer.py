"""
IMC Prosperity 4 - Interactive Trading Dashboard
==================================================
Usage:
    python visualizer.py prices1.csv trades1.csv [prices2.csv trades2.csv]
Output: dashboard.html
"""
import sys, csv, json

def load_prices(fp):
    rows = []
    with open(fp,"r") as f:
        for r in csv.DictReader(f,delimiter=";"):
            p = {"ts":int(r["timestamp"]),"product":r["product"],"mid":float(r["mid_price"]),"day":int(r["day"])}
            for l in [1,2,3]:
                for s in ["bid","ask"]:
                    pk,vk = s+"_price_"+str(l), s+"_volume_"+str(l)
                    p[s[0]+"p"+str(l)] = float(r[pk]) if r.get(pk,"") else None
                    p[s[0]+"v"+str(l)] = float(r[vk]) if r.get(vk,"") else None
            rows.append(p)
    return rows

def load_trades(fp):
    rows = []
    with open(fp,"r") as f:
        for r in csv.DictReader(f,delimiter=";"):
            rows.append({"ts":int(r["timestamp"]),"symbol":r["symbol"],"price":float(r["price"]),"qty":int(r["quantity"])})
    return rows

def generate_html(ap,at,out="dashboard.html"):
    products = sorted(set(r["product"] for r in ap))
    days = sorted(set(r["day"] for r in ap))
    data = {}
    for prod in products:
        data[prod] = {}
        for day in days:
            dp = sorted([r for r in ap if r["product"]==prod and r["day"]==day], key=lambda x:x["ts"])
            step = max(1,len(dp)//800)
            sp = dp[::step]
            dt = [t for t in at if t["symbol"]==prod]
            data[prod][str(day)] = {
                "prices":[{"t":r["ts"],"m":r["mid"],"b1":r["bp1"],"a1":r["ap1"],"b2":r.get("bp2"),"a2":r.get("ap2"),"bv1":r.get("bv1"),"av1":r.get("av1")} for r in sp],
                "trades":[{"t":t["ts"],"p":t["price"],"q":t["qty"]} for t in dt]
            }
    with open(out,"w",encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>Prosperity 4 Dashboard</title>')
        f.write('<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">')
        f.write("""<style>
:root{--bg0:#0a0e17;--bg1:#111827;--bg2:#161e2e;--bg3:#1e293b;--brd:#1e293b;--t1:#e2e8f0;--t2:#94a3b8;--t3:#64748b;--blue:#3b82f6;--cyan:#06b6d4;--green:#10b981;--red:#ef4444;--orange:#f59e0b;--purple:#8b5cf6}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Outfit',sans-serif;background:var(--bg0);color:var(--t1);min-height:100vh}
.hdr{padding:20px 32px;border-bottom:1px solid var(--brd);display:flex;align-items:center;justify-content:space-between}
.hdr h1{font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:600;letter-spacing:2px;text-transform:uppercase;background:linear-gradient(135deg,var(--cyan),var(--blue));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.hdr .sub{font-size:12px;color:var(--t3);font-family:'JetBrains Mono',monospace}
.ctrl{display:flex;gap:12px;padding:16px 32px;border-bottom:1px solid var(--brd);flex-wrap:wrap;align-items:center}
.cg{display:flex;gap:4px;align-items:center}
.cl{font-family:'JetBrains Mono',monospace;font-size:10px;text-transform:uppercase;letter-spacing:1.5px;color:var(--t3);margin-right:8px}
.btn{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:500;padding:6px 16px;border:1px solid var(--brd);background:var(--bg2);color:var(--t2);cursor:pointer;border-radius:6px;transition:all .2s}
.btn:hover{border-color:var(--t3);color:var(--t1);background:var(--bg3)}
.btn.on{border-color:var(--blue);color:var(--blue);background:rgba(59,130,246,.1);box-shadow:0 0 20px rgba(59,130,246,.3)}
.sbar{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:1px;margin:16px 32px;background:var(--brd);border-radius:10px;overflow:hidden}
.st{background:var(--bg2);padding:14px 16px;text-align:center}
.st .v{font-family:'JetBrains Mono',monospace;font-size:20px;font-weight:700;color:var(--cyan)}
.st .l{font-size:10px;text-transform:uppercase;letter-spacing:1.5px;color:var(--t3);margin-top:4px}
.charts{padding:16px 32px;display:flex;flex-direction:column;gap:16px}
.cc{background:var(--bg2);border:1px solid var(--brd);border-radius:12px;overflow:hidden}
.ch{display:flex;justify-content:space-between;align-items:center;padding:12px 20px;border-bottom:1px solid var(--brd)}
.ct{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:1.5px;color:var(--t2)}
.lg{display:flex;gap:16px}.li{display:flex;align-items:center;gap:6px;font-size:11px;color:var(--t3)}
.ld{width:8px;height:8px;border-radius:50%}
.cb{padding:8px}canvas{width:100%;display:block}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.tip{position:fixed;background:rgba(10,14,23,.95);border:1px solid var(--blue);padding:10px 14px;border-radius:8px;font-family:'JetBrains Mono',monospace;font-size:11px;pointer-events:none;display:none;z-index:1000;backdrop-filter:blur(10px);box-shadow:0 0 20px rgba(59,130,246,.3);max-width:280px}
.tip .tt{color:var(--cyan);font-weight:600;margin-bottom:4px}
.tip .tr{display:flex;justify-content:space-between;gap:16px;color:var(--t2)}
.tip .tv{color:var(--t1);font-weight:500}
@media(max-width:768px){.hdr,.ctrl,.charts{padding-left:16px;padding-right:16px}.sbar{margin:16px}.row2{grid-template-columns:1fr}}
</style></head><body>
<div class="hdr"><div><h1>Prosperity 4</h1><div class="sub">Trading Dashboard</div></div><div class="sub" id="info"></div></div>
<div class="ctrl"><div class="cg"><span class="cl">Product</span><div id="pbtn"></div></div><div class="cg"><span class="cl">Day</span><div id="dbtn"></div></div><div class="cg"><span class="cl">Show</span><button class="btn on" id="tT" onclick="sT=!sT;this.classList.toggle('on');draw()">Trades</button><button class="btn on" id="tB" onclick="sB=!sB;this.classList.toggle('on');draw()">Bid/Ask</button></div></div>
<div class="sbar" id="sbar"></div>
<div class="charts">
<div class="cc"><div class="ch"><span class="ct">Price &amp; Order Book</span><div class="lg"><div class="li"><div class="ld" style="background:var(--t1)"></div>Mid</div><div class="li"><div class="ld" style="background:var(--blue)"></div>Bid</div><div class="li"><div class="ld" style="background:var(--red)"></div>Ask</div><div class="li"><div class="ld" style="background:var(--orange)"></div>Trades</div></div></div><div class="cb"><canvas id="cP" height="380"></canvas></div></div>
<div class="row2">
<div class="cc"><div class="ch"><span class="ct">Bid-Ask Spread</span><div class="lg"><div class="li"><div class="ld" style="background:var(--green)"></div>Spread</div><div class="li"><div class="ld" style="background:var(--orange)"></div>Avg</div></div></div><div class="cb"><canvas id="cS" height="200"></canvas></div></div>
<div class="cc"><div class="ch"><span class="ct">Trade Volume by Price</span></div><div class="cb"><canvas id="cH" height="200"></canvas></div></div>
</div>
<div class="cc"><div class="ch"><span class="ct">Volume at Best Bid / Ask</span><div class="lg"><div class="li"><div class="ld" style="background:var(--blue)"></div>Bid Vol</div><div class="li"><div class="ld" style="background:var(--red)"></div>Ask Vol</div></div></div><div class="cb"><canvas id="cV" height="160"></canvas></div></div>
</div>
<div class="tip" id="tip"></div>
""")
        f.write('<script>\nvar D=' + json.dumps(data) + ',PR=' + json.dumps(products) + ',DY=' + json.dumps([str(d) for d in days]) + ';\n')
        f.write(r"""var cP=PR[0],cD=DY[0],sT=true,sB=true,dp=window.devicePixelRatio||1;
var pb=document.getElementById('pbtn'),db=document.getElementById('dbtn');
PR.forEach(function(p){var b=document.createElement('button');b.className='btn'+(p===cP?' on':'');b.textContent=p;b.onclick=function(){cP=p;ub();draw()};pb.appendChild(b)});
DY.forEach(function(d){var b=document.createElement('button');b.className='btn'+(d===cD?' on':'');b.textContent='Day '+d;b.onclick=function(){cD=d;ub();draw()};db.appendChild(b)});
function ub(){pb.querySelectorAll('.btn').forEach(function(b){b.classList.toggle('on',b.textContent===cP)});db.querySelectorAll('.btn').forEach(function(b){b.classList.toggle('on',b.textContent==='Day '+cD)})}
function sc(id){var c=document.getElementById(id),h=parseInt(c.getAttribute('height'));c.style.display='none';var r=c.parentElement.getBoundingClientRect();c.style.display='block';c.width=r.width*dp;c.height=h*dp;c.style.width=r.width+'px';c.style.height=h+'px';var x=c.getContext('2d');x.scale(dp,dp);return{x:x,w:r.width,h:h}}
function draw(){var d=D[cP];if(!d||!d[cD])return;var dd=d[cD];dP(dd);dS(dd);dH(dd);dV(dd);uS(dd)}

function dP(dd){var s=sc('cP'),x=s.x,W=s.w,H=s.h,P=dd.prices,T=dd.trades;if(!P.length)return;
var ox=60,oy=20,w=W-ox-20,h=H-oy-30,mn=1e9,mx=-1e9;
P.forEach(function(p){if(p.b1!=null)mn=Math.min(mn,p.b1);if(p.b2!=null)mn=Math.min(mn,p.b2);if(p.a1!=null)mx=Math.max(mx,p.a1);if(p.a2!=null)mx=Math.max(mx,p.a2)});
if(sT)T.forEach(function(t){mn=Math.min(mn,t.p);mx=Math.max(mx,t.p)});
var mg=(mx-mn)*.06;mn-=mg;mx+=mg;var mT=P[0].t,xT=P[P.length-1].t;
function sx(t){return ox+(t-mT)/(xT-mT)*w}function sy(p){return oy+h-(p-mn)/(mx-mn)*h}
x.strokeStyle='rgba(255,255,255,.04)';x.lineWidth=1;
for(var i=0;i<=6;i++){var y=oy+h*i/6;x.beginPath();x.moveTo(ox,y);x.lineTo(ox+w,y);x.stroke();x.fillStyle='#64748b';x.font='11px JetBrains Mono';x.textAlign='right';x.fillText((mx-(mx-mn)*i/6).toFixed(0),ox-8,y+4)}
for(var i=0;i<=8;i++){var xx=ox+w*i/8;x.beginPath();x.moveTo(xx,oy);x.lineTo(xx,oy+h);x.stroke();x.textAlign='center';x.fillText(((mT+(xT-mT)*i/8)/1000).toFixed(0)+'k',xx,oy+h+16)}
if(sB){x.fillStyle='rgba(59,130,246,.06)';x.beginPath();var st=false;
for(var i=0;i<P.length;i++){if(P[i].b1!=null){if(!st){x.moveTo(sx(P[i].t),sy(P[i].b1));st=true}else x.lineTo(sx(P[i].t),sy(P[i].b1))}}
for(var i=P.length-1;i>=0;i--){if(P[i].a1!=null)x.lineTo(sx(P[i].t),sy(P[i].a1))}x.closePath();x.fill();
x.strokeStyle='rgba(59,130,246,.5)';x.lineWidth=1;x.beginPath();st=false;for(var i=0;i<P.length;i++){if(P[i].b1!=null){if(!st){x.moveTo(sx(P[i].t),sy(P[i].b1));st=true}else x.lineTo(sx(P[i].t),sy(P[i].b1))}}x.stroke();
x.strokeStyle='rgba(239,68,68,.5)';x.beginPath();st=false;for(var i=0;i<P.length;i++){if(P[i].a1!=null){if(!st){x.moveTo(sx(P[i].t),sy(P[i].a1));st=true}else x.lineTo(sx(P[i].t),sy(P[i].a1))}}x.stroke()}
x.strokeStyle='rgba(226,232,240,.9)';x.lineWidth=1.5;x.beginPath();for(var i=0;i<P.length;i++){if(i===0)x.moveTo(sx(P[i].t),sy(P[i].m));else x.lineTo(sx(P[i].t),sy(P[i].m))}x.stroke();
if(sT){T.forEach(function(t){var px=sx(t.t),py=sy(t.p),r=Math.max(2.5,Math.min(t.q*1.2,7));x.beginPath();x.arc(px,py,r,0,Math.PI*2);x.fillStyle='rgba(245,158,11,.7)';x.fill();x.strokeStyle='rgba(245,158,11,.3)';x.lineWidth=1;x.stroke()})}
var cv=document.getElementById('cP');cv.onmousemove=function(e){var rc=cv.getBoundingClientRect(),mx2=e.clientX-rc.left,ts=mT+(mx2-ox)/w*(xT-mT),cl=null,md=1e9;P.forEach(function(p){var d=Math.abs(p.t-ts);if(d<md){md=d;cl=p}});if(cl){var tp=document.getElementById('tip');tp.style.display='block';tp.style.left=(e.clientX+16)+'px';tp.style.top=(e.clientY-10)+'px';tp.innerHTML='<div class="tt">t='+cl.t+'</div><div class="tr"><span>Mid</span><span class="tv">'+cl.m.toFixed(1)+'</span></div>'+(cl.b1!=null?'<div class="tr"><span>Bid</span><span class="tv" style="color:#3b82f6">'+cl.b1+' x'+(cl.bv1||'')+'</span></div>':'')+(cl.a1!=null?'<div class="tr"><span>Ask</span><span class="tv" style="color:#ef4444">'+cl.a1+' x'+(cl.av1||'')+'</span></div>':'')+(cl.b1&&cl.a1?'<div class="tr"><span>Spread</span><span class="tv" style="color:#10b981">'+(cl.a1-cl.b1)+'</span></div>':'')}};
cv.onmouseleave=function(){document.getElementById('tip').style.display='none'}}

function dS(dd){var s=sc('cS'),x=s.x,W=s.w,H=s.h,sp=[];dd.prices.forEach(function(p){if(p.b1!=null&&p.a1!=null)sp.push({t:p.t,s:p.a1-p.b1})});if(!sp.length)return;
var ox=50,oy=15,w=W-ox-15,h=H-oy-25,mn=1e9,mx=-1e9,sm=0;sp.forEach(function(s){mn=Math.min(mn,s.s);mx=Math.max(mx,s.s);sm+=s.s});var av=sm/sp.length,mg=Math.max(1,(mx-mn)*.15);mn-=mg;mx+=mg;var mT=sp[0].t,xT=sp[sp.length-1].t;
function sx(t){return ox+(t-mT)/(xT-mT)*w}function sy(v){return oy+h-(v-mn)/(mx-mn)*h}
x.strokeStyle='rgba(255,255,255,.04)';x.lineWidth=1;for(var i=0;i<=4;i++){var y=oy+h*i/4;x.beginPath();x.moveTo(ox,y);x.lineTo(ox+w,y);x.stroke()}
x.fillStyle='rgba(16,185,129,.08)';x.beginPath();x.moveTo(sx(sp[0].t),oy+h);sp.forEach(function(s){x.lineTo(sx(s.t),sy(s.s))});x.lineTo(sx(sp[sp.length-1].t),oy+h);x.closePath();x.fill();
x.strokeStyle='#10b981';x.lineWidth=1.5;x.beginPath();sp.forEach(function(s,i){if(i===0)x.moveTo(sx(s.t),sy(s.s));else x.lineTo(sx(s.t),sy(s.s))});x.stroke();
x.strokeStyle='rgba(245,158,11,.6)';x.lineWidth=1;x.setLineDash([4,4]);x.beginPath();x.moveTo(ox,sy(av));x.lineTo(ox+w,sy(av));x.stroke();x.setLineDash([]);x.fillStyle='#f59e0b';x.font='11px JetBrains Mono';x.textAlign='left';x.fillText(av.toFixed(1),ox+6,sy(av)-6)}

function dH(dd){var s=sc('cH'),x=s.x,W=s.w,H=s.h,T=dd.trades;if(!T.length)return;var ox=50,oy=15,w=W-ox-15,h=H-oy-25,mn=1e9,mx=-1e9;T.forEach(function(t){mn=Math.min(mn,t.p);mx=Math.max(mx,t.p)});if(mn===mx){mn-=5;mx+=5}
var bins=25,bw=(mx-mn)/bins,ht=new Array(bins).fill(0);T.forEach(function(t){var b=Math.min(bins-1,Math.floor((t.p-mn)/bw));ht[b]+=t.q});var mH=0;ht.forEach(function(h){mH=Math.max(mH,h)});var bW=w/bins;
for(var i=0;i<bins;i++){var bH=(ht[i]/mH)*h,px=ox+i*bW,g=x.createLinearGradient(0,oy+h-bH,0,oy+h);g.addColorStop(0,'rgba(245,158,11,.8)');g.addColorStop(1,'rgba(245,158,11,.2)');x.fillStyle=g;x.beginPath();x.roundRect(px+1,oy+h-bH,bW-2,bH,[3,3,0,0]);x.fill()}
x.fillStyle='#64748b';x.font='10px JetBrains Mono';x.textAlign='center';for(var i=0;i<=4;i++){var v=mn+(mx-mn)*i/4;x.fillText(v.toFixed(0),ox+w*i/4,oy+h+14)}}

function dV(dd){var s=sc('cV'),x=s.x,W=s.w,H=s.h,P=dd.prices;if(!P.length)return;var ox=50,oy=10,w=W-ox-15,h=H-oy-25,mT=P[0].t,xT=P[P.length-1].t,mV=0;P.forEach(function(p){if(p.bv1)mV=Math.max(mV,p.bv1);if(p.av1)mV=Math.max(mV,p.av1)});mV*=1.1;
function sx(t){return ox+(t-mT)/(xT-mT)*w}var bW=Math.max(1,w/P.length*.8),mY=oy+h/2;
x.strokeStyle='rgba(255,255,255,.04)';x.lineWidth=1;x.beginPath();x.moveTo(ox,mY);x.lineTo(ox+w,mY);x.stroke();
P.forEach(function(p){var px=sx(p.t);if(p.bv1){var bH=(p.bv1/mV)*(h/2);x.fillStyle='rgba(59,130,246,.4)';x.fillRect(px,mY-bH,bW,bH)}if(p.av1){var aH=(p.av1/mV)*(h/2);x.fillStyle='rgba(239,68,68,.4)';x.fillRect(px,mY,bW,aH)}});
x.fillStyle='#64748b';x.font='10px JetBrains Mono';x.textAlign='right';x.fillText('+'+Math.round(mV),ox-6,oy+10);x.fillText('-'+Math.round(mV),ox-6,oy+h-2);x.fillText('0',ox-6,mY+4)}

function uS(dd){var P=dd.prices,T=dd.trades,sm=0,mn=1e9,mx=-1e9;P.forEach(function(p){sm+=p.m;mn=Math.min(mn,p.m);mx=Math.max(mx,p.m)});var av=sm/P.length,ss=0,sc2=0;P.forEach(function(p){if(p.b1!=null&&p.a1!=null){ss+=p.a1-p.b1;sc2++}});var as=sc2>0?ss/sc2:0,tv=0;T.forEach(function(t){tv+=t.q});
document.getElementById('sbar').innerHTML='<div class="st"><div class="v">'+av.toFixed(1)+'</div><div class="l">Avg Mid</div></div><div class="st"><div class="v">'+as.toFixed(1)+'</div><div class="l">Avg Spread</div></div><div class="st"><div class="v">'+T.length+'</div><div class="l">Trades</div></div><div class="st"><div class="v">'+tv+'</div><div class="l">Volume</div></div><div class="st"><div class="v">'+(mx-mn).toFixed(1)+'</div><div class="l">Price Range</div></div><div class="st"><div class="v">'+P.length+'</div><div class="l">Ticks</div></div>';
document.getElementById('info').textContent=cP+' / Day '+cD+' / '+P.length+' ticks / '+T.length+' trades'}
window.addEventListener('resize',draw);draw();
""")
        f.write('</script></body></html>')
    print("Dashboard saved to: " + out)
    print("Open in your browser.")

if __name__=="__main__":
    if len(sys.argv)<3 or len(sys.argv)%2!=1:
        print("Usage:\n  python visualizer.py <prices.csv> <trades.csv>\n  python visualizer.py <p1.csv> <t1.csv> <p2.csv> <t2.csv>")
        sys.exit(1)
    ap,at = [],[]
    for i in range(1,len(sys.argv),2):
        ap.extend(load_prices(sys.argv[i])); at.extend(load_trades(sys.argv[i+1]))
    generate_html(ap,at)