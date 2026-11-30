import os, json, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = 'https://direct.playstation.com/en-us/hardware/ps5'
STATE = Path('stock_state.json')
# ntfy.sh push topic. Subscribe to this exact topic in the ntfy app to get alerts.
# Override with the NTFY_TOPIC repo secret if you want a private one.
TOPIC = os.environ.get('NTFY_TOPIC', '').strip() or 'ps5-restock-adhiraj-9f3k2q7x'

def notify(title, body, priority='default'):
    req = urllib.request.Request(
        f'https://ntfy.sh/{TOPIC}',
        data=body.encode('utf-8'),
        headers={'Title': title, 'Priority': priority, 'Tags': 'video_game'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()

def scan():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale='en-US')
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        page.locator('a[href*="/product/"]').first.wait_for(timeout=30000)
        page.wait_for_timeout(5000)
        rows = page.evaluate('''() => {
          const out = [];
          for (const a of document.querySelectorAll('a[href*="/product/"]')) {
            if (!a.getClientRects().length) continue;
            const url = new URL(a.href); url.search = ''; url.hash = '';
            if (!/ps5|playstation-5/i.test(url.pathname) || /controller|cover|headset|stand|charging|remote|disc-drive/i.test(url.pathname)) continue;
            for (let e=a; e && e!==document.body; e=e.parentElement) {
              const links = new Set([...e.querySelectorAll('a[href*="/product/"]')].map(x=>new URL(x.href).pathname));
              if (links.size>1) break;
              const text = e.innerText || '';
              const unavailable = /currently unavailable|out of stock|sold out|coming soon|notify me/i.test(text);
              const controls = [...e.querySelectorAll('button,a,[role="button"]')].filter(b=>b.getClientRects().length && !b.disabled && b.getAttribute('aria-disabled')!=='true');
              const available = controls.some(b=>/^(add to cart|buy now|add to basket)$/i.test((b.innerText||'').trim()));
              if (unavailable || available) {
                out.push({url:url.href, name:(e.querySelector('h2,h3,h4')?.innerText || url.pathname.split('/').pop()), status:unavailable && available?'unknown':unavailable?'unavailable':'available'}); break;
              }
            }
          }
          return out;
        }''')
        browser.close()
    result = {}
    for row in rows:
        key = row['url']
        if key in result and result[key]['status'] != row['status']:
            row['status'] = 'unknown'
        result[key] = row
    if not result or not any(r['status'] != 'unknown' for r in result.values()):
        raise RuntimeError('No reliable stock controls found; page layout or access may have changed. No alerts sent.')
    return result

def main():
    if os.getenv('TEST_EMAIL') == 'true':
        notify('PS5 monitor: test', 'Push notifications are working. This is not a restock alert.')
        print('Sent test notification to ntfy topic:', TOPIC)
        return
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    current = scan()
    print(json.dumps(current, indent=2))
    alerts = [r for k,r in current.items() if r['status']=='available' and previous.get(k,{}).get('status')!='available']
    if alerts:
        notify('PS5 RESTOCK - PlayStation Direct',
               '\n\n'.join(f"{r['name']}\n{r['url']}" for r in alerts) + '\n\nAvailability may change before checkout.',
               priority='urgent')
    for k,r in current.items():
        if r['status'] != 'unknown': previous[k] = r
    STATE.write_text(json.dumps(previous, indent=2, sort_keys=True)+'\n')

if __name__ == '__main__': main()
