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


all_results = {}
for domain, site in raw.items():
    if 'error' in site:
        continue
    all_results[domain] = detect_scripts(site)

unique_technologies = set()
for domain in all_results:
    techs = all_results[domain]
    for tech_name in techs:
        unique_technologies.add(tech_name)
print(len(unique_technologies))

found = {}



print(found)
print(len(all_results))
print(all_results['https://avocatalinamanciu.ro/'])