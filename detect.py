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

def get_version(m, tags):
    for tag in tags:
        if tag.startswith('version:'):
            template = tag[len('version:'):]
            try:
                return m.expand(template)
            except (re.error, IndexError):
                return None
    return None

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
                    found[tech_name] = {'proof': src, 'version': get_version(m, tags)}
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
                found[tech_name] = {'proof': 'html: ' + m.group(0)[:150], 'version': get_version(m, tags)}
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
                    found[tech_name] = {'proof': proof, 'version': None}
                    continue

                try:
                    m = re.search(regex, value, re.IGNORECASE)
                except re.error:
                    continue
                if m:
                    found[tech_name] = {'proof': proof, 'version': get_version(m, tags)}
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
                    found[implied_name] = {'evidence': [f'implied by {tech_name}'], 'versions': []}
                    changed = True

    return found

canonical = {}

def merge(*sources):
    merged = {}
    for source in sources:
        for tech_name, item in source.items():
            key = tech_name.lower()
            if key not in canonical:
                canonical[key] = tech_name
            name = canonical[key]

            if name not in merged:
                merged[name] = {'evidence': [], 'versions': []}

            proof = item['proof']
            version = item['version']

            if proof not in merged[name]['evidence']:
                merged[name]['evidence'].append(proof)

            if version and version not in merged[name]['versions']:
                merged[name]['versions'].append(version)
    return merged


with open('output/browser.json', encoding='utf-8') as f:
    browser_data = json.load(f)

all_results = {}
for domain, site in raw.items():
    if 'error' in site:
        continue

    sources = [detect_scripts(site), detect_dict(site, 'headers'), detect_dict(site, 'meta'),
               detect_dict(site, 'cookies'), detect_html(site)]
    browser_site = browser_data.get(domain)
    if browser_site and 'error' not in browser_site:
        sources.append(detect_dict(browser_site, 'js'))
        sources.append(detect_scripts({'scripts': browser_site['requests']}))
        sources.append(detect_html({'html': browser_site['html']}))

    found = merge(*sources)
    all_results[domain] = apply_implies(found)

unique_technologies = set()
for domain in all_results:
    techs = all_results[domain]
    for tech_name in techs:

        unique_technologies.add(tech_name)

with open('output/technologies.json', 'w', encoding='utf-8') as f:
    json.dump(all_results, f, indent=2, ensure_ascii=False)

with open('output/unique_technologies.json', 'w', encoding='utf-8') as f:
    json.dump(sorted(unique_technologies), f, indent=2, ensure_ascii=False)

print(f"{'-' * 8} Unique techs: {len(unique_technologies)} {'-' * 8}")
print(f"{'-' * 8} All results: {len(all_results)} {'-' * 8}")
print(f"{'-' * 8} Elementor {'-' * 8}")
print(all_results['avocatalinamanciu.ro']['Elementor'])
print(f"{'-' * 8} jQuery {'-' * 8}")
print(all_results['avocatalinamanciu.ro']['jQuery'])
