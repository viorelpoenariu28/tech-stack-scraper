import json
import glob
import re

technologies ={}
for path in glob.glob('webappanalyzer/src/technologies/*.json'):
    with open(path, encoding='utf-8') as f:
        data=json.load(f)
    technologies.update(data)

print(len(technologies))
print(technologies['WordPress']['scriptSrc'])

with open('output/raw.json', encoding ='utf-8') as f:
    raw = json.load(f)

def as_list(value):
    if isinstance(value, str):
        return [value]
    return value


def split_pattern(pattern):
    parts = pattern.split('\\;')
    regex = parts[0]
    tags = parts[1:]
    return regex, tags

def detect_scripts(site):
    found = {}
    for tech_name, rule in technologies.items():
        if 'scriptSrc' not in rule:
            continue
        for pattern in as_list(rule['scriptSrc']):
            regex, tags = split_pattern(pattern)
            for src in site['scripts']:
                try:
                    m = re.search(regex, src, re.IGNORECASE)
                except re.error:
                    continue
                if m:
                    found[tech_name] = src
    return found

def detect_headers(site):
    found = {}
    site_headers = {}
    for name, value in site['headers'].items():
        site_headers[name.lower()] = value

    for tech_name, rule in technologies.items():
        if 'headers' not in rule:
            continue

        for header_name, pattern in rule['headers'].items():
            header_name = header_name.lower()

            if header_name not in site_headers:
                continue

            value = site_headers[header_name]
            regex, tags = split_pattern(pattern)
            proof = f'header {header_name}: {value}'

            if regex == '':
                found[tech_name] = proof
                continue

            try:
                m = re.search(regex, value, re.IGNORECASE)
            except re.error:
                continue
            if m:
                found[tech_name] = proof
    return found

all_results = {}
for domain, site in raw.items():
    if 'error' in site:
        continue
    all_results[domain] = detect_scripts(site) | detect_headers(site)

cu_cookies = [d for d, v in raw.items() if v.get('cookies')]
print(len(cu_cookies))
print(raw[cu_cookies[0]]['cookies'])

unique_technologies = set()
for domain in all_results:
    techs = all_results[domain]
    for tech_name in techs:
        unique_technologies.add(tech_name)
print(len(unique_technologies))


print(len(all_results))
print(all_results['https://avocatalinamanciu.ro/'])
print(technologies['WordPress']['headers'])
print(raw['https://somalidisablesupport.com/']['headers'])