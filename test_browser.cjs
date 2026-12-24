// Exercise the actual reader with the working publication files before a daily run.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const origin='https://push-dose-evidence.com/';
async function boot(change=()=>{}){
 const live=read('reports.json'),report=live.reports[0];
 change(report);
 const node={textContent:'',addEventListener(){},querySelector(){return this},insertAdjacentHTML(){},innerHTML:''};
 const document={body:{insertAdjacentHTML(){throw Error('Reader startup failed')}},currentScript:{src:origin+'reader.js'},
 head:{append(l){l.onload?.()}},addEventListener(){},querySelector:()=>node,querySelectorAll:()=>[],createElement:()=>({})};
 const sandbox={document,window:{},location:new URL(origin),URL,URLSearchParams,Intl,console,
 fetch:async url=>({ok:true,json:async()=>url.endsWith('/reports.json')?live:read(new URL(url).pathname.slice(1))})};
 await vm.runInNewContext(fs.readFileSync('reader.js','utf8'),sandbox,{filename:'reader.js',timeout:10000});
 assert.match(document.body.innerHTML,/id="screen"/);
 assert.ok(!document.body.innerHTML.includes('static-preview'));
 for(const a of report.articles)assert.ok(node.innerHTML.includes('pmid='+a.pmid));
 return node.innerHTML;
}
(async()=>{
 const html=await boot();
 assert.match(html,/<h1>/);
 const empty=await boot(r=>Object.assign(r,{articles:[],secondary_articles:[],search_status:'Search completed',failed_topics:[],capped_searches:[],searches_attempted:1,searches_succeeded:1,date:'2099-01-01'}));
 assert.match(empty,/No eligible studies identified/);
 const partial=await boot(r=>Object.assign(r,{articles:[],secondary_articles:[],failed_topics:['test'],date:'2099-01-01'}));
 assert.match(partial,/Search incomplete/);
 for(const [field,expected] of [['pdf_url','Source PDF'],['full_text_url','Full text']]){
  const links=await boot(r=>r.articles=[{pmid:'12345',title:'Test',[field]:'https://example.org/source'}]);
  assert.ok(links.includes('https://example.org/source')&&links.includes(expected));
 }
 const entry=Object.entries(read('data/pdf_manifest.json').articles).find(([,v])=>v.status==='stored');
 if(entry)assert.ok((await boot(r=>r.articles=[{pmid:entry[0],title:'Test'}])).includes('pdfs/files/'+entry[0]+'.pdf'));
 console.log('Reader boot, issue links, coverage states and full texts passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
