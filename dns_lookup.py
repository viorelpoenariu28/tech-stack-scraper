import json
import dns.resolver
import dns.exception
import pandas as pd

df = pd.read_parquet('domains.parquet')
domains = df['root_domain'].tolist()

RECORD_TYPES = ['MX', 'TXT', 'NS', 'SOA', 'CNAME']
dns_results = {}

for domain in domains:
    records = {}
    for rtype in RECORD_TYPES:
        try:
            answers = dns.resolver.resolve(domain, rtype, lifetime=5)
            records[rtype] = [r.to_text() for r in answers]
        except dns.exception.DNSException:
            pass
    dns_results[domain] = records
    print(domain, list(records.keys()))

with open('output/dns.json', 'w', encoding='utf-8') as f:
    json.dump(dns_results, f, indent=2, ensure_ascii=False)