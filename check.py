import collect as c
from tempfile import TemporaryDirectory
with TemporaryDirectory() as d:
    orig=c.DB
    c.DB=c.Path(d)/'news.json'
    c.DB.write_bytes(orig.read_bytes())
    a=c.json.loads(c.DB.read_text(encoding='utf8'))['items'][0]
    assert c.media(a['url']) and not c.media('https://badnews.cn/')
    c.candidates=lambda t:{a['url']+'?check=1':(a['title']+'1',c.datetime.now(c.TZ))}
    c.fetch=lambda *args:'<p>'+a['summary']+'</p>'+' '*900
    c.run()
    c.run()
    assert len(c.json.loads(c.DB.read_text(encoding='utf8'))['items'])==10
    assert not c.extract('Other',a['url'],'<p>other</p>',None)
