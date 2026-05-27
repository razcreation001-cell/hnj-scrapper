"""HajiNaji scraper — runs on GitHub Actions."""
import urllib.request, ssl, re, json, os, time, zipfile

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Linux; Android 14; 23021RAA2Y) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8',
    'Accept-Language': 'gu-IN,gu;q=0.9,en;q=0.8',
    'Connection': 'close',
}

OUTPUT = 'hajinaji_output'
os.makedirs(f'{OUTPUT}/quran', exist_ok=True)
os.makedirs(f'{OUTPUT}/other', exist_ok=True)

def fetch(url, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            r = urllib.request.urlopen(req, context=ctx, timeout=20)
            return r.read().decode('utf-8', errors='replace')
        except Exception as e:
            print(f'  attempt {attempt+1} fail: {e}')
            if attempt < retries - 1:
                time.sleep(4)
    return None

# --- Test first ---
import socket
ext = urllib.request.urlopen('https://api.ipify.org', timeout=8).read().decode()
print(f'External IP: {ext}')

print('Testing HajiNaji...')
test = fetch('https://web.hajinaji.com/')
if not test or len(test) < 10000:
    print(f'BLOCKED — size={len(test)//1024 if test else 0}KB. Stopping.')
    with open(f'{OUTPUT}/BLOCKED.txt', 'w') as f:
        f.write(f'IP {ext} is blocked by HajiNaji\n')
    exit(0)

print(f'SUCCESS: {len(test)//1024}KB — starting full scrape')

# --- Quran list ---
quran_html = fetch('https://web.hajinaji.com/quran')
with open(f'{OUTPUT}/quran_list.html', 'w') as f:
    f.write(quran_html or '')

surah_tokens = re.findall(
    r'https://web\.hajinaji\.com/quran-details\?surahId=([A-Za-z0-9+/=%-]+)',
    quran_html or ''
)
surah_tokens = list(dict.fromkeys(surah_tokens))
print(f'Surah tokens: {len(surah_tokens)}')

# Save tokens
with open(f'{OUTPUT}/surah_tokens.json', 'w') as f:
    json.dump(surah_tokens, f)

# --- Scrape 114 surahs ---
scraped, failed = 0, []
for i in range(1, 115):
    out = f'{OUTPUT}/quran/surah_{i:03d}.html'
    if os.path.exists(out):
        scraped += 1
        continue

    if surah_tokens and i-1 < len(surah_tokens):
        url = f'https://web.hajinaji.com/quran-details?surahId={surah_tokens[i-1]}'
    else:
        url = f'https://web.hajinaji.com/quran-details?surahId={i}'

    html = fetch(url)
    if html and len(html) > 30000:
        with open(out, 'w') as f:
            f.write(html)
        has_gu = bool(re.search(r'[઀-૿]{5,}', html))
        has_ar = bool(re.search(r'[؀-ۿ]{5,}', html))
        print(f'[{i:3d}/114] {len(html)//1024}KB GU={has_gu} AR={has_ar}')
        scraped += 1
    else:
        print(f'[{i:3d}/114] FAIL')
        failed.append(i)
    time.sleep(1.5)

print(f'Quran: {scraped} OK, {len(failed)} failed: {failed}')

# --- Other sections ---
for path in ['books', 'dua', 'duas', 'aamal', 'amaal', 'ziyarat', 'masail', 'audios', 'gallery']:
    html = fetch(f'https://web.hajinaji.com/{path}')
    if html and len(html) > 20000:
        with open(f'{OUTPUT}/other/{path}.html', 'w') as f:
            f.write(html)
        has_gu = bool(re.search(r'[઀-૿]{5,}', html))
        print(f'/{path}: {len(html)//1024}KB GU={has_gu}')

        # sub-links
        sub_links = re.findall(
            r'href=["\']https://web\.hajinaji\.com/' + re.escape(path) + r'/([^"\'?#]{2,60})["\']', html)
        sub_links = list(dict.fromkeys(sub_links))
        if sub_links:
            os.makedirs(f'{OUTPUT}/other/{path}', exist_ok=True)
            for sl in sub_links[:30]:
                sh = fetch(f'https://web.hajinaji.com/{path}/{sl}')
                if sh and len(sh) > 10000:
                    safe = re.sub(r'[^a-z0-9_-]', '_', sl.lower())[:40]
                    with open(f'{OUTPUT}/other/{path}/{safe}.html', 'w') as f:
                        f.write(sh)
                    print(f'  /{path}/{sl}: {len(sh)//1024}KB')
                time.sleep(1)
    else:
        print(f'/{path}: not available')
    time.sleep(1)

# --- Summary ---
quran_files = len([f for f in os.listdir(f'{OUTPUT}/quran') if f.endswith('.html')])
other_files = sum(len(fs) for _, _, fs in os.walk(f'{OUTPUT}/other'))
print(f'\nDone: {quran_files} surah files, {other_files} other files')
