"""The project page, docs/index.html (served at https://tugsuz.github.io/headline-ab-tests/).

Run from the repository folder:   python3 docs/build_page.py

Every number on the page is read from results/ (summary.json, ship_rule.json, monitoring.json, weekly.csv, and the two
peeking files that moving_figures.py writes). The drawing code is in docs/lib.js and the styles are in docs/style.css.
"""
import json
import math

import pandas as pd

S = json.load(open("results/summary.json"))
R = json.load(open("results/ship_rule.json"))
M = json.load(open("results/monitoring.json"))
w = pd.read_csv("results/weekly.csv")
curve = pd.read_csv("results/peeking_curve.csv")
paths = pd.read_csv("results/peeking_paths.csv")
bound = S["peeking"]["boundary_for_10_looks"]
data = json.dumps({"z": paths.drop(columns="test").round(2).values.tolist(), "naive": [round(v, 4) for v in curve["stopped_at_1.96"]],
                   "fixed": [round(v, 4) for v in curve["stopped_at_boundary"]], "n": [int(v) for v in curve["visitors_per_arm"]], "bound": round(bound, 2),
                   "week": list(w["week"]), "fail": [round(v, 4) for v in w["srm_fail_share"]], "alarm": [int(v) for v in w["srm_alarm"]],
                   "bad": [int(v) for v in w["reported_faulty"]], "tests": [int(v) for v in w["tests"]]}, separators=(",", ":"))
pct = lambda v, d=0: f"{100 * v:.{d}f}%"
cal = "".join(f"<tr><td>{c['bin'].replace('(0.499', '0.5').replace('(', '').replace(']', '').replace(', ', ' to ')}</td><td class='n'>{pct(c['share'])}</td>"
              f"<td class='n'>{pct(c['predicted'])}</td><td class='n'>{pct(c['observed'])}</td></tr>" for c in R["holdout"]["calibration"])
GH = "https://github.com/tugsuz/headline-ab-tests"
js = r'''
const D=JSON.parse(document.getElementById("data").textContent),L=D.naive.length,pc=v=>Math.round(100*v)+"%";
(function(){
  const host=document.getElementById("c1"),A=document.getElementById("c1a"),B=document.getElementById("c1b"),head=document.getElementById("c1h");
  const a=frame(A,{w:520,h:320,x:[.8,L+.2],y:[-3.6,3.6],yt:[-3,-2,-1,0,1,2,3],xt:[...Array(L).keys()].map(i=>i+1),xl:"look",yl:"z statistic",label:"z statistic of 60 A/A tests at each look"});
  [1,-1].forEach(s=>el("line",{class:"thr",x1:a.m.l,x2:a.W-a.m.r,y1:a.y(s*1.96),y2:a.y(s*1.96)},a.svg));
  el("text",{class:"note","text-anchor":"end",x:a.W-a.m.r,y:a.y(1.96)-5},a.svg).textContent="p < 0.05";
  const first=D.z.map(r=>{const i=r.findIndex(v=>Math.abs(v)>1.959964);return i<0?L:i});
  const ps=D.z.map(()=>el("path",{class:"zp"},a.svg)),ms=D.z.map((r,i)=>{const c=el("circle",{r:4,class:"stop"},a.svg);el("title",{},c);return c});
  const b=frame(B,{w:360,h:320,x:[.4,L+.6],y:[0,.235],yt:[0,.05,.1,.15,.2],yf:pc,xt:[...Array(L).keys()].map(i=>i+1),xl:"look",label:"Share of 20,000 A/A tests stopped by each look"});
  el("line",{class:"ref",x1:b.m.l,x2:b.W-b.m.r,y1:b.y(.05),y2:b.y(.05)},b.svg);
  const bw=(b.x(2)-b.x(1))*.62,bars=D.naive.map((v,i)=>{const r=el("rect",{class:"bar",x:b.x(i+1)-bw/2,width:bw,rx:3},b.svg);el("title",{},r).textContent=`Look ${i+1}, ${D.n[i].toLocaleString()} visitors per arm: ${(100*v).toFixed(1)}% stopped at p < 0.05, ${(100*D.fixed[i]).toFixed(1)}% at |z| > ${D.bound}`;return r});
  const fl=el("path",{class:"main"},b.svg),fd=dots(b.svg,L,"dot"),bl=el("text",{class:"lab","text-anchor":"middle"},b.svg);
  const SUB=6;
  player(host,L*SUB-SUB+1,f=>{const t=1+f/SUB,k=Math.floor(t+1e-9);let stopped=0;
    D.z.forEach((r,i)=>{const stop=Math.min(first[i]+1,L),u=Math.min(t,stop),kk=Math.floor(u+1e-9);let d="";
      for(let j=0;j<kk;j++)d+=(j?"L":"M")+a.x(j+1).toFixed(1)+","+a.y(r[j]).toFixed(1);
      if(u>kk&&kk<L)d+="L"+a.x(u).toFixed(1)+","+a.y(r[kk-1]+(u-kk)*(r[kk]-r[kk-1])).toFixed(1);
      const cr=first[i]<L&&t>=first[i]+1;ps[i].setAttribute("d",d);ps[i].setAttribute("class",cr?"zp hit":"zp");
      if(cr){stopped++;ms[i].style.display="";ms[i].setAttribute("cx",a.x(first[i]+1));ms[i].setAttribute("cy",a.y(Math.max(-3.5,Math.min(3.5,r[first[i]]))));ms[i].firstChild.textContent=`Stopped at look ${first[i]+1}, z = ${r[first[i]].toFixed(2)}`}else ms[i].style.display="none"});
    bars.forEach((r,j)=>{const v=j<k?D.naive[j]:0;r.setAttribute("y",b.y(v));r.setAttribute("height",b.y(0)-b.y(v))});
    fl.setAttribute("d",path([...Array(k).keys()].map(i=>i+1),D.fixed.slice(0,k),b.x,b.y));
    fd.forEach((c,j)=>{c.style.display=j<k?"":"none";c.setAttribute("cx",b.x(j+1));c.setAttribute("cy",b.y(D.fixed[j]));c.firstChild.textContent=`Look ${j+1}: ${(100*D.fixed[j]).toFixed(1)}% stopped at |z| > ${D.bound}`});
    bl.setAttribute("x",b.x(k));bl.setAttribute("y",b.y(D.naive[k-1])-6);bl.textContent=pc(D.naive[k-1]);
    head.textContent=`After look ${k}: ${stopped} of the 60 tests shown have stopped. Each stop is a mistake.`;
    return "look "+k+" of "+L+", "+D.n[k-1].toLocaleString()+" visitors per arm"},{fps:9,aria:"look",start:L*SUB-SUB});
})();
(function(){
  const host=document.getElementById("c2"),A=document.getElementById("c2a"),head=document.getElementById("c2h"),N=D.week.length;
  const yr=i=>D.week[i].slice(0,7);const xt=[];D.week.forEach((s,i)=>{if(i&&s.slice(5,7)!==D.week[i-1].slice(5,7)&&["01","04","07","10"].includes(s.slice(5,7)))xt.push({v:i,t:s.slice(0,7)})});
  const a=frame(A,{w:880,h:300,x:[-1,N],y:[0,1.02],yt:[0,.2,.4,.6,.8,1],yf:pc,xt:xt,yl:"share of tests that fail",label:"Share of tests failing the sample ratio check, by week"});
  const b0=D.bad.indexOf(1),b1=D.bad.lastIndexOf(1);
  el("rect",{class:"shade",x:a.x(b0-.5),y:a.m.t,width:a.x(b1+.5)-a.x(b0-.5),height:a.H-a.m.b-a.m.t},a.svg);
  el("text",{class:"note",x:a.x(b0)+4,y:a.m.t+14},a.svg).textContent="period the archive's authors report as faulty";
  const bw=(a.x(1)-a.x(0))*.78,bars=D.fail.map((v,i)=>{const r=el("rect",{class:D.alarm[i]?"bar":"bar off",x:a.x(i)-bw/2,width:bw,rx:1.5},a.svg);
    el("title",{},r).textContent=`Week of ${D.week[i]}: ${D.tests[i]} tests, ${(100*v).toFixed(0)}% fail the sample ratio check`+(D.alarm[i]?", alarm":"");return r});
  player(host,N,f=>{let ab=0,ao=0,nb=0,no=0;bars.forEach((r,j)=>{const v=j<=f?D.fail[j]:0;r.setAttribute("y",a.y(v));r.setAttribute("height",a.y(0)-a.y(v));
      if(j<=f){if(D.bad[j]){nb++;ab+=D.alarm[j]}else{no++;ao+=D.alarm[j]}}});
    head.textContent=`Alarms so far: ${ab} in ${nb} faulty weeks, ${ao} in ${no} other weeks.`;return "week of "+D.week[f]},{fps:14,aria:"week",start:N-1});
})();
'''
html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>What 22,741 headline A/B tests say about running A/B tests</title>
<meta name="description" content="Sample ratio checks, power, peeking, the winner's curse and a shipping rule, on the public Upworthy archive of A/B tests.">
<link rel="stylesheet" href="style.css">
<style>:root{{--alarm:#c44e52;--shade:#f0f0f0}}@media (prefers-color-scheme:dark){{:root{{--alarm:#e06a6e;--shade:#232323}}}}
.thr{{stroke:var(--alarm);stroke-width:1.3;stroke-dasharray:5 4}}.zp{{fill:none;stroke:var(--med);stroke-width:1;opacity:.65}}.zp.hit{{stroke:var(--alarm);stroke-width:1.4;opacity:1}}
.stop{{fill:var(--alarm);stroke:var(--surface);stroke-width:1.5}}.bar{{fill:var(--alarm)}}.bar.off{{fill:var(--med)}}.ref{{stroke:var(--ink2);stroke-width:1;stroke-dasharray:3 3}}.shade{{fill:var(--shade)}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:14px 0}}.tile{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 14px}}.tile b{{display:block;font-size:30px;line-height:1.15}}.tile span{{font-size:13.5px;color:var(--ink2)}}</style></head><body><main>
<p class="by">Mehmet Tugsuz · Upworthy Research Archive, 2013 to 2015</p>
<h1>What 22,741 headline A/B tests say about running A/B tests</h1>
<p class="lede">Upworthy ran a randomized test for every article it published. The results are public. This project uses them to answer what a team must know before it can trust its own experiments.</p>
<div class="links"><a href="{GH}">Code and full results</a><a href="{GH}#recommendations">Recommendations</a></div>
<div class="tiles">
<div class="tile"><b>{pct(S["sample_ratio_mismatch"]["share_of_tests_with_alarm"], 1)}</b><span>of tests had a broken traffic split</span></div>
<div class="tile"><b>{pct(S["power"]["mde_relative"])}</b><span>lift needed before a typical test can see it</span></div>
<div class="tile"><b>{pct(S["peeking"]["false_positive_rate"][3])}</b><span>false positives when a test is checked 10 times</span></div>
<div class="tile"><b>{pct(S["winners_curse"]["share_of_lift_that_survives"])}</b><span>of a winner's measured lead survives on new traffic</span></div>
</div>

<h2>1. Checking early is expensive</h2>
<div class="card" id="c1">
<h3>A test with no true difference, checked 10 times</h3>
<p class="sub">Simulated A/A tests at the archive's traffic and click rate: {S["power"]["viewers_per_arm"]:,} visitors per arm and a click rate of {pct(S["power"]["click_rate"], 1)}. Left: 60 of the tests. A line stops at its first p &lt; 0.05. Right: all 20,000 tests.</p>
<p class="head" id="c1h"></p>
<div class="two even"><div><p class="ct">z statistic of each test</p><div id="c1a"></div></div><div><p class="ct">Stopped so far</p><div id="c1b"></div></div></div>
<div class="legend"><span><i style="background:var(--alarm)"></i>stopped at the first p &lt; 0.05</span><span><i></i>stopped only at |z| &gt; {bound:.2f}</span><span><i class="m"></i>still running</span><span><i class="r"></i>5%, the rate that was promised</span></div>
</div>
<p>Stopping at the first significant result over 10 looks gives a false positive in {pct(S["peeking"]["false_positive_rate"][3])} of tests, not 5. With 20 looks it is {pct(S["peeking"]["false_positive_rate"][4])}. A threshold of |z| &gt; {bound:.2f} at every look brings the rate back to {pct(S["peeking"]["false_positive_rate_with_boundary"])}. The rule for a team: fix the number of looks before the test starts.</p>

<h2>2. A weekly alarm for broken tests</h2>
<div class="card" id="c2">
<h3>The sample ratio alarm, week by week</h3>
<p class="sub">Each bar is one week: the share of that week's tests whose arms did not get equal traffic. A week raises the alarm when more than 5 percent of its tests, and at least 3 tests, fail. The thresholds were set on a separate file.</p>
<p class="head" id="c2h"></p>
<div id="c2a"></div>
<div class="legend"><span><i style="background:var(--alarm)"></i>week with an alarm</span><span><i class="m"></i>week without</span><span><i class="b" style="background:var(--shade);border:1px solid var(--border)"></i>reported as faulty by the archive's authors</span></div>
</div>
<p>The alarm fires in all {M["srm_alarm_in_faulty_weeks"]} weeks of the period the archive's authors later reported as faulty, and in {M["srm_alarm_in_other_weeks"]} of the other {M["other_weeks"]} weeks. It is two SQL queries with window functions, run in DuckDB. In the faulty weeks the click rate was {pct(M["ctr_in_faulty_weeks"], 1)} against {pct(M["ctr_in_other_weeks"], 1)} in the others, so a team watching only the click rate would have seen a jump and no cause. The broken split turns out not to be that cause: tests with a sound split show the same jump. The <a href="https://github.com/tugsuz/headline-ab-tests#metric-anomaly-root-cause">root cause check</a> is in the repository.</p>

<h2>3. How much of a winner's lead is real?</h2>
<p>Each test is split at random into two halves. A shipping rule built on empirical Bayes shrinkage sees one half and predicts the winner's lead on the other.</p>
<div class="tiles">
<div class="tile"><b>{pct(math.expm1(R["holdout"]["naive_lead"]))}</b><span>measured lead of the winner on the first half (mean)</span></div>
<div class="tile"><b>{pct(math.expm1(R["holdout"]["shrunk_lead"]))}</b><span>lead the rule predicts</span></div>
<div class="tile"><b>{pct(math.expm1(R["holdout"]["holdout_lead"]))}</b><span>lead on the held-out half</span></div>
<div class="tile"><b>{pct(R["rule"]["share_with_clear_winner"])}</b><span>of tests have a clear winner at a 95% chance</span></div>
</div>
<table><tr><th>Predicted chance that the winner stays ahead</th><th class="n">Share of tests</th><th class="n">Predicted</th><th class="n">Observed</th></tr>{cal}</table>
<p class="sub">The rule is right on average but pulls the largest leads down too far: a regression of the held-out lead on the predicted lead has a slope of {R["holdout"]["slope_holdout_on_shrunk"]:.2f}, where 1 would be exact.</p>

<h2>What I would change</h2>
<ul>
<li>Run a sample ratio check on every test and a weekly alarm on the failure rate.</li>
<li>Test two headlines, not four, unless a large difference is expected. The same traffic in two arms detects a 46 percent lift, not 66.</li>
<li>Do not use single tests to learn about small effects. A 10 percent lift needs {S["power"]["viewers_per_arm_for_10pct_lift"]:,} visitors per arm.</li>
<li>Fix the number of looks before the test starts.</li>
<li>Ship the winner, but plan on less than half of its measured lead.</li>
</ul>
<p>The <a href="{GH}">repository</a> has the statistics as a small tested Python package, the SQL, a model that predicts the winner from the headline text, and every number on this page as a file in <code>results/</code>.</p>
<p class="foot">Data: Matias, Munger, Aubin Le Quere and Ebersole (2021), The Upworthy Research Archive, Scientific Data 8, 195. The numbers come from the confirmatory file: {S["overview"]["tests"]:,} tests and {S["overview"]["viewers"] / 1e6:.0f} million visitors. Contact: <a href="mailto:mehmettugsuz@gmail.com">mehmettugsuz@gmail.com</a></p>
</main>
<script type="application/json" id="data">{data}</script>
<script src="lib.js"></script>
<script>{js}</script>
</body></html>'''
with open("docs/index.html", "w") as fh:
    fh.write(html)
print("wrote docs/index.html")
