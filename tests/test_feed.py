import unittest
import json
from datetime import datetime,timezone
from pathlib import Path
import sys
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from feed import collect,parse,url_ok,validate
ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/'data/channels.json').read_text(encoding='utf-8'))
EMPTY=dict(generated_at=None,channels=[dict(id=c['id'],status='unavailable',posts=[]) for c in CFG])
DATE=lambda:datetime(2026,12,18,tzinfo=timezone.utc)
LATER=lambda:datetime(2026,12,19,tzinfo=timezone.utc)

def mock(url,title='Testing <b>RSS</b>'):
    c=next(c for c in CFG if c['feed']==url)
    return f'<rss><channel><item><link>{c["site"].rstrip("/")}/post-1</link><title><![CDATA[{title}]]></title><pubDate>Thu, 17 Dec 2026 10:00:00 +0000</pubDate></item></channel></rss>'.encode()
def down(_): raise OSError('synthetic outage')

class FeedTest(unittest.TestCase):
    def test_empty(self): validate(CFG,EMPTY)
    def test_seed(self): validate(CFG,json.loads((ROOT/'data/feeds.json').read_text(encoding='utf-8')))
    def test_success(self):
        got=collect(CFG,EMPTY,mock,DATE)
        self.assertEqual([x['status'] for x in got['channels']],['fresh']*6)
        self.assertEqual(got['channels'][0]['posts'][0]['title'],'Testing RSS')
        self.assertEqual(got['channels'][2]['posts'][0]['title'],'Testing RSS')
    def test_korean_title_preserved(self):
        c=CFG[0]
        title='데이터 처리 자동화: 첫 기록 📘'
        self.assertEqual(parse(mock(c['feed'],title),c)[0]['title'],title)
    def test_missing_title_not_replaced_with_placeholder(self):
        c=CFG[0]
        self.assertEqual(parse(mock(c['feed'],''),c),[])
    def test_stable_content(self):
        got=collect(CFG,EMPTY,mock,DATE)
        again=collect(CFG,got,mock,LATER)
        self.assertEqual(got['generated_at'],again['generated_at'])
        self.assertEqual(got['channels'],again['channels'])
        self.assertEqual(again['checked_at'],'2026-12-19T00:00:00+00:00')
        validate(CFG,again)
    def test_checked_at_kept_on_full_failure(self):
        got=collect(CFG,EMPTY,mock,DATE)
        stale=collect(CFG,got,down,LATER)
        self.assertEqual(stale['checked_at'],got['checked_at'])
    def test_checked_at_validated(self):
        bad=dict(EMPTY,checked_at='yesterday')
        with self.assertRaises(ValueError): validate(CFG,bad)
        with self.assertRaises(ValueError): validate(CFG,dict(EMPTY,extra=1))
    def test_changes(self):
        got=collect(CFG,EMPTY,mock,DATE)
        newer=collect(CFG,got,lambda u:mock(u,'New post'),LATER)
        self.assertNotEqual(got['generated_at'],newer['generated_at'])
    def test_partial_failure(self):
        got=collect(CFG,EMPTY,mock,DATE)
        def partial(url): return down(url) if url==CFG[0]['feed'] else mock(url)
        result=collect(CFG,got,partial,LATER)
        self.assertEqual(result['channels'][0]['status'],'stale')
        self.assertEqual(result['channels'][1]['status'],'fresh')
    def test_full_failure(self):
        got=collect(CFG,EMPTY,mock,DATE)
        stale=collect(CFG,got,down,LATER)
        self.assertTrue(all(i['status']=='stale' for i in stale['channels']))
        self.assertEqual([i['posts'] for i in stale['channels']],[i['posts'] for i in got['channels']])
        self.assertEqual(collect(CFG,EMPTY,down,DATE),EMPTY)
        self.assertNotIn('checked_at',collect(CFG,EMPTY,down,DATE))
    def test_url_policy(self):
        for value in ('javascript:alert(1)','http://blog.naver.com/test','https://blog.naver.com.evil.test/','https://name@blog.naver.com/','https://blog.naver.com:8080/','https://blog.naver.com/has space'):
            self.assertFalse(url_ok(value,{'blog.naver.com'}))
        self.assertTrue(url_ok('https://blog.naver.com/wlss7/123',{'blog.naver.com'}))
    def test_wrong_host_and_doctype(self):
        self.assertEqual(parse(b'<rss><channel><item><link>https://example.com/x</link></item></channel></rss>',CFG[0]),[])
        with self.assertRaises(ValueError): parse(b'<!DOCTYPE x><rss/>',CFG[0])
    def test_atom(self):
        site=CFG[2]['site']
        xml=f'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom post</title><link rel="alternate" href="{site}one"/><updated>2026-12-18T00:00:00Z</updated></entry></feed>'.encode()
        self.assertEqual(parse(xml,CFG[2])[0]['title'],'Atom post')
    def test_public_html(self):
        from html.parser import HTMLParser
        class Page(HTMLParser):
            def __init__(self):
                super().__init__()
                self.cards=[]; self.external=[]; self.canonical=None; self.og={}; self.images=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='article' and 'channel-card' in a.get('class','').split():
                    self.cards.append((a.get('data-channel'),a.get('data-host')))
                if tag=='a' and a.get('target')=='_blank':
                    self.external.append(a)
                if tag=='link' and a.get('rel')=='canonical': self.canonical=a.get('href')
                if tag=='meta' and a.get('property','').startswith('og:'): self.og[a['property']]=a.get('content')
                if tag=='img': self.images.append(a.get('src'))
        h=(ROOT/'index.html').read_text(encoding='utf-8')
        page=Page(); page.feed(h)
        expected=[(c['id'],urlsplit(c['site']).hostname) for c in CFG]
        self.assertEqual(page.cards,expected)
        self.assertEqual(h.count('class="latest"'),6)
        self.assertNotIn('class="fly"',h)
        self.assertNotIn(' hidden',h)
        self.assertEqual(page.canonical,'https://hub.alefrontier.com/')
        self.assertEqual(page.og['og:url'],page.canonical)
        self.assertEqual(page.og['og:image'],page.canonical+'assets/og-cover.png')
        self.assertTrue((ROOT/'assets/og-cover.png').is_file())
        self.assertIn('assets/guardians.png',page.images)
        self.assertIn('assets/logo-mark.png',page.images)
        self.assertTrue((ROOT/'assets/logo-mark.png').is_file())
        self.assertEqual((ROOT/'assets/favicon.png').read_bytes(),(ROOT/'assets/logo-mark.png').read_bytes())
        self.assertTrue(page.external)
        for link in page.external:
            self.assertTrue({'noopener','noreferrer'}<=set(link['rel'].split()))
            self.assertEqual(urlsplit(link['href']).scheme,'https')
        for label in ('WORKFLOW TOOLS','AI EXPERIMENTS','NETWORK','DATA PROCESSING','UNITY','UNREAL ENGINE'):
            self.assertIn(label,h)
        self.assertIn('id="feed-status"',h)
        self.assertIn('id="footer-updated"',h)
        for title in ('Raphael’s Command Center', 'Raphael’s Engineering Bay', 'Raphael’s Comsat Station',
                      'Raphael’s Robotics Facility', 'Raphael’s Science Facility', 'Raphael’s Covert Ops'):
            self.assertIn(f'<h3 class="card-title">{title}</h3>',h)
            self.assertIn(f'Recent posts from {title}',h)
            self.assertIn(f'Open {title} blog',h)
