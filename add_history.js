// Add the current central projection to the timeline (build/data/history.json) once it has been published.
// Run from the project root, after update_central.py:   node build/add_history.js 2027-01-03 [x post id] [--dry]
const fs=require('fs'),path=require('path');
const D=p=>path.join(__dirname,'data',p), J=p=>JSON.parse(fs.readFileSync(D(p),'utf8'));
const a=process.argv.slice(2), dry=a.includes('--dry'), [date,post]=a.filter(x=>x!=='--dry');
if(!/^\d{4}-\d\d-\d\d$/.test(date||'')){ console.error('usage: node build/add_history.js YYYY-MM-DD [post id] [--dry]'); process.exit(1); }
const {runNowcast}=require('./nowcast.js'), H=J('history.json'), seats=J('seats.json'), c=J('central.json'), ni=J('fixed_seats.json');
const r1=x=>Math.round((x||0)*1000)/1000;   // the page's sliders work to 0.1 of a point
const gb={}; ['LAB','CON','RFM','LDM','GRN','RES'].forEach(p=>gb[p]=r1(c.gb[p]));
const res=runNowcast({gb,snpScotland:r1(c.scotland.SNP),plcWales:r1(c.wales.PLC)},{seats,config_data:J('config_data.json')}).individualSeatResults;
const by={}, base={}; res.forEach(r=>by[r.code]=r); seats.forEach(s=>base[s.code]=s);
const win=r=>r.winner==='MIN'&&r.minType==='WPB'?'WPB':r.winner, b36=n=>{ n=Math.min(1295,Math.round(1000*(n||0))); return Math.floor(n/36).toString(36)+(n%36).toString(36); };
const v={}; let T=0; H.codes.forEach(k=>{ const w=base[k].electorate*base[k].turnout; T+=w; H.parties.forEach(p=>v[p]=(v[p]||0)+w*(by[k].shares[p]||0)); });
H.parties.forEach(p=>{ v[p]=Math.round(1000*v[p]/T)/10; }); delete v.MIN; delete v.WPB;
const row=H.nicodes.map(k=>ni.find(s=>s.code===k).winner); let n=H.ni.findIndex(r=>r.join()===row.join()); if(n<0) n=H.ni.push(row)-1;
const e={d:date,v,w:H.codes.map(k=>H.winners.indexOf(win(by[k])).toString(36)).join(''),n,s:H.codes.map(k=>H.parties.map(p=>b36(by[k].shares[p])).join('')).join('')}; if(post) e.p=post;
if(e.w.length!==H.codes.length||/-/.test(e.w)) throw new Error('a seat has an unknown winner');
const t={}; [...e.w].forEach(x=>{ const p=H.winners[parseInt(x,36)]; t[p]=(t[p]||0)+1; });
console.log(date,Object.entries(t).sort((x,y)=>y[1]-x[1]).map(x=>x.join(' ')).join(', ')); console.log('Check these totals against the post.');
H.snaps=H.snaps.filter(s=>s.d!==date).concat(e).sort((x,y)=>x.d<y.d?-1:1);
if(!dry){ fs.writeFileSync(D('history.json'),JSON.stringify(H)); console.log('Added. Now run: node build/build_standalone.js'); }
