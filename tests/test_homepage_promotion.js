const {test} = require('node:test');
const {strict: assert} = require('node:assert');
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('reviewed exclusion prevents browser promotion in a lead or card', async () => {
 const held = '2115632f3db1', clean = '001f7a5e9133', second = '35df0e9dee15';
 const ids = [held, clean, second], generated_at = new Date().toISOString();
 const stories = ids.map((id, i) => ({id, title: 'Raw source', importance_score: (4-i)*100, source_family_count: 2}));
 const index = Object.fromEntries(ids.map(id => [id, {title: 'Story '+id, status: 'developing',
  developments: [{link:'https://example.test/'+id, label:'Development', date:generated_at}]}]));
 const el = () => ({innerHTML:'', querySelector:()=>null});
 const lead = el(), grid = el();
 const payload = {storylines:{storylines:stories, generated_at}, news:{}, published_timelines:{ids, generated_at}};
 const ctx = {
  document:{addEventListener(){}, querySelectorAll:()=>[], querySelector:()=>null,
   getElementById:id=>({lead, grid, 'homepage-exclusions':{textContent:JSON.stringify([held])}})[id]},
  window:{RallyPointTimelineState:{homepageIndex:async()=>index,isFollowed:()=>false,readState:()=>null},
   setInterval(){}, matchMedia:()=>({matches:true})},
  localStorage:{}, sessionStorage:{getItem:()=>null},
  fetch: async url => {
   const key=url.match(/data\/([a-z_]+)\.json/)?.[1];
   return {ok: key in payload,json:async()=>payload[key]};
  },
 };
 await vm.runInNewContext(readFileSync(path.join(__dirname,'../assets/homepage-v2.js'),'utf8'),ctx);
 assert.match(lead.innerHTML, /\/stories\/001f7a5e9133\//);
 assert.match(grid.innerHTML, /\/stories\/35df0e9dee15\//);
 assert.doesNotMatch(lead.innerHTML+grid.innerHTML, /2115632f3db1/);
});
