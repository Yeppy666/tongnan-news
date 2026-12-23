import json, re, html, time, sys
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.parse import urljoin, urlparse, urlencode, parse_qs, unquote
from pathlib import Path
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from unicodedata import normalize

DB=Path(__file__).parent/'docs/news.json'
TZ=timezone(timedelta(hours=8))
fmt='%Y-%m-%d %H:%M'
sources=dict(pair.split(':') for pair in '''
people.com.cn:人民网 news.cn:新华网 xinhuanet.com:新华网 cctv.com:央视网 cnr.cn:央广网 ce.cn:中国经济网 gmw.cn:光明网 chinanews.com:中国新闻网 chinanews.com.cn:中国新闻网 cqrb.cn:重庆日报 cqcb.com:上游新闻 cqnews.net:华龙网 cqtv.com:重庆广电 cbg.cn:重庆广电 12371.gov.cn:七一网 chinadaily.com.cn:中国日报网 chinanews.cn:中国新闻网 youth.cn:中国青年网 chinacqsb.com:重庆商报'''.split())
categories={'交通出行':'高速|公交|铁路|动车|交通|快巴|航运','生态环境':'生态|环保|湿地|治污|水质','文旅体育':'旅游|文化|景区|赛事|运动会|古镇|油菜花','乡村振兴':'种植|柠檬|田间|农户|农业|蔬菜|乡村','产业经济':'经济|产业|制造|工厂|投资|企业|园区','民生服务':'学校|医院|教育|养老|医疗|就业'}
def media(u):
    p=urlparse(u)
    if p.scheme not in ('http','https') or p.username or p.port not in (None,443,80): return
    return next((v for k,v in sources.items() if p.hostname and (p.hostname==k or p.hostname.endswith('.'+k))),None)
class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,hdr,u):
        if not media(u):raise ValueError('non-media redirect')
        return super().redirect_request(req,fp,code,msg,hdr,u)
def fetch(url,article=False):
    if article and not media(url):raise ValueError()
    with (build_opener(Redirect()).open if article else urlopen)(Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; TongnanDaily/1.0)'}),timeout=14) as r:
        raw=r.read(3500000)
        try:return raw.decode('utf-8-sig')
        except UnicodeError:return raw.decode('gb18030','replace')
def plain(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>','',s)).split())
def clean(s):
    return re.sub(r'[\W_]+','',normalize('NFKC',s)).lower()
def extract(title,u,s,stamp):
    platform=media(u)
    if not platform:return
    s=re.sub(r'<(script|style|footer|nav|aside)\b[^>]*>.*?</\1>','',s,flags=re.I|re.S)
    heading=re.search(r'<h1\b[^>]*>(.*?)</h1>',s,re.S|re.I)
    if heading and len(plain(heading[1]))>=6:title=plain(heading[1])
    paragraphs=[plain(p) for p in re.findall(r'<p\b[^>]*>(.*?)</p>',s,re.I|re.S)]
    relevant=[p for p in paragraphs if '潼南' in p and len(p)>=32 and len(set(re.findall(r'[\u4e00-\u9fa5]{2,3}[区县]、',p)))<3]
    if not relevant or ('潼南' not in title and sum(p.count('潼南') for p in relevant)<2 and not any(re.search(r'潼南(?:区|的)?(?:[\u4e00-\u9fff]{1,5}镇|启动|举办|建成|开展|推进|实现|柠檬)',p) for p in relevant)):return
    if re.search('招标公告|招聘公告|中标公告|采购公告|广告推广',title):return
    head=plain(s)[:1800]
    dt=re.search(r'(20\d\d)[年/-](\d{1,2})[月/-](\d{1,2})日?\s*(\d{1,2}):(\d\d)',head)
    if dt:stamp=datetime(*map(int,dt.groups()),tzinfo=TZ)
    if not stamp:
        day=re.search(r'(20\d\d)[年/-](\d{1,2})[月/-](\d{1,2})',head) or re.search(r'/(20\d\d)/?(\d\d)(\d\d)/',u)
        if not day:return
        stamp=datetime(*map(int,day.groups()),tzinfo=TZ)
        published=stamp.strftime('%Y-%m-%d')
    else:published=stamp.astimezone(TZ).strftime(fmt)
    a=re.search('来源[：: ]+\\s*(人民日报|新华社|央视新闻|经济日报|光明日报|重庆日报|中新社|重庆广电|上游新闻|中国新闻网)',head)
    line=next((v for p in relevant for v in re.split('(?<=。)',p) if '潼南' in v and len(v)>=20),relevant[0])
    topic=next((k for k,v in categories.items() if re.search(v,title+line)),'综合新闻')
    return dict(title=title,time=published,topic=topic,url=u,platform=platform,source=a[1] if a else platform,summary='原文摘录｜'+line[:60]+('…' if len(line)>60 else ''))
channels=['https://cq.people.com.cn/','https://cq.people.com.cn/365411/index.html','https://cq.news.cn/','https://www.cqnews.net/','https://www.cqrb.cn/','https://www.cqcb.com/','https://cq.cnr.cn/','https://www.cq.chinanews.com.cn/','https://www.chinanews.com.cn/scroll-news/news1.html','https://www.cbg.cn/']
def direct(u):
    try:
        s=fetch(u,True)
        links=re.findall(r'''<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>''',s,re.I|re.S)
        news={}
        for link,txt in links:
            url=urljoin(u,html.unescape(link)).split('#')[0]
            if media(url) and re.search(r'(?:\d{5,}|/20\d\d/|content_|/article/)',url) and not re.search(r'\.(?:jpg|mp4|png|pdf)$',url,re.I):
                title=plain(txt)
                if len(title)>=6:news[url]=title
        hits={url:(t,None) for url,t in news.items() if re.search('潼南|遂潼|潼柠|铜潼|崇龛',t)}
        print('Channel',u,len(news),len(hits))
        return len(news)>=5,hits
    except Exception as e:
        print('Channel',u,type(e).__name__,getattr(e,'code',''))
        return False,{}
def candidates(start):
    ok=0
    rows={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for success,hits in pool.map(direct,channels):
            ok+=int(success)
            rows.update(hits)
    for q in ['重庆潼南','潼南区','潼南 重庆日报 华龙网','潼南 新华社 人民网']:
        try:
            xml=fetch('https://www.bing.com/news/search?'+urlencode(dict(q=q,format='rss',setlang='zh-cn',mkt='zh-CN')))
            root=ET.fromstring(re.sub(r'&(?![a-zA-Z]+;|#\d+;|#x[\da-fA-F]+;)','&amp;',xml))
            if root.find('channel') is None:continue
            ok+=1
            for it in root.findall('.//item'):
                link=it.findtext('link','')
                if urlparse(link).hostname in ('www.bing.com','bing.com','cn.bing.com'):
                    link=parse_qs(urlparse(link).query).get('url',[''])[0]
                if media(link):
                    stamp=parsedate_to_datetime(it.findtext('pubDate')).astimezone(TZ)
                    if stamp>=start:rows[link]=(it.findtext('title',''),stamp)
        except Exception as e:print('Bing',type(e).__name__)
    try:
        args=dict(query='"潼南" sourcelang:chinese',mode='artlist',format='json',sort='datedesc',maxrecords=250,startdatetime=start.astimezone(timezone.utc).strftime('%Y%m%d%H%M%S'))
        results=json.loads(fetch('https://api.gdeltproject.org/api/v2/doc/doc?'+urlencode(args)))['articles']
        for a in results:
            if media(a['url']):rows.setdefault(a['url'],(a['title'],None))
        ok+=1
    except Exception as e:print('GDELT',type(e).__name__,getattr(e,'code',''))
    if not ok:raise RuntimeError('All news sources unavailable')
    return rows
def run():
    data=json.loads(DB.read_text(encoding='utf8'))
    now=datetime.now(TZ)
    start=max(now-timedelta(days=80),min(now-timedelta(days=3),datetime.strptime(data['updated'],fmt).replace(tzinfo=TZ)-timedelta(days=3)))
    entries=data['items']
    urls={a['url'].split('#')[0] for a in entries}
    titles={clean(a['title']) for a in entries}
    rows=candidates(start)
    seen=[]
    def read(u):
        try:
            title,stamp=rows[u]
            s=fetch(u,True)
            if len(s)>800:seen.append(u)
            return extract(title,u,s,stamp)
        except Exception as e:print('Article',type(e).__name__)
    todo=[u for u in rows if u.split('#')[0] not in urls]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for a in pool.map(read,todo):
            if not a or not start.strftime('%Y-%m-%d')<=a['time']<=now.strftime(fmt):continue
            key=clean(a['title'])
            if not key or key in titles or any(a['summary']==b['summary'] for b in entries):continue
            entries.append(a)
            titles.add(key)
    if todo and not seen:raise RuntimeError('No readable article pages')
    data['updated']=now.strftime(fmt)
    entries.sort(key=lambda a:a['time'],reverse=True)
    DB.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Candidates',len(rows),'Total',len(entries))
if __name__=='__main__':run()
