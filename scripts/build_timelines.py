#!/usr/bin/env python3
"""Publish autonomous, source-backed developing-story timelines."""
from __future__ import annotations

import html, json, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlparse
try:
    from canonical_ownership import canonical_groups, enforce_unique_updates, ownership_map, violations
    from timeline_intelligence import SCHEMA_VERSION, canonical_link, serializable_model
    from timeline_editorial import load_config, prepare_records
    from source_families import family as family_name
except ModuleNotFoundError:  # package import in the unit-test runner
    from scripts.canonical_ownership import canonical_groups, enforce_unique_updates, ownership_map, violations
    from scripts.timeline_intelligence import SCHEMA_VERSION, canonical_link, serializable_model
    from scripts.timeline_editorial import load_config, prepare_records
    from scripts.source_families import family as family_name

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "data" / "history.json"
CURRENT = ROOT / "data" / "storylines.json"
STORIES = ROOT / "stories"
BASE = "https://rallypointnews.com"
MAX_PAGES = 500
MANIFEST = ROOT / "data" / "published_timelines.json"
STATE_INDEX = ROOT / "data" / "timeline_state_index.json"
LONG_TIMELINE_THRESHOLD = 9
VISIBLE_RECENT_UPDATES = 6


def esc(value): return html.escape(str(value or ""), quote=True)

def parse_dt(value):
    try: return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError): return datetime.min.replace(tzinfo=timezone.utc)

def display_time(value):
    dt = parse_dt(value)
    if dt.year == 1: return "Time unavailable"
    local = dt.astimezone(ZoneInfo("America/New_York"))
    return local.strftime("%b %-d, %Y · %-I:%M %p %Z")

def clean_title(value): return re.sub(r"\s+", " ", str(value or "")).strip()

def source_domain(link):
    host = urlparse(str(link or "")).netloc.lower()
    return host.removeprefix("www.")

def tokens_for_related(value):
    stop={"this","that","with","from","after","about","into","over","news","live","latest","breaking","update","updates"}
    return {x for x in re.findall(r"[a-z0-9\u0027]{4,}", clean_title(value).lower()) if x not in stop}

def timeline_model(record):
    if int(record.get("timeline_schema_version", 0) or 0) == SCHEMA_VERSION and isinstance(record.get("updates"), list) and record.get("current_status"):
        return {
            "timeline_schema_version": SCHEMA_VERSION,
            "current_status": record["current_status"],
            "material_update_count": int(record.get("material_update_count", len(record["updates"])) or 0),
            "updates": record["updates"],
        }
    return serializable_model(record)

def eligible(record, legacy_ids=None):
    families = int(record.get("max_source_family_count", 0) or 0)
    coverage = record.get("coverage") or []
    title = clean_title(record.get("current_title")).lower()
    if any(marker in title for marker in ("weekly quiz", "morning greatness")): return False
    distinct_families = {family_name(x.get("source")) for x in coverage if x.get("source")}
    # A durable page must contain enough distinct developments to justify its own URL,
    # not merely three publishers repeating essentially the same headline.
    development_count = timeline_model(record)["material_update_count"]
    qualifies = bool(record.get("id") and len(coverage) >= 3 and families >= 3 and len(distinct_families) >= 3 and development_count >= 2)
    # Once a canonical story URL has been published, keep it stable while the
    # retained history record exists—even if stronger deduplication compresses it.
    return qualifies or bool(record.get("id") in set(legacy_ids or ()) and coverage)

def snapshot_titles(coverage):
    """Keep only publisher wording that contributes meaningful new information."""
    stop={"this","that","with","from","after","about","into","over","news","live","latest","breaking","update","updates","report","reports","says","said","exclusive","video","photos","photo","amid","have","will","their","they","more","story","developing"}
    state={"approves","approved","blocks","blocked","orders","ordered","resigns","resigned","dies","died","killed","arrests","arrested","indicts","indicted","charges","charged","wins","won","loses","lost","launches","launched","strikes","struck","evacuates","evacuated","confirms","confirmed","withdraws","withdrew","suspends","suspended","rejects","rejected","passes","passed","fails","failed","overturns","overturned","delays","delayed","cancels","canceled","cancelled","announces","announced"}
    def toks(value):
        return {x for x in re.findall(r"[a-z0-9']{3,}", clean_title(value).lower()) if x not in stop}
    def clauses(title):
        parts=[x.strip(" -–—:;,.") for x in re.split(r"\s*(?:[|;]|\s[—–-]\s|:\s+|[.!?]\s+)\s*",title) if x.strip()]
        return parts or [title]

    seen=set(); out=[]
    for i,item in enumerate(coverage):
        title=clean_title(item.get("title"))
        if not title: continue
        title_words=toks(title)
        novel=title_words-seen
        if i==0:
            label=title
        else:
            # If a headline adds too little, it is additional coverage rather than a new development.
            decisive={x for x in novel if x in state or any(ch.isdigit() for ch in x)}
            if len(novel)<2 and not decisive:
                continue
            candidates=[]
            for clause in clauses(title):
                words=toks(clause)
                clause_novel=words-seen
                repeated=words&seen
                count=len(re.findall(r"[A-Za-z0-9']+",clause))
                clause_decisive={x for x in clause_novel if x in state or any(ch.isdigit() for ch in x)}
                if (len(clause_novel)>=2 or clause_decisive) and 2<=count<=16:
                    candidates.append((len(clause_novel)*5+len(clause_decisive)*3-len(repeated)*2,-count,clause))
            if not candidates:
                # Do not repeat the full headline just because clause extraction failed.
                continue
            label=max(candidates)[2]
        words=toks(label)
        if i:
            remaining=words-seen
            if len(remaining)<2 and not {x for x in remaining if x in state or any(ch.isdigit() for ch in x)}:
                continue
        out.append((item,label))
        # Learn from the full source headline, not just the displayed fragment, so
        # subsequent entries cannot repackage information already encountered.
        seen|=title_words
    return out

def analytics_tag():
    # Kept outside f-strings so JavaScript braces can never be interpreted by Python.
    return '<script src="/assets/timeline-growth.js?v=1" defer></script><script async src="https://www.googletagmanager.com/gtag/js?id=G-KKT59K667B"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());gtag("config","G-KKT59K667B");</script><script src="/assets/timeline-state.js?v=4" defer></script><script src="/assets/email-opt-in.js?v=1" defer></script>'

def unique_reports(update):
    """Collapse feed aliases in cached and newly modeled publication copies."""
    sources = []
    seen = set()
    for report in update.get("sources") or []:
        link = report.get("link")
        if not link:
            continue
        key = canonical_link(link)
        if key not in seen:
            seen.add(key)
            sources.append(report)
    if len(sources) == len(update.get("sources") or []):
        return update
    families = {family_name(s["source"]) for s in sources
                if s.get("source") and s.get("independent", True)}
    count = min(len(families), int(update.get("independent_source_count") or 1))
    return {**update, "sources": sources, "source_count": len(sources),
            "independent_source_count": count, "corroborated": count > 1}


def source_links(update, compact=False):
    sources=update.get("sources") or [{"source":update.get("source"),"link":update.get("link"),"title":update.get("source_title")}]
    links=[]
    for index,source in enumerate(sources[:3]):
        link=source.get("link")
        if not link: continue
        name=source.get("source") or source_domain(link)
        prefix="Primary: " if index==0 else "Additional coverage: "
        links.append(prefix+f'<a href="{esc(link)}" rel="noopener" target="_blank" title="{esc(source.get("title"))}">{esc(name)} ↗</a>')
    extra=max(0,len(sources)-3)
    more=f'<span>+{extra} more source{"s" if extra!=1 else ""}</span>' if extra else ""
    domain="" if compact else f'<span>{esc(source_domain(update.get("link")))}</span>'
    return " · ".join(links)+more+domain

def update_html(update, compact=False):
    classification=clean_title(update.get("classification")) or "UPDATE"
    revision=f'<p class="revision-note">Supersedes an earlier reported fact in this timeline.</p>' if update.get("supersedes_update_id") else ''
    return f'''<li class="timeline-update{' compact' if compact else ''}" data-update-id="{esc(update.get('id'))}" data-published="{esc(update.get('date'))}"><time datetime="{esc(update.get('date'))}" title="Source publication time">Published {esc(display_time(update.get('date')))}</time><div><p class="update-class update-{esc(classification.lower().replace(' ','-'))}">{esc(classification)}</p><h2>{esc(update.get('label'))}</h2>{revision}<p class="update-sources">{source_links(update,compact)}</p></div></li>'''

def state_development(update):
    """Public, compact representation shared by the Wire and return-state UI."""
    sources=[]
    for source in (update.get("sources") or [])[:5]:
        if source.get("link"):
            sources.append({key:source.get(key) for key in ("source","link","title","date","role","source_family","independent")})
    return {
        "id":update.get("id"), "label":clean_title(update.get("label")),
        "classification":clean_title(update.get("classification")) or "UPDATE",
        "date":update.get("date"), "source":update.get("source"),
        "link":update.get("link"), "source_title":update.get("source_title"),
        "source_count":int(update.get("source_count",len(sources)) or 0),
        "independent_source_count":int(update.get("independent_source_count",1) or 0),
        "corroborated":bool(update.get("corroborated")), "published_at":update.get("published_at") or update.get("date"),
        "time_basis":update.get("time_basis") or "source_published_at", "revision_kind":update.get("revision_kind"),
        "supersedes_update_id":update.get("supersedes_update_id"), "sources":sources,
    }

def page(record, published_records):
    sid = esc(record["id"]); title = clean_title(record.get("current_title")) or "Developing story"
    model=timeline_model(record); updates=list(model["updates"]); newest=list(reversed(updates)); current=model["current_status"]
    summary=clean_title(current.get("summary")) or f"Rally Point is tracking material developments in {title}."
    description=(summary+f" Follow {title} in a source-backed, reverse-chronological timeline.")[:300]
    source_names=sorted({str(x.get("source") or "").strip() for update in updates for x in (update.get("sources") or []) if x.get("source")})
    if len(newest)>=LONG_TIMELINE_THRESHOLD:
        recent=newest[:VISIBLE_RECENT_UPDATES]; earlier=newest[VISIBLE_RECENT_UPDATES:]
    else:
        recent=newest; earlier=[]
    recent_html="".join(update_html(update) for update in recent)
    earlier_html=""
    if earlier:
        earlier_html=f'''<details class="earlier"><summary><strong>What happened earlier</strong><span>{len(earlier)} earlier development{"s" if len(earlier)!=1 else ""}</span></summary><ol class="timeline timeline-earlier" aria-label="Earlier developments, newest first">{"".join(update_html(update,True) for update in earlier)}</ol></details>'''
    current_source=(f'<a href="{esc(current.get("link"))}" rel="noopener" target="_blank">{esc(current.get("source") or source_domain(current.get("link")))} ↗</a>' if current.get("link") else "")
    current_source_count=int(current.get("independent_source_count",current.get("source_count",0)) or 0)
    current_corroboration=f' · coverage from {current_source_count} publisher families' if current_source_count>1 else ''
    editorial=record.get('editorial') or {}
    guide=''
    if editorial.get('featured') and updates:
        first=updates[0]
        guide=f'''<section class="event-guide" aria-labelledby="event-guide-heading"><h2 id="event-guide-heading">Understand this story</h2><div class="event-guide-grid"><div><h3>First tracked development</h3><p>{esc(first.get('label'))}</p><p>{source_links(first,True)}</p></div><div><h3>Why follow</h3><p>{esc(editorial.get('why_follow'))}</p></div><div><h3>What we’re watching</h3><p>{esc(editorial.get('watch_next'))}</p></div></div><p class="guide-note">The latest sourced development appears above. Questions to watch are not predictions or confirmed outcomes.</p><a class="share-timeline" href="#timeline" data-share-timeline="{sid}" data-share-title="{esc(title)}">Share this timeline</a></section>'''
    related=[]; base_tokens=tokens_for_related(title)
    for candidate in published_records:
        if candidate.get("id")==record.get("id") or not eligible(candidate): continue
        candidate_title=clean_title(candidate.get("current_title")); candidate_tokens=tokens_for_related(candidate_title); overlap=len(base_tokens&candidate_tokens)
        if overlap<2: continue
        # Prefer genuinely connected stories, not pages that merely share two generic words.
        similarity=overlap/max(1,min(len(base_tokens),len(candidate_tokens)))
        if similarity<.34: continue
        related.append((similarity,overlap,parse_dt(candidate.get("last_seen")),candidate))
    related.sort(key=lambda x:(x[0],x[1],x[2]),reverse=True)
    related_html="".join(f'<li><a href="/stories/{esc(x[3].get("id"))}/">{esc(clean_title(x[3].get("current_title")))}</a></li>' for x in related[:4])
    related_section=('<section class="related"><h2>Related developing stories</h2><ul>'+related_html+'</ul></section>') if related_html else ""
    shown_ids={x[3].get("id") for x in related[:4]}
    more_candidates=[x for x in published_records if x.get("id")!=record.get("id") and x.get("id") not in shown_ids and eligible(x)]
    more_candidates.sort(key=lambda x:parse_dt(x.get("last_seen")),reverse=True)
    more_html="".join(f'<li><a href="/stories/{esc(x.get("id"))}/">{esc(clean_title(x.get("current_title")))}</a></li>' for x in more_candidates[:4])
    more_section=('<section class="related more-live"><h2>More live timelines</h2><ul>'+more_html+'</ul></section>') if more_html else ""
    status=str(record.get("status") or "developing").upper()
    schema_items=[{"@type":"ListItem","position":i+1,"name":update.get("label"),"url":update.get("link")} for i,update in enumerate(newest) if update.get("link") and update.get("label")]
    schema=json.dumps({"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","@id":f"{BASE}/stories/{record['id']}/#page","name":title,"headline":title,"description":description,"url":f"{BASE}/stories/{record['id']}/","datePublished":record.get("first_seen"),"dateModified":record.get("last_seen"),"author":{"@id":BASE+"/#organization"},"publisher":{"@id":BASE+"/#organization"},"mainEntity":{"@type":"ItemList","numberOfItems":len(schema_items),"itemListOrder":"https://schema.org/ItemListOrderDescending","itemListElement":schema_items},"isPartOf":{"@type":"WebSite","name":"Rally Point News","url":BASE+"/"},"breadcrumb":{"@id":f"{BASE}/stories/{record['id']}/#breadcrumb"}},{"@type":"Organization","@id":BASE+"/#organization","name":"Rally Point News","url":BASE+"/","logo":{"@type":"ImageObject","url":BASE+"/assets/rally-point-news-mark.svg"}},{"@type":"BreadcrumbList","@id":f"{BASE}/stories/{record['id']}/#breadcrumb","itemListElement":[{"@type":"ListItem","position":1,"name":"Rally Point News","item":BASE+"/"},{"@type":"ListItem","position":2,"name":"Live News Timelines","item":BASE+"/stories/"},{"@type":"ListItem","position":3,"name":title,"item":f"{BASE}/stories/{record['id']}/"}]}]},ensure_ascii=False).replace("</","<\\/")
    ga=analytics_tag()
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} — Live Timeline | Rally Point News</title><meta name="description" content="{esc(description)}"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{BASE}/stories/{sid}/"><link rel="alternate" type="application/rss+xml" title="Rally Point News — Live Timelines" href="{BASE}/feed.xml">{ga}<meta property="og:type" content="website"><meta property="og:site_name" content="Rally Point News"><meta property="og:title" content="{esc(title)} — Live Timeline"><meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{BASE}/stories/{sid}/"><meta property="og:image" content="{BASE}/assets/rally-point-news-mark.svg"><meta property="og:image:alt" content="Rally Point News"><meta property="article:published_time" content="{esc(record.get('first_seen'))}"><meta property="article:modified_time" content="{esc(record.get('last_seen'))}"><meta name="twitter:card" content="summary"><meta name="twitter:image" content="{BASE}/assets/rally-point-news-mark.svg"><meta name="twitter:title" content="{esc(title)} — Live Timeline"><meta name="twitter:description" content="{esc(description)}"><link rel="stylesheet" href="/assets/timeline.css?v=7"><script type="application/ld+json">{schema}</script></head><body><a class="skip-link" href="#timeline">Skip to updates</a><header><a class="mast" href="/">Rally Point News</a><nav><a href="/">Top Stories</a><a href="/#grid">The Wire</a><a href="/stories/">Live Timelines</a><a href="/sources/">Sources</a></nav></header><main><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a><span>›</span><a href="/stories/">Live Timelines</a></nav><p class="status">{esc(status)}</p><h1>{esc(title)}</h1><p class="dek">A concise, source-backed record of what materially changed.</p><p class="byline">By <a href="/about/">Rally Point News</a> · AI-assisted aggregation with source attribution</p><div class="story-meta"><span>Updated {esc(display_time(record.get('last_seen')))}</span><span>Tracking since {esc(display_time(record.get('first_seen')))}</span><span>{len(updates)} material developments</span><span>{len(source_names)} sources</span></div><section class="current-status" aria-labelledby="current-status-heading"><p class="status-kicker">{esc(current.get('classification') or 'CURRENT STATUS')}</p><h2 id="current-status-heading">Current status</h2><p class="status-summary">{esc(summary)}</p><p class="status-source"><time datetime="{esc(current.get('as_of'))}">As of {esc(display_time(current.get('as_of')))}</time>{' · '+current_source if current_source else ''}{esc(current_corroboration)}</p></section>{guide}<div class="caught-up"><strong>NEWEST FIRST</strong><span>Eastern Time · material updates only</span></div><ol class="timeline" id="timeline" aria-label="Latest developments, newest first">{recent_html}</ol>{earlier_html}<div class="end-card"><strong>You’ve reached the beginning.</strong><span>That’s the earliest material development tracked in this story.</span></div><section class="sources"><h2>Sources tracking this story</h2><p>{esc(' · '.join(source_names))}</p><p><a href="/about/">How Rally Point selects, groups, attributes, and corrects timeline coverage →</a></p></section>{related_section}{more_section}<p class="back"><a href="/">← Back to Rally Point News</a></p></main><footer>Rally Point News · Headlines and reporting belong to their respective publishers. <a href="/about/">Editorial standards</a></footer></body></html>'''

def index_page(records):
    cards=[];featured_cards=[]
    for r in records:
        development_count=timeline_model(r)["material_update_count"]
        target=featured_cards if (r.get("editorial") or {}).get("featured") else cards
        target.append(f'''<article><p>{esc(str(r.get("status") or "developing").upper())}</p><h2><a href="/stories/{esc(r["id"])}/">{esc(clean_title(r.get("current_title")))}</a></h2><span>Updated {esc(display_time(r.get("last_seen")))} · {development_count} key developments</span></article>''')
    featured_section=('<section id="featured" class="featured-timelines"><h2>Featured timelines</h2><p>Selected events with clear scope, source links and questions to watch.</p><div class="timeline-index">'+''.join(featured_cards)+'</div></section>') if featured_cards else ''
    ga=analytics_tag()
    schema=json.dumps({"@context":"https://schema.org","@type":"CollectionPage","name":"Live News Timelines","url":BASE+"/stories/","description":"Finite, source-backed feeds of distinct developments in major ongoing stories.","mainEntity":{"@type":"ItemList","numberOfItems":len(records),"itemListElement":[{"@type":"ListItem","position":i+1,"url":f"{BASE}/stories/{r['id']}/","name":clean_title(r.get("current_title"))} for i,r in enumerate(records)]},"isPartOf":{"@type":"WebSite","name":"Rally Point News","url":BASE+"/"}},ensure_ascii=False).replace("</","<\\/")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Live News Timelines | Rally Point News</title><meta name="description" content="Follow major developing stories in finite, source-backed feeds with the newest distinct developments first."><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{BASE}/stories/"><link rel="alternate" type="application/rss+xml" title="Rally Point News — Live Timelines" href="{BASE}/feed.xml">{ga}<meta property="og:type" content="website"><meta property="og:site_name" content="Rally Point News"><meta property="og:title" content="Live News Timelines | Rally Point News"><meta property="og:description" content="Finite, source-backed feeds of distinct developments in major ongoing stories."><meta property="og:url" content="{BASE}/stories/"><meta name="twitter:card" content="summary"><script type="application/ld+json">{schema}</script><link rel="stylesheet" href="/assets/timeline.css?v=7"></head><body><header><a class="mast" href="/">Rally Point News</a><nav><a href="/">Top Stories</a><a href="/#grid">The Wire</a><a href="/stories/">Live Timelines</a><a href="/sources/">Sources</a></nav></header><main><p class="status">LIVE STORY DESK</p><h1>Developing stories, without the endless scroll</h1><p class="dek">Finite feeds of the developments that matter. Open a story, scan what changed, and reach the end.</p>{featured_section}<h2>More timelines</h2><section class="timeline-index">{''.join(cards)}</section></main><footer>Rally Point News · <a href="/about/">Editorial standards</a></footer></body></html>'''

def follow_enabled_page(body, record):
    current=timeline_model(record)["current_status"]
    data=json.dumps({"timelineId":record["id"],"title":clean_title(record.get("current_title")),"currentStatus":clean_title(current.get("summary")),"lastUpdated":record.get("last_seen")},ensure_ascii=False).replace("</","<\\/")
    body=body.replace('/assets/timeline.css?v=7','/assets/timeline.css?v=7')
    body=body.replace('</head>',f'<script type="application/json" id="timeline-follow-data">{data}</script></head>',1)
    body=body.replace('<a href="/sources/">Sources</a>','<a href="/following/">Your Stories</a><a href="/sources/">Sources</a>',1)
    control='''<div class="follow-row"><button type="button" class="follow-control" data-follow-control aria-pressed="false">Follow this story</button><span>Saved on this device</span></div><section class="email-pilot" data-email-pilot hidden aria-labelledby="email-pilot-heading"><h2 id="email-pilot-heading">Email me when something important changes</h2><p>Optional. Rally Point sends only meaningful developments—not every update. Confirm your address before alerts begin.</p><form><label for="story-alert-email">Email address</label><div><input id="story-alert-email" name="email" type="email" autocomplete="email" inputmode="email" maxlength="254" required><button type="submit">Send confirmation</button></div><input class="email-honeypot" name="website" tabindex="-1" autocomplete="off" aria-hidden="true"><p class="email-consent">By continuing, you agree to receive alerts for this story. Unsubscribe anytime. Your local follow remains separate.</p></form><p class="email-result" data-email-status role="status" aria-live="polite"></p></section>'''
    return body.replace('</div><section class="current-status"',f'</div>{control}<section class="current-status"',1)

def following_page():
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Your Stories | Rally Point News</title><meta name="description" content="Stories you intentionally follow on this device."><meta name="robots" content="noindex,follow"><link rel="canonical" href="https://rallypointnews.com/following/"><script async src="https://www.googletagmanager.com/gtag/js?id=G-KKT59K667B"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());gtag("config","G-KKT59K667B");</script><script src="/assets/timeline-state.js?v=4" defer></script><script src="/assets/following.js?v=1" defer></script><link rel="stylesheet" href="/assets/timeline.css?v=7"></head><body><header><a class="mast" href="/">Rally Point News</a><nav><a href="/">Top Stories</a><a href="/stories/">Live Timelines</a><a href="/following/" aria-current="page">Your Stories</a><a href="/sources/">Sources</a></nav></header><main><p class="status">YOUR STORIES</p><h1>Stories you chose to follow</h1><p class="dek">A private, device-local list of developing stories you want to return to.</p><div id="following-status" class="following-status" role="status" aria-live="polite">Loading your stories…</div><section id="following-list" class="following-list" aria-label="Followed stories"></section></main><footer>Follows stay in this browser. No account is required. · <a href="/privacy/">Privacy</a></footer></body></html>'''

def continuity_page(sid,owner,title):
    canonical=f'{BASE}/stories/{owner or sid}/'
    message=(f'<p>This event is now maintained in one timeline.</p><p><a href="/stories/{esc(owner)}/">Open {esc(title)} →</a></p>' if owner else '<p>We found unrelated coverage in this timeline. It is withheld while we review the source record.</p><p><a href="/stories/">Browse current timelines →</a></p>')
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,follow"><link rel="canonical" href="{canonical}"><title>{esc(title)} | Rally Point News</title><link rel="stylesheet" href="/assets/timeline.css?v=7"></head><body><main><a href="/">Rally Point News</a><h1>{esc(title)}</h1>{message}</main></body></html>'


def main():
    payload=json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else {"storylines":[]}
    by_id={x.get("id"):x for x in payload.get("storylines",[]) if x.get("id")}
    current=json.loads(CURRENT.read_text(encoding="utf-8")) if CURRENT.exists() else {"storylines":[]}
    try:previous_ids=set(json.loads(MANIFEST.read_text(encoding="utf-8")).get("ids",[])) if MANIFEST.exists() else set()
    except (OSError,json.JSONDecodeError):previous_ids=set()
    for item in current.get("storylines",[]):
        sid=item.get("id")
        if not sid: continue
        prior=by_id.get(sid,{}); coverage={((x.get("source") or ""),canonical_link(x.get("link"))):x for x in prior.get("coverage",[])}
        for update in item.get("coverage",[]): coverage[(update.get("source") or "",canonical_link(update.get("link")))]=update
        merged={**prior,"id":sid,"current_title":item.get("title") or prior.get("current_title"),"last_seen":item.get("newest_date") or prior.get("last_seen"),"status":item.get("status") or prior.get("status"),"max_source_count":max(int(prior.get("max_source_count",0) or 0),int(item.get("source_count",0) or 0)),"max_source_family_count":max(int(prior.get("max_source_family_count",0) or 0),int(item.get("source_family_count",0) or 0)),"coverage":list(coverage.values())}
        by_id[sid]={**merged,**serializable_model(merged)}
    # Resolve duplicate current canonicals before publication. Historical pages
    # remain on disk; only their claim to current authoritative ownership is
    # suppressed. If an older established owner wins, move the current cluster
    # onto it without minting a new ID.
    current_ids={str(x.get("id")) for x in current.get("storylines",[]) if x.get("id")}
    editorial_config=load_config()
    reviewed,review_decisions=prepare_records(list(by_id.values()),editorial_config)
    by_id={x['id']:x for x in reviewed}
    current_ids={editorial_config.get('aliases',{}).get(sid,sid) for sid in current_ids}
    aliases,duplicate_groups=ownership_map(list(by_id.values()),current_ids)
    for alias,owner in aliases.items():
        if alias not in current_ids or alias not in by_id or owner not in by_id: continue
        owner_record=by_id[owner]; alias_record=by_id[alias]
        coverage={((x.get("source") or ""),canonical_link(x.get("link"))):x for x in owner_record.get("coverage",[])}
        for item in alias_record.get("coverage",[]):coverage[((item.get("source") or ""),canonical_link(item.get("link")))]=item
        merged={**owner_record,"last_seen":max(owner_record.get("last_seen") or "",alias_record.get("last_seen") or ""),"coverage":list(coverage.values()),"status":alias_record.get("status") or owner_record.get("status")}
        by_id[owner]={**merged,**serializable_model(merged)}
        current_ids.add(owner)
    # An automatic duplicate merge may bring archived source reports back into
    # a reviewed owner. Reapply its scope before anything reaches publication.
    reviewed,additional_review=prepare_records(list(by_id.values()),editorial_config)
    by_id={x['id']:x for x in reviewed}
    review_decisions.extend(additional_review)
    candidates=[]
    for sid,record in by_id.items():
        if sid in aliases or (record.get("editorial") or {}).get("hold") or not eligible(record,previous_ids): continue
        model=timeline_model(record)
        model["updates"] = [unique_reports(u) for u in model["updates"]]
        candidates.append({**record,**model})
    records,update_decisions,purity_decisions=enforce_unique_updates(candidates,current_ids)
    records=[x for x in records if x.get("updates")]
    records.sort(key=lambda x:parse_dt(x.get("last_seen")),reverse=True); records=records[:MAX_PAGES]
    detected=violations(records)
    if detected["shared_material_update_ids"] or detected["identical_material_update_sets"]:
        raise RuntimeError(f"canonical ownership invariant failed: {detected}")
    generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
    historical_groups=canonical_groups(list(by_id.values()),set(by_id))
    ownership_report=MANIFEST.parent/"canonical_ownership_report.json"
    historical_review=MANIFEST.parent/"historical_duplicate_candidates.json"
    ownership_report.write_text(json.dumps({"generated_at":generated_at,"schema_version":1,"authoritative_timeline_count":len(records),"duplicate_groups_collapsed":duplicate_groups,"material_update_ownership_decisions":update_decisions,"event_purity_suppressions":purity_decisions,"reviewed_scope_suppressions":review_decisions,"shared_material_update_ids":{},"identical_material_update_sets":[],"status":"HEALTHY"},indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    try:
        historical_review.write_text(json.dumps({"generated_at":generated_at,"schema_version":1,"automatic_action":False,"candidate_count":len(historical_groups),"candidates":historical_groups},indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    except OSError as exc:
        # Review tooling is auxiliary; publication ownership is already
        # enforced in memory and must not fail because a diagnostic cannot be written.
        print(f"Historical duplicate review unavailable: {exc}")
    manifest={"generated_at":generated_at,"timeline_schema_version":SCHEMA_VERSION,"count":len(records),"ids":[str(x["id"]) for x in records]}
    MANIFEST.parent.mkdir(parents=True,exist_ok=True); MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    state_index={"generated_at":manifest["generated_at"],"schema_version":4,"experiment_id":editorial_config.get("experiment_id"),"timelines":{str(x["id"]):{"featured":bool((x.get("editorial") or {}).get("featured")),"title":clean_title(x.get("current_title")),"status":str(x.get("status") or "developing"),"currentStatus":clean_title(timeline_model(x)["current_status"].get("summary")),"last_updated":x.get("last_seen"),"url":f'/stories/{x["id"]}/',"update_ids":[u.get("id") for u in timeline_model(x)["updates"] if u.get("id")],"developments":[state_development(u) for u in reversed(timeline_model(x)["updates"])]} for x in records}}
    STATE_INDEX.write_text(json.dumps(state_index,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    STORIES.mkdir(parents=True,exist_ok=True); keep={str(record["id"]) for record in records}
    # Published timeline URLs are permanent. The active working set is bounded,
    # but aging out of newsroom history must never delete an indexed story page.
    for record in records:
        target=STORIES/str(record["id"]); target.mkdir(parents=True,exist_ok=True); (target/"index.html").write_text(follow_enabled_page(page(record,records),record),encoding="utf-8")
    for alias,owner in editorial_config.get('aliases',{}).items():
        if owner in keep:
            target=STORIES/alias;target.mkdir(parents=True,exist_ok=True)
            target.joinpath('index.html').write_text(continuity_page(alias,owner,editorial_config['events'][owner]['title']),encoding='utf-8')
    for sid,event in editorial_config.get('events',{}).items():
        if event.get('hold'):
            target=STORIES/sid;target.mkdir(parents=True,exist_ok=True)
            target.joinpath('index.html').write_text(continuity_page(sid,None,'Timeline under editorial review'),encoding='utf-8')
    (STORIES/"index.html").write_text(index_page(records).replace('<a href="/sources/">Sources</a>','<a href="/following/">Your Stories</a><a href="/archive/">Archive</a><a href="/sources/">Sources</a>',1),encoding="utf-8")
    following=ROOT/"following"; following.mkdir(parents=True,exist_ok=True); (following/"index.html").write_text(following_page(),encoding="utf-8")
    print(f"Published {len(records)} autonomous source-backed story timelines")

if __name__ == "__main__": main()
