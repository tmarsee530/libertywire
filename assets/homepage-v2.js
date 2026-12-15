/* Rally Point News — Top Stories + compact, curated topical Wire. */
(async()=>{
 const updateDateline=generatedAt=>{const now=new Date(),today=document.getElementById('today'),updated=document.getElementById('updated');if(today)today.textContent=now.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'});if(updated&&generatedAt){const d=new Date(generatedAt);if(!Number.isNaN(d.getTime()))updated.textContent=d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})}};updateDateline();
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const age=d=>{if(!d)return'';const m=Math.max(0,Math.floor((Date.now()-new Date(d).getTime())/60000));return m<60?`${m}m ago`:m<1440?`${Math.floor(m/60)}h ago`:`${Math.floor(m/1440)}d ago`};
 const track=(name,params={})=>{try{if(typeof window.gtag==='function')window.gtag('event',name,params)}catch(e){}};
 let timelineStateIndex={};
 const LIVE_UPDATED_KEY='rp-live-updated-timelines';
 const readLiveUpdated=()=>{try{const raw=JSON.parse(sessionStorage.getItem(LIVE_UPDATED_KEY)||'[]');return new Set(Array.isArray(raw)?raw.map(String):[])}catch(e){return new Set()}};
 const writeLiveUpdated=ids=>{try{sessionStorage.setItem(LIVE_UPDATED_KEY,JSON.stringify([...new Set((ids||[]).map(String))]))}catch(e){}};
 const liveUpdatedIds=readLiveUpdated();
 const newSince=story=>{const api=window.RallyPointTimelineState,id=story&&String(story.id),entry=timelineStateIndex[id];if(!api||!entry)return 0;const state=api.readState(localStorage,id);return state?api.unseenIds(entry.update_ids||[],state).length:0};
 const isLiveUpdated=story=>Boolean(story&&liveUpdatedIds.has(String(story.id)));
 const STOP=new Set('the a an and or but for from with into over after amid says said report reports live update updates latest breaking exclusive video photo photos this that these those new news'.split(' '));
 const STATE=new Set('approves approved blocks blocked orders ordered resigns resigned dies died killed arrests arrested indicts indicted charges charged wins won loses lost launches launched strikes struck evacuates evacuated confirms confirmed withdraws withdrew suspends suspended rejects rejected passes passed fails failed overturns overturned delays delayed cancels canceled cancelled announces announced'.split(' '));
 const words=s=>new Set((String(s||'').toLowerCase().match(/[a-z0-9']+/g)||[]).filter(w=>w.length>3&&!STOP.has(w)));
 const topicSlug=coverage=>{if(!coverage||coverage.length<2)return'';const titles=coverage.map(x=>String(x.title||'').toLowerCase()),counts=new Map();for(const title of titles){for(const w of words(title))counts.set(w,(counts.get(w)||0)+1)}const need=Math.max(2,Math.ceil(titles.length*.4)),shared=[...counts].filter(([,n])=>n>=need).sort((a,b)=>b[1]-a[1]||b[0].length-a[0].length).map(([w])=>w);if(!shared.length)return'';const original=String(coverage[0].title||'').match(/[A-Za-z0-9']+/g)||[],picked=[];for(const w of original){if(shared.includes(w.toLowerCase())&&!picked.some(x=>x.toLowerCase()===w.toLowerCase()))picked.push(w);if(picked.length===3)break}return picked.join(' ').slice(0,38)};
 const distinctCoverage=(coverage,max=8)=>{if(!coverage?.length)return[];const kept=[coverage[0]],seen=words(coverage[0].title),pool=coverage.slice(1);while(pool.length&&kept.length<max){let best=-1,bestScore=-1,bestNovel=[];for(let i=0;i<pool.length;i++){const t=words(pool[i].title);if(!t.size)continue;const novel=[...t].filter(w=>!seen.has(w)),overlap=[...t].filter(w=>seen.has(w)).length/Math.max(1,t.size);if(novel.length<2&&overlap>=.62)continue;const freshness=Math.max(0,1-Math.max(0,Date.now()-new Date(pool[i].date||0).getTime())/(12*3600000));const score=novel.length*2+(1-overlap)*2+freshness;if(score>bestScore){best=i;bestScore=score;bestNovel=novel}}if(best<0)break;const picked=pool.splice(best,1)[0];kept.push(picked);bestNovel.forEach(w=>seen.add(w))}return kept};
 const newInfoLabels=coverage=>{if(!coverage?.length)return[];const seen=new Set(words(coverage[0].title)),out=[{...coverage[0],displayTitle:String(coverage[0].title||'')}];for(const item of coverage.slice(1)){const title=String(item.title||''),all=words(title),novel=[...all].filter(w=>!seen.has(w)),decisive=novel.some(w=>STATE.has(w)||/\d/.test(w));if(novel.length<2&&!decisive)continue;const clauses=title.split(/\s*(?:[|;]|\s[—–]\s|:\s+)\s*/).map(x=>x.trim()).filter(Boolean);let best='';let bestScore=-1;for(const clause of clauses){const cw=words(clause),fresh=[...cw].filter(w=>!seen.has(w)).length,repeated=[...cw].filter(w=>seen.has(w)).length,count=(clause.match(/[A-Za-z0-9']+/g)||[]).length;const decisiveClause=[...cw].some(w=>!seen.has(w)&&(STATE.has(w)||/\d/.test(w)));if((fresh<2&&!decisiveClause)||count<4)continue;const score=fresh*3-repeated*.8+(count>=5?1:0);if(score>bestScore){best=clause;bestScore=score}}const display=best||title;out.push({...item,displayTitle:display});for(const w of words(display))seen.add(w)}return out};
 const materialDevelopments=(story,max=8)=>{const entry=story&&timelineStateIndex[String(story.id)],developments=entry&&entry.developments;if(Array.isArray(developments))return developments.filter(x=>x&&x.link).slice(0,max).map(x=>({...x,title:String(x.source_title||x.label||''),displayTitle:String(x.label||x.source_title||'')}));return newInfoLabels(distinctCoverage((story&&story.coverage||[]).filter(x=>x.link),max))};
 const canonicalTitle=story=>timelineStateIndex[String(story.id)]?.title||story.title;
 const canonicalStatus=story=>timelineStateIndex[String(story.id)]?.status||story.status;
 document.addEventListener('click',e=>{const a=e.target.closest('a');if(a)track('headline_click',{link_url:a.href||'',link_text:(a.textContent||'').trim().slice(0,100)})});
 document.querySelectorAll('.ai-newsroom-home,.latest-brief,.method-note,.newsroom-strip,.newsletter-card,.ad-slot').forEach(x=>x.remove());
 const section=document.querySelector('.section-label span');if(section)section.textContent='Live Timelines';const sectionLabel=document.querySelector('.section-label');if(sectionLabel){const small=sectionLabel.querySelector('small');if(small)small.textContent='Follow what changes, not every article'}
 try{
  const [sr,nr,mr]=await Promise.all([fetch(`data/storylines.json?t=${Date.now()}`,{cache:'no-store'}),fetch(`data/news.json?t=${Date.now()}`,{cache:'no-store'}),fetch(`data/published_timelines.json?t=${Date.now()}`,{cache:'no-store'})]);if(!sr.ok||!nr.ok||!mr.ok)throw 0;const d=await sr.json(),news=await nr.json(),manifest=await mr.json(),publishedIds=new Set(manifest.ids||[]),generated=new Date(d.generated_at||0);if(!d.storylines?.length||Date.now()-generated.getTime()>180*60000)throw 0;timelineStateIndex=window.RallyPointTimelineState?await window.RallyPointTimelineState.homepageIndex():{};if(!Object.keys(timelineStateIndex).length)throw 0;updateDateline(d.generated_at);
  const watchForUpdates=(stamp,currentCount)=>{let noticed=false;window.setInterval(async()=>{try{const response=await fetch(`data/published_timelines.json?t=${Date.now()}`,{cache:'no-store'});if(!response.ok)return;const next=await response.json();if(noticed||!next.generated_at||next.generated_at===stamp)return;noticed=true;let changedIds=[];try{const stateResponse=await fetch(`data/timeline_state_index.json?t=${Date.now()}`,{cache:'no-store'});if(stateResponse.ok){const nextIndex=(await stateResponse.json()).timelines||{};const before=timelineStateIndex||{};for(const [id,entry] of Object.entries(nextIndex)){const oldIds=(before[id]&&before[id].update_ids)||[],newIds=(entry&&entry.update_ids)||[];if(!before[id]||newIds.some(x=>!oldIds.includes(x)))changedIds.push(id)}}}catch(e){}const delta=Math.max(0,Number(next.count||0)-Number(currentCount||0)),notice=document.createElement('aside');notice.className='live-update-notice';notice.setAttribute('role','status');notice.setAttribute('aria-live','polite');notice.innerHTML='<div><strong>Rally Point just updated</strong><span>'+(delta?(delta+' new timeline'+(delta===1?'':'s')+' plus fresh developments'):'New developments are ready')+'</span></div><button type="button">Show updates</button>';notice.querySelector('button').addEventListener('click',()=>{writeLiveUpdated(changedIds);try{sessionStorage.setItem('rp-show-live-updates','1')}catch(e){}track('live_update_refresh',{timeline_delta:delta,changed_timeline_count:changedIds.length});location.reload()});document.body.append(notice)}catch(e){}},60000)};
  watchForUpdates(manifest.generated_at,manifest.count||publishedIds.size);
  const imageByLink=new Map((news.stories||[]).map(x=>[x.link,x.image])),ranked=[...d.storylines].sort((a,b)=>Number(b.importance_score||0)-Number(a.importance_score||0)),multi=ranked.filter(x=>x.homepage_eligible!==false&&Number(x.source_family_count||x.source_count||0)>=2);if(!multi.length)return;
  const exclusionNode=document.getElementById('homepage-exclusions');
  const excluded=new Set(exclusionNode?JSON.parse(exclusionNode.textContent):[]);
  const timelineReady=x=>Boolean(x?.id&&!excluded.has(String(x.id))&&publishedIds.has(String(x.id))&&timelineStateIndex[String(x.id)]);
  const storyCta=(story,items,fallback)=>{if(!timelineReady(story))return'';const api=window.RallyPointTimelineState,n=newSince(story,items),followed=Boolean(api&&api.isFollowed(localStorage,String(story.id))),label=n?(n+' new development'+(n===1?'':'s')+' →'):(followed?'Following · '+fallback:fallback);return `<a class="timeline-link${n?' has-new':''}${followed?' is-following':''}" href="/stories/${esc(story.id)}/">${esc(label)}</a>`};
  let semanticFindings={};
  try{
   const response=await fetch(`data/timeline_semantic_audit.json?t=${Date.now()}`,{cache:'no-store'});
   if(response.ok){const audit=await response.json();if(audit.generated_from===manifest.generated_at)semanticFindings=audit.timelines||{}}
  }catch(e){}
  const homepageQuality=story=>{
   const entry=timelineStateIndex[String(story.id)];if(!entry)return -Infinity;
   const findings=semanticFindings[String(story.id)]?.findings||[];
   if(findings.some(x=>x.severity==='high'))return -Infinity;
   const families=new Set((entry.developments||[]).flatMap(d=>(d.sources||[]).map(s=>String(s.source_family||s.source||'').toLowerCase()).filter(Boolean)));
   return Number(story.importance_score||0)+2*Math.min(families.size,5)+(entry.status==='breaking'?2:0)-(findings.some(x=>x.type==='possible_cross_event_update')?10:0);
  };
  const timelineStories=multi.filter(timelineReady).filter(s=>Number.isFinite(homepageQuality(s))).sort((a,b)=>homepageQuality(b)-homepageQuality(a));if(!timelineStories.length)return;
  const lead=timelineStories[0],c=materialDevelopments(lead,8),first=c[0],leadHot=canonicalStatus(lead)==='hot';
  if(first){
   const el=document.getElementById('lead'),leadUpdated=isLiveUpdated(lead);
   const summary=String(timelineStateIndex[String(lead.id)]?.currentStatus||'');
   let photo='';
   try {
    const response=await fetch('/data/featured_images.json',{cache:'no-cache'});
    const registry=response.ok?await response.json():{};
    const image=registry.images?.[String(lead.id)];
    if(image && /^\/assets\/editorial\/[a-zA-Z0-9_-]+\.(webp|jpg|jpeg|png)$/.test(image.path||'') && image.alt && image.credit && image.license && /^https:\/\//.test(image.source_url||'') && /^https:\/\//.test(image.license_url||'')){
     photo=`<figure class="lead-photo"><img src="${esc(image.path)}" alt="${esc(image.alt)}" width="960" height="540" decoding="async"><figcaption><a href="${esc(image.source_url)}" rel="noopener">${esc(image.credit)}</a> · <a href="${esc(image.license_url)}" rel="noopener">${esc(image.license)}</a></figcaption></figure>`;
    }
   }catch(e){}
   const context=summary&&summary!==canonicalTitle(lead)?`<p class="lead-summary">${esc(summary)}</p>`:'';
   if(el)el.innerHTML=`<div class="lead-package${leadHot?' is-hot':''}${leadUpdated?' has-live-update':''}" data-timeline-id="${esc(lead.id)}">${photo}<div class="lead-copy"><div class="lead-topic">${leadUpdated?'UPDATED · ':''}TOP DEVELOPING STORY</div><h1><a href="/stories/${esc(lead.id)}/">${esc(canonicalTitle(lead)||first.title)}</a></h1>${context}<div class="source-tag">${c.length} distinct developments · Updated ${age(first.date)}</div>${storyCta(lead,c,'Follow the timeline →')}</div></div>`;
   const leadImage=el?.querySelector('.lead-photo img');
   if(leadImage){const remove=()=>leadImage.closest('.lead-photo')?.remove();leadImage.addEventListener('error',remove,{once:true});if(leadImage.complete&&!leadImage.naturalWidth)remove();}
  }
  const grid=document.getElementById('grid');if(!grid)return;const groups=[],used=new Set(c.map(x=>x.link));
  for(const story of timelineStories){if(groups.length>=12)break;if(story===lead)continue;const max=story.status==='breaking'?8:story.status==='hot'?8:story.status==='developing'?6:Number(story.source_family_count||story.source_count||0)>=2?4:1;const coverage=materialDevelopments(story,max).filter((x,i)=>i===0||!used.has(x.link));if(!coverage.length)continue;coverage.forEach(x=>used.add(x.link));const imageItem=coverage.find(x=>imageByLink.get(x.link));groups.push({story,coverage,imageItem})}
   groups.sort((a,b)=>Number(b.story.importance_score||0)-Number(a.story.importance_score||0));
  const render=(g,i)=>{const main=g.coverage[0],hot=canonicalStatus(g.story)==='hot',updated=isLiveUpdated(g.story),timeline=storyCta(g.story,g.coverage,'View timeline →');return `<section class="wire-topic${i<3?' wire-topic-major':''}${hot?' is-hot':''}${updated?' has-live-update':''}" data-timeline-id="${esc(g.story.id)}"><div class="wire-topic-slug">${updated?'UPDATED · ':''}${g.coverage.length} DEVELOPMENTS</div><h3><a href="/stories/${esc(g.story.id)}/">${esc(canonicalTitle(g.story)||main.title)}</a></h3>${timeline}</section>`};
  const mobile=window.matchMedia('(max-width:640px)').matches,cols=mobile?[[]]:[[],[],[]],weights=[0,0,0];groups.forEach((g,i)=>{if(mobile){cols[0].push(render(g,i));return}const weight=3+g.coverage.length*1.05+(g.imageItem?5:0)+(i<3?2:0),col=i<3?i:weights.indexOf(Math.min(...weights));cols[col].push(render(g,i));weights[col]+=weight});grid.innerHTML=cols.map((items,i)=>`<div class="wire-column" data-column="${i+1}">${items.join('')}</div>`).join('');
  try{if(sessionStorage.getItem('rp-show-live-updates')==='1'){sessionStorage.removeItem('rp-show-live-updates');const target=document.querySelector('.has-live-update');if(target)window.setTimeout(()=>target.scrollIntoView({behavior:'smooth',block:'center'}),180)}}catch(e){}
  const server=document.getElementById('server-wire');
  if(server&&grid.querySelector('.wire-topic')){
   server.hidden=true;
   const restoreFallback=()=>{if(!grid.querySelector('.wire-topic'))server.hidden=false};
   new MutationObserver(restoreFallback).observe(grid,{childList:true,subtree:true});
   window.addEventListener('pageshow',restoreFallback);
  }
 }catch(e){}
})();
