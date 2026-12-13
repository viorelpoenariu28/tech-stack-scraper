from playwright.sync_api import sync_playwright
import json
from rules import load_technologies, as_list

JS_CHECK = """
(paths) => {
    const found = {};
    for (const path of paths) {
        try {
            let obj = window;
            let ok = true;
            for (const part of path.split('.')) {
                if (obj !== null && obj !== undefined && part in Object(obj)) {
                    obj = obj[part];
                } else {
                    ok = false;
                    break;
                }
            }
            if (ok) {
                found[path] = (typeof obj === 'string' || typeof obj === 'number') ? String(obj) : '';
            }
        } catch (e) {}
    }
    return found;
}
"""

DOM_CHECK = """
(queries) => {
    const found = {};
    for (const q of queries) {
        let el;
        try { el = document.querySelector(q.selector); } catch (e) { continue; }
        if (!el) continue;
        const attributes = {};
        for (const a of q.attributes) {
            const v = el.getAttribute(a);
            if (v !== null) attributes[a] = v;
        }
        const properties = {};
        for (const p of q.properties) {
            try {
                if (p in el) {
                    const v = el[p];
                    properties[p] = (typeof v === 'string' || typeof v === 'number') ? String(v) : '';
                }
            } catch (e) {}
        }
        found[q.selector] = {
            text: (el.textContent || '').slice(0, 500),
            attributes: attributes,
            properties: properties,
        };
    }
    return found;
}
"""

technologies = load_technologies()
js_paths = set()
for rule in technologies.values():
    for path in rule.get('js', {}):
        js_paths.add(path)
js_paths = list(js_paths)
dom_queries = {}

for rule in technologies.values():
    dom = rule.get('dom')
    if not dom:
        continue

    if isinstance(dom, (list, str)):
        for selector in as_list(dom):
            dom_queries.setdefault(selector, {'attributes': set(), 'properties': set()})
    else:
        for selector, checks in dom.items():
            q = dom_queries.setdefault(selector, {'attributes': set(), 'properties': set()})
            q['attributes'].update(checks.get('attributes', {}).keys())
            q['properties'].update(checks.get('properties', {}).keys())

dom_list = [{'selector': s, 'attributes': list(q['attributes']), 'properties': list(q['properties'])}
            for s, q in dom_queries.items()]
print(len(dom_list))

with open('output/raw.json', encoding='utf-8') as f:
    raw = json.load(f)

browser_results = {}

with sync_playwright() as p:
    browser = p.chromium.launch()

    for domain, site in raw.items():

        if 'error' in site:
            continue

        print('browser:', domain)
        page = browser.new_page()
        requests = []
        page.on('request', lambda req: requests.append(req.url))

        try:

            page.goto(site['final_url'], timeout=20000, wait_until='load')
            js_found = page.evaluate(JS_CHECK, js_paths)
            dom_found = page.evaluate(DOM_CHECK, dom_list)
            browser_results[domain] = {
                'requests': requests,
                'js': js_found,
                'dom' : dom_found,
                'html': page.content(),
            }
        except Exception as e:
            browser_results[domain] = {'error': repr(e)}

        page.close()

    browser.close()

with open('output/browser.json', 'w', encoding='utf-8') as f:
    json.dump(browser_results, f, indent=2, ensure_ascii=False)

print(len(browser_results))
print(browser_results['avocatalinamanciu.ro'].get('dom'))
print(sum(1 for v in browser_results.values() if 'error' in v))