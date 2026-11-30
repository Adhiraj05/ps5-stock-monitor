import os, json, smtplib, ssl
from pathlib import Path
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

URL = 'https://direct.playstation.com/en-us/hardware/ps5'
STATE = Path('stock_state.json')

def send(subject, body):
    sender = os.environ['SMTP_USER']
    recipients = [x.strip() for x in os.environ['ALERT_RECIPIENTS'].split(',') if x.strip()]
    msg = EmailMessage()
    msg['From'], msg['To'], msg['Subject'] = sender, ', '.join(recipients), subject
    msg.set_content(body)
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context(), timeout=30) as smtp:
        smtp.login(sender, os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)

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
        send('PS5 monitor: test email', 'Email delivery is configured. This is not a restock alert.')
        return
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    current = scan()
    print(json.dumps(current, indent=2))
    alerts = [r for k,r in current.items() if r['status']=='available' and previous.get(k,{}).get('status')!='available']
    if alerts:
        send('PS5 RESTOCK ALERT - PlayStation Direct', '\n\n'.join(f"{r['name']}\n{r['url']}" for r in alerts) + '\n\nAvailability may change before checkout.')
    for k,r in current.items():
        if r['status'] != 'unknown': previous[k] = r
    STATE.write_text(json.dumps(previous, indent=2, sort_keys=True)+'\n')

if __name__ == '__main__': main()
