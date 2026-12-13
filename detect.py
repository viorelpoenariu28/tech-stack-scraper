import json
import re
from rules import load_technologies, as_list

technologies = load_technologies()

with open('output/raw.json', encoding='utf-8') as f:
    raw = json.load(f)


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

def match_value(pattern, value):
    for p in as_list(pattern):
        regex, tags = split_pattern(p)
        if regex == '':
            return True, None
        try:
            m = re.search(regex, value, re.IGNORECASE)
        except re.error:
            continue
        if m:
            return True, get_version(m, tags)
    return False, None

def detect_list(site, data_key, rule_key):
    found = {}
    for tech_name, rule in technologies.items():
        if rule_key not in rule:
            continue
        for pattern in as_list(rule[rule_key]):
            regex, tags = split_pattern(pattern)
            for src in site[data_key]:
                try:
                    m = re.search(regex, src, re.IGNORECASE)
                except re.error:
                    continue
                if m:
                    found[tech_name] = {'proof': f'{rule_key}: {src}', 'version': get_version(m, tags)}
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

def detect_dns(dns_site):
    found = {}
    for tech_name, rule in technologies.items():
        if 'dns' not in rule:
            continue
        for rtype, pattern in rule['dns'].items():
            for record in dns_site.get(rtype, []):
                record = record.strip('"')
                ok, version = match_value(pattern, record)
                if ok:
                    found[tech_name] = {'proof': f'dns {rtype}: {record}', 'version': version}
    return found

def detect_dom(browser_site):
    found = {}
    dom_found = browser_site['dom']

    for tech_name, rule in technologies.items():
        dom = rule.get('dom')
        if not dom:
            continue

        if isinstance(dom, (list, str)):
            for selector in as_list(dom):
                if selector in dom_found:
                    found[tech_name] = {'proof': f'dom: {selector}', 'version': None}
            continue

        for selector, checks in dom.items():
            if selector not in dom_found:
                continue
            el = dom_found[selector]

            if 'exists' in checks:
                found[tech_name] = {'proof': f'dom: {selector}', 'version': None}

            if 'text' in checks:
                ok, version = match_value(checks['text'], el['text'])
                if ok:
                    found[tech_name] = {'proof': f'dom: {selector} (text)', 'version': version}

            for kind in ['attributes', 'properties']:
                for name, pattern in checks.get(kind, {}).items():
                    if name not in el[kind]:
                        continue
                    ok, version = match_value(pattern, el[kind][name])
                    if ok:
                        found[tech_name] = {'proof': f'dom: {selector} [{name}={el[kind][name][:100]}]',
                                            'version': version}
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

with open('output/dns.json', encoding='utf-8') as f:
    dns_data = json.load(f)

all_results = {}
for domain, site in raw.items():
    sources = []

    if 'error' not in site:
        sources.extend([detect_list(site, 'scripts', 'scriptSrc'),
               detect_list({'urls': [site['final_url']]}, 'urls', 'url'),
               detect_dict(site, 'headers'), detect_dict(site, 'meta'),
               detect_dict(site, 'cookies'), detect_html(site)])

    browser_site = browser_data.get(domain)
    if browser_site and 'error' not in browser_site:
        sources.extend([
            detect_dict(browser_site, 'js'),
            detect_list(browser_site, 'requests', 'scriptSrc'),
            detect_list(browser_site, 'requests', 'xhr'),
            detect_html({'html': browser_site['html']}),
            detect_dom(browser_site),
        ])

    dns_site = dns_data.get(domain)
    if dns_site:
        sources.append(detect_dns(dns_site))

    all_results[domain] = apply_implies(merge(*sources))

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
only_dom = set()
for techs in all_results.values():
    for name, info in techs.items():
        if all(e.startswith('dom:') for e in info['evidence']):
            only_dom.add(name)
print(len(only_dom))
print(sorted(only_dom))
for name in ['WordPress Multisite', 'NightsBridge', 'Astro']:
    for domain, techs in all_results.items():
        if name in techs:
            print(name, '|', domain, '|', techs[name]['evidence'])
only_dns = set()
for techs in all_results.values():
    for name, info in techs.items():
        if all(e.startswith('dns') for e in info['evidence']):
            only_dns.add(name)
print(len(only_dns))
print(sorted(only_dns))