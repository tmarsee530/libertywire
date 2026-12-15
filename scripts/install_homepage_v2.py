#!/usr/bin/env python3
from pathlib import Path
import html,json,re
try:
 from homepage_selection import homepage_eligible, homepage_quality
except ModuleNotFoundError:
 from scripts.homepage_selection import homepage_eligible, homepage_quality
from datetime import datetime
root=Path(__file__).resolve().parents[1];p=root/'index.html';s=p.read_text();changed=False
# The v2 stylesheet is self-contained. Remove the obsolete original theme and hidden chrome
# Remove the obsolete pre-v2 live-wire runtime too. It independently refreshed #lead/#grid every 60 seconds and could overwrite the current homepage after initial render.
ns=re.sub(r'\n?<script>\s*const FEEDS=\[.*?setInterval\(refresh,REFRESH_MS\);\s*</script>','',s,count=1,flags=re.S)
if ns!=s:s=ns;changed=True
# so visitors and crawlers do not download/parse an interface that no longer exists.
for pattern in [r'\n?<link rel="preconnect" href="https://fonts\.googleapis\.com">',r'\n?<link rel="preconnect" href="https://fonts\.gstatic\.com" crossorigin>',r'\n?<link href="https://fonts\.googleapis\.com/css2\?[^\"]+" rel="stylesheet">',r'\n?<style>.*?</style>',r'\n?<div class="utility-bar">.*?</div>',r'\n?<div class="ticker-bar".*?</div></div></div>']:
 ns=re.sub(pattern,'',s,count=1,flags=re.S)
 if ns!=s:s=ns;changed=True
css='<link rel="stylesheet" href="assets/homepage-v2.css?v=43">';state_js='<script src="assets/timeline-state.js?v=4" defer></script>';js='<script src="assets/homepage-v2.js?v=51" defer></script>'
ns=re.sub(r'<link rel="stylesheet" href="assets/homepage-v2\.css(?:\?v=\d+)?">',css,s)
if ns!=s:s=ns;changed=True
ns=re.sub(r'<script src="assets/homepage-v2\.js(?:\?v=\d+)?" defer></script>',js,s)
if ns!=s:s=ns;changed=True
if css not in s:s=s.replace('</head>',css+'\n</head>',1);changed=True
# Normalize legacy state-runtime includes before adding the current one. Older
# generated homepages could otherwise load v1 and v2 together and register
# duplicate return-state listeners.
ns=re.sub(r'\n?<script src="assets/timeline-state\.js(?:\?v=\d+)?" defer></script>','',s)
if ns!=s:s=ns;changed=True
if js not in s:s=s.replace('</body>',js+'\n</body>',1);changed=True
if state_js not in s:
 ns=re.sub(r'\n?'+re.escape(js),'\n'+state_js+'\n'+js,s,count=1)
 if ns!=s:s=ns;changed=True
try:
 editorial=json.loads((root/'data/timeline_editorial.json').read_text())
 homepage_exclusions={sid for sid in editorial.get('homepage_exclusions',{}) if re.fullmatch(r'[a-f0-9]{12}',sid)}
except (OSError,ValueError,TypeError,AttributeError):
 homepage_exclusions=set()
rss='<link rel="alternate" type="application/rss+xml" title="Rally Point News — Live Timelines" href="/feed.xml">'
if rss not in s:s=s.replace('</head>',rss+'\n</head>',1);changed=True
homepage_config='<script type="application/json" id="homepage-exclusions">'+json.dumps(sorted(homepage_exclusions),separators=(',',':'))+'</script>'
ns=re.sub(r'<script type="application/json" id="homepage-exclusions">[^<]*</script>\n?','',s)
if '</head>' in ns:ns=ns.replace('</head>',homepage_config+'\n</head>',1)
if ns!=s:s=ns;changed=True
if '<a class="skip-link" href="#main-content">Skip to main content</a>' not in s:s=s.replace('<body>','<body>\n<a class="skip-link" href="#main-content">Skip to main content</a>',1);changed=True
if '<main>' in s:s=s.replace('<main>','<main id="main-content">',1);changed=True
footer='<footer><div class="foot-mast">Rally Point News</div><div>Headlines link directly to the original publishers. All reporting © its respective sources.</div><div class="foot-line"><a href="/recent/">Recent Headlines</a> · <a href="/sources/">News Sources</a> · <a href="/about/">About &amp; Editorial Standards</a> · <a href="/privacy/">Privacy</a></div><div class="foot-line">Tips &amp; corrections: <a href="mailto:tmarsee530@me.com">tmarsee530@me.com</a></div></footer>'
ns=re.sub(r'<footer>.*?</footer>',footer,s,count=1,flags=re.S)
if ns!=s:s=ns;changed=True
ns=s.replace('PAGE CHECKS FOR UPDATES EVERY 60 SECONDS','UPDATED THROUGHOUT THE DAY')
if ns!=s:s=ns;changed=True
for a,b in {'Rally Point News — AI-Native Multi-Source Newsroom':'Rally Point News — Top Stories & The Wire','Rally Point News — Top Stories, Rally Briefs & Live Headlines':'Rally Point News — Top Stories & The Wire','Original multi-source reporting synthesized by the Rally Point News AI newsroom, with sources and uncertainty kept visible.':'Top stories and a fast, continuously updated wire of headlines from across the news landscape.','Top stories ranked by importance, original source-based Rally Briefs, and live headlines from across the news landscape.':'Top stories and a fast, continuously updated wire of headlines from across the news landscape.'}.items():
 if a in s:s=s.replace(a,b);changed=True
nav='''<!-- RALLY_POINT_CORE_NAV_START -->\n<nav class="newsroom-nav newsroom-nav-core" aria-label="Rally Point sections"><a href="/" aria-current="page">Home</a><a href="/stories/">Live Timelines</a><a href="/recent/">Latest</a><a href="/about/">About</a></nav>\n<!-- RALLY_POINT_CORE_NAV_END -->'''
m=re.search(r'<!-- RALLY_POINT_CORE_NAV_START -->.*?<!-- RALLY_POINT_CORE_NAV_END -->',s,re.S)
if m:
 if m.group()!=nav:s=s[:m.start()]+nav+s[m.end():];changed=True
elif '</header>' in s:s=s.replace('</header>','</header>\n'+nav,1);changed=True
preferred='''<!-- RALLY_POINT_PREFERRED_SOURCE_START -->\n<a class="preferred-source" href="https://www.google.com/preferences/source?q=rallypointnews.com" rel="noopener" target="_blank" aria-label="Add Rally Point News as a preferred source in Google">Add Rally Point to Google Preferred Sources</a>\n<!-- RALLY_POINT_PREFERRED_SOURCE_END -->'''
pm=re.search(r'<!-- RALLY_POINT_PREFERRED_SOURCE_START -->.*?<!-- RALLY_POINT_PREFERRED_SOURCE_END -->',s,re.S)
if pm:
 if pm.group()!=preferred:s=s[:pm.start()]+preferred+s[pm.end():];changed=True
elif '<!-- RALLY_POINT_CORE_NAV_END -->' in s:s=s.replace('<!-- RALLY_POINT_CORE_NAV_END -->','<!-- RALLY_POINT_CORE_NAV_END -->\n'+preferred,1);changed=True
# Remove retired product chrome and stale status/advertising placeholders that are not part of the current front page.
for pattern in [r'\n?<div class="status-banner" id="statusBanner">.*?</div>',r'\n?<div class="ad-slot"[^>]*>.*?</div></div>',r'\n?<div class="ad-slot">.*?</div></div>']:
 ns=re.sub(pattern,'',s,count=1,flags=re.S)
 if ns!=s:s=ns;changed=True
for pattern in [r'\n?<!-- RALLY_POINT_METHOD_NOTE_START -->.*?<!-- RALLY_POINT_METHOD_NOTE_END -->\n?',r'\n?<!-- RALLY_POINT_AI_NEWSROOM_START -->.*?<!-- RALLY_POINT_AI_NEWSROOM_END -->\n?',r'\n?<!-- RALLY_POINT_LATEST_BRIEF_START -->.*?<!-- RALLY_POINT_LATEST_BRIEF_END -->\n?']:
 ns=re.sub(pattern,'\n',s,flags=re.S)
 if ns!=s:s=ns;changed=True
for old in ('Rally Wire','Source Monitor'):
 if f'<div class="section-label"><span>{old}</span>' in s:s=s.replace(f'<div class="section-label"><span>{old}</span>','<div class="section-label"><span>The Wire</span>',1);changed=True
ns=re.sub(r'<span>The Wire</span><small>.*?</small>','<span>Live Timelines</span><small>Follow stories as they develop</small>',s,count=1,flags=re.S)
if ns!=s:s=ns;changed=True
try:
 d=json.loads((root/'data/storylines.json').read_text());stories=d.get('storylines',[])[:48]
 manifest=json.loads((root/'data/published_timelines.json').read_text());published_ids={str(x) for x in manifest.get('ids',[])}
 state_payload=json.loads((root/'data/timeline_state_index.json').read_text())
 state_index=state_payload.get('timelines',{})
 try:
  audit=json.loads((root/'data/timeline_semantic_audit.json').read_text())
  audited=audit.get('timelines',{}) if audit.get('generated_from')==state_payload.get('generated_at') else {}
 except (OSError,ValueError):
  audited={}
 stories.sort(key=lambda story:homepage_quality(story,state_index.get(str(story.get('id')),{}),(audited.get(str(story.get('id'))) or {}).get('findings',[])),reverse=True)
 def e(v):return html.escape(str(v or ''),quote=True)
 def featured_photo(sid):
  try:
   image=json.loads((root/'data/featured_images.json').read_text()).get('images',{}).get(str(sid),{})
   path=image.get('path','')
   if not re.fullmatch(r'/assets/editorial/[a-zA-Z0-9_-]+\.(webp|jpg|jpeg|png)',path):return ''
   if not (root/path.lstrip('/')).is_file():return ''
   if not all(image.get(k) for k in ('alt','credit','license')):return ''
   if not all(str(image.get(k,'')).startswith('https://') for k in ('source_url','license_url')):return ''
   return '<figure class="lead-photo"><img src="'+e(path)+'" alt="'+e(image['alt'])+'" width="960" height="540" decoding="async"><figcaption><a href="'+e(image['source_url'])+'" rel="noopener">'+e(image['credit'])+'</a> · <a href="'+e(image['license_url'])+'" rel="noopener">'+e(image['license'])+'</a></figcaption></figure>'
  except (OSError,ValueError,TypeError,AttributeError):return ''
 stop={'the','and','for','from','with','into','over','after','amid','says','said','report','reports','live','update','updates','latest','breaking','exclusive','video','photo','photos','this','that','these','those','new','news'}
 state={'approves','approved','blocks','blocked','orders','ordered','resigns','resigned','dies','died','killed','arrests','arrested','indicts','indicted','charges','charged','wins','won','loses','lost','launches','launched','strikes','struck','evacuates','evacuated','confirms','confirmed','withdraws','withdrew','suspends','suspended','rejects','rejected','passes','passed','fails','failed','overturns','overturned','delays','delayed','cancels','canceled','cancelled','announces','announced'}
 def toks(title):return {w for w in re.findall(r"[a-z0-9']+",str(title or '').lower()) if len(w)>3 and w not in stop}
 def epoch(item):
  raw=item.get('date')
  if not raw:return 0
  try:return datetime.fromisoformat(str(raw).replace('Z','+00:00')).timestamp()
  except (ValueError,TypeError):return 0
 def distinct(cov,limit=8):
  if not cov:return []
  kept=[cov[0]];seen=set(toks(cov[0].get('title')));pool=list(cov[1:]);newest=max([epoch(x) for x in cov] or [0])
  while pool and len(kept)<limit:
   best_i=-1;best_score=-1;best_novel=set()
   for i,item in enumerate(pool):
    t=toks(item.get('title'))
    if not t:continue
    novel=t-seen;overlap=len(t&seen)/max(1,len(t))
    if len(novel)<2 and overlap>=.62:continue
    freshness=max(0,1-max(0,newest-epoch(item))/(12*3600)) if newest else 0
    score=len(novel)*2+(1-overlap)*2+freshness
    if score>best_score:best_i=i;best_score=score;best_novel=novel
   if best_i<0:break
   picked=pool.pop(best_i);kept.append(picked);seen|=best_novel
  return kept
 def timeline_ready(story):
  cov=sorted([x for x in story.get('coverage',[]) if x.get('link')],key=epoch)
  if story.get('source_family_count',0)<3 or len(cov)<3:return False
  # Match the timeline publisher: require multiple distinct developments, not
  # merely several publishers repeating one event.
  return len(labels(cov))>=2
 def labels(cov):
  if not cov:return []
  seen=set(toks(cov[0].get('title')));out=[(cov[0],str(cov[0].get('title') or ''))]
  for item in cov[1:]:
   title=str(item.get('title') or '');all_words=toks(title);novel=all_words-seen
   if len(novel)<2 and not (novel&state):continue
   clauses=[x.strip() for x in re.split(r'\s*(?:[|;]|\s[—–]\s|:\s+)\s*',title) if x.strip()]
   best='';best_score=-1
   for clause in clauses:
    cw=toks(clause);fresh=len(cw-seen);repeated=len(cw&seen);count=len(re.findall(r"[A-Za-z0-9']+",clause))
    if (fresh<2 and not ((cw-seen)&state)) or count<4:continue
    score=fresh*3-repeated*.8+(1 if count>=5 else 0)
    if score>best_score:best,best_score=clause,score
   display=best or title;out.append((item,display));seen|=toks(display)
  return out
 def material_developments(story):
  developments=state_index.get(str(story.get('id')),{}).get('developments',[])
  if isinstance(developments,list) and str(story.get('id')) in state_index:
   return [(dict(item,title=item.get('source_title') or item.get('label')),item.get('label') or item.get('source_title') or '') for item in developments[:8] if item.get('link')]
  return labels(distinct([x for x in story.get('coverage',[]) if x.get('link')],8))
 rows=[];lead_story=None
 for story in stories:
  if len(rows)>=10:break
  if str(story.get('id')) not in published_ids or str(story.get('id')) in homepage_exclusions:continue
  authoritative=state_index.get(str(story.get('id')),{})
  labeled=material_developments(story)
  if not labeled:continue
  first=labeled[0][0];related=labeled[1:];hot=authoritative.get('status',story.get('status'))=='hot'
  # The Wire is a discovery view of the canonical event, not a second event
  # interpretation.  A raw cluster can contain bridge coverage that publication
  # correctly rejected, so its evolving title must not override the published
  # timeline title or reintroduce contamination on the homepage.
  primary_title=authoritative.get('title') or story.get('title') or first.get('title')
  if not homepage_eligible(primary_title):continue
  if homepage_quality(story,authoritative,(audited.get(str(story.get('id'))) or {}).get('findings',[]))==float('-inf'):continue
  if lead_story is None:lead_story=(story,authoritative,primary_title,first)
  primary='<a href="/stories/'+e(story.get('id'))+'/">'+e(primary_title)+'</a>'
  related_html=' · '.join('<a href="'+e(x['link'])+'" rel="noopener" title="'+e(x.get('title'))+'" aria-label="'+e(x.get('title'))+'">'+e(label)+'</a> <span>'+e(x.get('source'))+'</span>' for x,label in related)
  timeline='<a class="timeline-link" href="/stories/'+e(story.get('id'))+'/">Open timeline →</a>'
  rows.append('<section class="server-story'+(' is-hot' if hot else '')+'"><h2>'+primary+'</h2>'+timeline+'</section>')
 # Render the lead directly in crawlable HTML. JavaScript may enhance this
 # section, but network failure or disabled JS must never leave placeholder text.
 # Use the canonical state index, not an unreviewed raw cluster headline.
 if lead_story:
  story,authoritative,primary_title,first=lead_story
  sid=e(story.get('id'));label=e(primary_title)
  summary=str(authoritative.get('currentStatus') or '').strip()
  summary_html=('<p class="lead-summary">'+e(summary)+'</p>') if summary and summary.rstrip('.').lower()!=primary_title.rstrip('.').lower() else ''
  lead_content='<div class="lead-package">'+featured_photo(story.get('id'))+'<div class="lead-copy"><div class="lead-topic">TOP DEVELOPING STORY</div><h1><a href="/stories/'+sid+'/">'+label+'</a></h1>'+summary_html+'<div class="source-tag">'+str(len(authoritative.get('developments') or []))+' distinct developments</div><a class="timeline-link" href="/stories/'+sid+'/">Follow the timeline →</a></div></div>'
 else:
  lead_content='<h1><a href="/stories/">Browse live timelines</a></h1>'
 lead_markup='<section class="lead" id="lead-wrap"><div class="lead-inner"><div id="lead" aria-live="polite">'+lead_content+'</div></div></section>'
 prior_lead=re.search(r'<section class="lead" id="lead-wrap">.*?</section>',s,re.S)
 if prior_lead and prior_lead.group()!=lead_markup:
  s=s[:prior_lead.start()]+lead_markup+s[prior_lead.end():];changed=True
 block='<!-- RALLY_POINT_SERVER_WIRE_START --><div id="server-wire" aria-label="Current headlines">'+''.join(rows[1:] if lead_story else rows)+'</div><!-- RALLY_POINT_SERVER_WIRE_END -->'
 # The fallback belongs *after* the lead, so the first prominent crawlable
 # headline is the lead event, not a dense list of secondary news.
 old=re.search(r'\n?<!-- RALLY_POINT_SERVER_WIRE_START -->.*?<!-- RALLY_POINT_SERVER_WIRE_END -->(?:\n)?',s,re.S)
 if old:
  s=s[:old.start()]+s[old.end():];changed=True
 lead_section=re.search(r'<section class="lead" id="lead-wrap">.*?</section>',s,re.S)
 if lead_section:
  s=s[:lead_section.end()]+'\n'+block+s[lead_section.end():];changed=True
 elif '<main id="main-content">' in s:
  s=s.replace('<main id="main-content">','<main id="main-content">\n'+block,1);changed=True
except (OSError,json.JSONDecodeError):pass
if changed:p.write_text(s);print('Installed lean Rally Point homepage shell with resilient Wire fallback')
else:print('Rally Point lean homepage already installed')
