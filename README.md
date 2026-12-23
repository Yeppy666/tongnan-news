# 潼南区新闻日报
个人公开新闻汇编。仓库根目录须包含 docs、collect.py 和 .github/workflows/daily.yml。
在仓库 Settings → Pages → Source 选择 GitHub Actions。推送工作流后可在 Actions → Tongnan daily → Run workflow 手动重试。每日北京时间 08:00 计划运行，实际时间可能延迟。
脚本使用 Python 3.12 标准库，从 Bing News RSS 和 GDELT 发现报道，限定媒体域名并检查原文段落。回查至少 72 小时，按链接、规范化标题或相同摘录去重。自动条目使用原文短摘录，分类及相关性判断有误差。未被索引、需执行脚本或无法读取正文的页面可能漏收。检查 Actions 日志了解采集情况。全部发现渠道失败时保留旧版并报告错误。
本地测试用 python check.py，预览用 python -m http.server 8000 --directory docs。收藏、已读不上传。
