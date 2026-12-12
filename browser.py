from playwright.sync_api import sync_playwright
import json
from rules import load_technologies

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

js_paths = set()
for rule in load_technologies().values():
    for path in rule.get('js', {}):
        js_paths.add(path)
js_paths =list(js_paths)
print(len(js_paths))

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
            browser_results[domain] = {
                'requests': requests,
                'js': js_found,
                'html': page.content(),
            }
        except Exception as e:
            browser_results[domain] = {'error': repr(e)}

        page.close()

    browser.close()

with open('output/browser.json', 'w', encoding='utf-8') as f:
    json.dump(browser_results, f, indent=2, ensure_ascii=False)

print(len(browser_results))
print(sum(1 for v in browser_results.values() if 'error' in v))