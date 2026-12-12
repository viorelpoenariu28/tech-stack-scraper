import json
import re
from rules import load_technologies

technologies = load_technologies()

with open('output/raw.json', encoding='utf-8') as f:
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

def detect_html(site):
    found = {}
    for tech_name, rule in technologies.items():
        if 'html' not in rule:
            continue
        for pattern in as_list(rule['html']):
            regex, tags = split_pattern(pattern)

            try:
                m = re.search(regex, site['html'], re.IGNORECASE)
            except re.error:
                continue
            if m:
                found[tech_name] = 'html: ' + m.group(0)[:150]
    return found

def detect_dict(site, key):
    found = {}
    site_dict = {}
    for name, value in site[key].items():
        site_dict[name.lower()] = value

    for tech_name, rule in technologies.items():
        if key not in rule:
            continue

        for dict_name, pattern in rule[key].items():
            dict_name = dict_name.lower()

            if dict_name not in site_dict:
                continue

            value = site_dict[dict_name]
            for p in as_list(pattern):
                regex, tags = split_pattern(p)
                proof = f'{key} {dict_name}: {value}'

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

def apply_implies(found):
    changed = True

    while changed:
        changed = False

        for tech_name in list(found):
            rule = technologies.get(tech_name, {})

            for implied in as_list(rule.get('implies', [])):
                implied_name, tags = split_pattern(implied)

                if implied_name not in found:
                    found[implied_name] = f'implied by {tech_name}'
                    changed = True

    return found

with open('output/browser.json', encoding='utf-8') as f:
    browser_data = json.load(f)

print(sum(1 for v in browser_data.values() if 'error' in v))
print(browser_data['avocatalinamanciu.ro'])

all_results = {}
for domain, site in raw.items():
    if 'error' in site:
        continue

    found = (detect_scripts(site) | detect_dict(site, 'headers') | detect_dict(site, 'meta')
             | detect_dict(site, 'cookies') | detect_html(site))

    browser_site = browser_data.get(domain)
    if browser_site and 'error' not in browser_site:
        found = found | detect_dict(browser_site, 'js') \
                      | detect_scripts({'scripts': browser_site['requests']}) \
                      | detect_html({'html': browser_site['html']})

    all_results[domain] = apply_implies(found)

cu_cookies = [d for d, v in raw.items() if v.get('cookies')]
print(len(cu_cookies))
print(raw[cu_cookies[0]]['cookies'])

unique_technologies = set()
for domain in all_results:
    techs = all_results[domain]
    for tech_name in techs:
        unique_technologies.add(tech_name)
print(len(unique_technologies))

with open('output/technologies.json', 'w', encoding='utf-8') as f:
    json.dump(all_results, f, indent=2, ensure_ascii=False)

with open('output/unique_technologies.json', 'w', encoding='utf-8') as f:
    json.dump(sorted(unique_technologies), f, indent=2, ensure_ascii=False)

print(len(all_results))
print(all_results['avocatalinamanciu.ro'])
print(technologies['WordPress']['headers'])
print(raw['somalidisablesupport.com']['headers'])
print(sum(1 for v in raw.values() if 'error' in v))