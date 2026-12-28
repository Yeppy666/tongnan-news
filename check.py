import json
from tempfile import TemporaryDirectory
from unittest.mock import patch

import collect


url = 'https://www.cqnews.net/web/content_12345678.html'
title = '重庆潼南：田间技术服务助力油菜产业提质'
paragraph = '重庆潼南区近日组织农业技术人员走进油菜种植基地，为种植户提供田间技术服务。'
now = collect.datetime.now(collect.TZ)
timestamp = now.strftime(collect.fmt)
article = {
    'time': timestamp,
    'source': '华龙网',
    'platform': '华龙网',
    'topic': '乡村振兴',
    'title': title,
    'summary': '既有条目摘要',
    'url': url,
}
page = f'<h1>{title}</h1><p>{paragraph}</p>' + ' ' * 900

assert collect.media(url) and not collect.media('https://badnews.cn/')
assert collect.extract(title, url, page, now)
assert not collect.extract('Other', url, '<p>other</p>', None)

with TemporaryDirectory() as directory:
    database = collect.Path(directory) / 'news.json'
    database.write_text(json.dumps({'updated': timestamp, 'items': [article]}), encoding='utf8')
    candidates = {url + '?check=1': (title, now)}
    with (
        patch.object(collect, 'DB', database),
        patch.object(collect, 'candidates', return_value=candidates),
        patch.object(collect, 'fetch', return_value=page),
    ):
        collect.run()
        collect.run()
    assert json.loads(database.read_text(encoding='utf8'))['items'] == [article]
