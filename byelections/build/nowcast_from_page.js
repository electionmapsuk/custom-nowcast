// Runs the engine inside the published Nowcast page on that page's own central figures and prints the constituency shares.
const fs=require('fs'),vm=require('vm'),h=fs.readFileSync(process.argv[2],'utf8');
const get=re=>{const m=h.match(re);if(!m)throw new Error('Nowcast page layout has changed: '+re);return m[1];};
const w={},c={window:w,self:w,console:{log(){},warn(){},error(){}}};vm.createContext(c);
vm.runInContext(get(/<script>(window\.__NOWCAST_DATA__=[\s\S]*?)<\/script>/),c);vm.runInContext(get(/<script id="nowcast-engine-src">([\s\S]*?)<\/script>/),c);
const D=w.__NOWCAST_DATA__,z=D.central,P=['LAB','CON','RFM','LDM','GRN','RES','SNP','PLC'],seats={};
w.NowcastEngine.runNowcast({gb:z.gb,snpScotland:z.scotland.SNP,plcWales:z.wales.PLC},{seats:D.seats,config_data:D.config_data}).individualSeatResults.forEach(r=>{
  const s=r.shares,v=P.map(p=>s[p]||0);v.push((s.MIN||0)+(s.WPB||0)+(s.OTH||0));seats[r.code]=[r.seatName,r.winner==='MIN'||r.winner==='WPB'?'IND':r.winner,v.map(x=>+(100*x).toFixed(2))];});
process.stdout.write(JSON.stringify({gb:z.gb,seats}));
