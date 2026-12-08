import scrapy
import json
from scrapy.crawler import CrawlerProcess
import pandas as pd


df = pd.read_parquet('domains.parquet')
print(df.columns)
domains =df['root_domain'].tolist()
urls = ['https://' + d for d in domains]
print(urls[:5])


class VioSpider(scrapy.Spider):
    name = 'VioSpider'
    async def start(self):
        for url in urls:
            yield scrapy.Request(url = url, callback = self.parse, errback=self.handle_error)

    def handle_error(self, failure):
        url = failure.request.url
        results[url] = {
            'error' : repr(failure.value)
        }

    def parse(self, response) :
        generator = response.css('meta[name="generator"]::attr(content)').get()
        scripts = response.css('script::attr(src)').getall()
        links = response.css('link::attr(href)').getall()
        headers = response.headers.to_unicode_dict()
        results[response.url] ={
            'scripts' : scripts,
            'links' : links,
            'generator' : generator,
            'headers': dict(headers),
        }

results ={}

process = CrawlerProcess(settings={'LOG_LEVEL': 'WARNING',
                                   'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36',
                                   'DOWNLOAD_TIMEOUT': 15,
                                   'DNS_TIMEOUT': 10,
                                   'RETRY_TIMES': 1,
                                   'CONCURRENT_REQUESTS': 64,
                                   })
process.crawl(VioSpider)
process.start()

with open('output/raw.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(len(results))

