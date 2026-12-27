"""Collect official feeds; retain last valid per-channel data on failure."""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from http.client import HTTPException
from html.parser import HTMLParser
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

MAX_BYTES=2_000_000
EXPECTED=('workflow-tools','ai-experiments','network','data-processing','unity','unreal')
ATOM='{http://www.w3.org/2005/Atom}'
TITLE_LIMIT=240

def url_ok(url, hosts):
    if not isinstance(url,str) or not url or len(url)>2048 or re.search(r'[\s\x00-\x1f\x7f\\]',url): return False
    try:
        parsed=urlsplit(url)
        return parsed.scheme=='https' and parsed.hostname in hosts and parsed.username is None and parsed.password is None and parsed.port in (None,443)
    except ValueError:
        return False

def post_hosts(c):
    return {urlsplit(c['site']).hostname}

class SameFeedHost(HTTPRedirectHandler):
    def __init__(self, host): self.host=host
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not url_ok(newurl,{self.host}): raise ValueError('Unexpected redirect host')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url):
    host=urlsplit(url).hostname
    if not url_ok(url,{host}) or not host: raise ValueError('Invalid feed URL')
    req=Request(url, headers={'User-Agent':'AleFrontier-Field-Logs/1.0','Accept':'application/rss+xml, application/atom+xml, application/xml, text/xml'})
    with build_opener(SameFeedHost(host)).open(req,timeout=12) as res:
        data=res.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise ValueError('Oversized feed')
    return data

class PlainText(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]
    def handle_data(self,data): self.parts.append(data)

def display_title(string):
    p=PlainText()
    p.feed(unescape(string or ''))
    # Keep Unicode script and punctuation; remove invisible direction overrides.
    raw=re.sub(r'[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]', '', ''.join(p.parts))
    return ' '.join(raw.split())[:TITLE_LIMIT]

def parse_date(s):
    if not s: return None
    for parse in (parsedate_to_datetime,lambda t:datetime.fromisoformat(t.replace('Z','+00:00'))):
        try:
            date=parse(s)
            return date.replace(tzinfo=date.tzinfo or timezone.utc).astimezone(timezone.utc).isoformat(timespec='seconds')
        except (TypeError,ValueError,OverflowError): pass
    return None

def parse(raw, channel):
    if len(raw)>MAX_BYTES or b'\0' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)',raw,re.I):
        raise ValueError('Unsupported XML')
    root=ET.fromstring(raw)
    candidates=[]
    for node in root.findall('./channel/item')+root.findall(f'./{ATOM}entry'):
        atom=node.tag.endswith('}entry')
        link=next((e.get('href') for e in node.findall(ATOM+'link') if e.get('rel','alternate')=='alternate'),'') if atom else node.findtext('link')
        if not url_ok(link,post_hosts(channel)) or link==channel['site']: continue
        title=display_title(node.findtext(ATOM+'title' if atom else 'title'))
        if not title: continue
        stamp=parse_date((node.findtext(ATOM+'published') or node.findtext(ATOM+'updated')) if atom else node.findtext('pubDate'))
        if any(row[0]==link for row in candidates): continue
        candidates.append((link,title,stamp))
    candidates.sort(key=lambda row: row[2] or '',reverse=True)
    return [dict(url=link,title=title,published_at=stamp)
            for link,title,stamp in candidates[:3]]

def read(path, fallback):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else fallback

def validate(config,payload):
    if set(payload)-{'checked_at'}!= {'generated_at','channels'} or tuple(c['id'] for c in config)!=EXPECTED: raise ValueError('Wrong manifest')
    for key in ('generated_at','checked_at'):
        if payload.get(key) is not None and parse_date(payload[key])!=payload[key]: raise ValueError('Invalid timestamp')
    rows=payload['channels']
    if not isinstance(rows,list) or tuple(row['id'] for row in rows)!=EXPECTED: raise ValueError('Wrong channels')
    for cfg,row in zip(config,rows):
        if set(row)!= {'id','status','posts'} or row['status'] not in ('fresh','stale','unavailable'): raise ValueError('Wrong status')
        posts=row['posts']
        if not isinstance(posts,list) or len(posts)>3 or (row['status']=='unavailable')!= (not posts): raise ValueError('Wrong number of posts')
        seen=set()
        for post in posts:
            if set(post)!= {'url','title','published_at'} or not url_ok(post['url'],post_hosts(cfg)) or post['url'] in seen: raise ValueError('Invalid link')
            seen.add(post['url'])
            if not (isinstance(post['title'],str) and 0<len(post['title'])<=TITLE_LIMIT and post['title']==post['title'].strip() and all(ord(ch)>=32 and ord(ch)!=127 for ch in post['title'])): raise ValueError('Invalid title')
            if post['published_at'] is not None and parse_date(post['published_at'])!=post['published_at']: raise ValueError('Invalid post date')

def collect(config,old,fetch=download,clock=lambda:datetime.now(timezone.utc)):
    try:
        validate(config,old)
    except (KeyError,TypeError,ValueError):
        old={'generated_at':None,'channels':[]}
    checked=False
    prior={x['id']:x for x in old['channels']}
    rows=[]
    for c in config:
        try:
            posts=parse(fetch(c['feed']),c)
            if not posts: raise ValueError('No eligible public post')
            status='fresh'
            checked=True
        except (OSError,HTTPException,ValueError,ET.ParseError):
            posts=prior.get(c['id'],{}).get('posts',[])
            status='stale' if posts else 'unavailable'
        rows.append(dict(id=c['id'],status=status,posts=posts))
    signature=lambda rows:[(r['id'],r['posts']) for r in rows]
    changed=signature(rows)!=signature(old['channels']) and any(r['posts'] for r in rows)
    now=clock().astimezone(timezone.utc).isoformat(timespec='seconds')
    # generated_at = when the posts last changed; checked_at = last time a feed was read successfully.
    result=dict(generated_at=now if changed else old['generated_at'],channels=rows)
    checked_at=now if checked else old.get('checked_at')
    if checked_at: result['checked_at']=checked_at
    validate(config,result)
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['collect','validate'])
    p.add_argument('--channels',type=Path,default=Path('data/channels.json'))
    p.add_argument('--out',type=Path,default=Path('data/feeds.json'))
    args=p.parse_args()
    config=read(args.channels,[])
    old=read(args.out,{'generated_at':None,'channels':[]})
    if args.mode=='validate': validate(config,old); print('Valid feed manifest'); return
    result=collect(config,old)
    tmp=args.out.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    tmp.replace(args.out)
    for c in result['channels']: print(c['id'],c['status'],len(c['posts']))
if __name__=='__main__': main()
