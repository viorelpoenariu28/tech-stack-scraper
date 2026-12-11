import scrapy
import json
from scrapy.crawler import CrawlerProcess
import pandas as pd


df = pd.read_parquet('domains.parquet')
print(df.columns)
domains =df['root_domain'].tolist()
urls = ['https://' + d for d in domains]
VARIANTS = ['https://{}', 'https://www.{}', 'http://{}']

class VioSpider(scrapy.Spider):
    name = 'VioSpider'

    async def start(self):
        for domain in domains:
            yield scrapy.Request(
                url=VARIANTS[0].format(domain),
                callback=self.parse,
                errback=self.handle_error,
                cb_kwargs={'domain': domain, 'attempt': 0},
            )

    def handle_error(self, failure):
        domain = failure.request.cb_kwargs['domain']
        attempt = failure.request.cb_kwargs['attempt']

        # dacă mai am variante de încercat, trimit următoarea
        if attempt + 1 < len(VARIANTS):
            next_url = VARIANTS[attempt + 1].format(domain)
            yield scrapy.Request(
                url=next_url,
                callback=self.parse,
                errback=self.handle_error,
                cb_kwargs={'domain': domain, 'attempt': attempt + 1},
                dont_filter=True,
            )
        # altfel, am epuizat variantele: salvez eroarea
        else:
            results[domain] = {'error': repr(failure.value)}

    def parse(self, response, domain, attempt) :
        generator = response.css('meta[name="generator"]::attr(content)').get()
        scripts = response.css('script::attr(src)').getall()
        links = response.css('link::attr(href)').getall()
        headers = response.headers.to_unicode_dict()
        cookies = {}
        for raw_cookie in response.headers.getlist('Set-Cookie'):
            text = raw_cookie.decode()
            first_part = text.split(';')[0]

            if '=' in first_part:
                name, value = first_part.split('=', 1)
                cookies[name.strip()] = value.strip()
        metas = {}
        for meta in response.css('meta'):
            name = meta.attrib.get('name')
            content = meta.attrib.get('content')

            if name and content:
                metas[name.lower()] = content

        results[domain] ={
            'html' : response.text,
            'scripts' : scripts,
            'links' : links,
            'generator' : generator,
            'headers': dict(headers),
            "meta" : metas,
            'cookies': cookies,
            'final_url' : response.url
        }

results ={}

process = CrawlerProcess(settings={'LOG_LEVEL': 'INFO',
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

