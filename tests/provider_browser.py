"""Smoke-test a public comparison, including retained data when an API rejects access."""
from pathlib import Path
import os
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SLUG = 'riverpulse'
PATH = 'norway'
BASE = ROOT / 'dist'
URL = 'https://coolcode.ca/' + SLUG + '/'
LIVE = os.environ.get('LIVE') == '1'


def navigate(route):
    path = urlparse(route.request.url).path
    if not path.startswith('/'+SLUG+'/'):
        return route.abort()
    file = BASE / path[len(SLUG)+2:]
    if path.endswith('/'):
        file /= 'index.html'
    if file.is_file() and file.resolve().is_relative_to(BASE):
        return route.fulfill(path=file)
    return route.fulfill(status=404,body='Missing')


def exercise(browser, width):
    page = browser.new_page(viewport={'width':width,'height':900}, ignore_https_errors=False)
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    if not LIVE:
        page.route('**/*', navigate)
    else:
        page.route('**/assets/tool-metrics.js*', lambda route: route.abort())
    page.goto(URL + PATH + '/', wait_until='domcontentloaded')
    page.wait_for_selector('#panel:visible')
    assert page.locator('#trace path').count() == 2
    print(width, page.locator('#coverage').inner_text(), page.locator('#when').inner_text())
    assert page.locator('tbody tr').count() == 366
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    first = page.locator('#cursor').input_value()
    page.locator('#cursor').press('Home')
    assert page.locator('#cursor').input_value() == '0'
    page.locator('#forward').click()
    assert page.locator('#cursor').input_value() == '1'
    page.locator('#back').click()
    assert page.locator('#cursor').input_value() == '0'
    for name in ('peak', 'compare'):
        page.locator('#'+name).click()
        assert page.locator('#values strong').count() == 3
    page.locator('#latest').click()
    assert page.locator('#cursor').input_value() == first
    page.locator('summary').click()
    assert page.locator('tbody tr').first.is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('summary').click()
    if page.locator('#yearA').count():
        page.locator('#yearA').select_option(index=2)
        assert page.locator('#yearA').input_value() in page.locator('#peak').inner_text()
    if output := os.environ.get('PREVIEW_DIR'):
        page.screenshot(path=str(Path(output) / f'{SLUG}-{width}.png'), full_page=True)
    if not LIVE:
        def rejected(route):
            checks = json.loads((BASE / 'api-health.json').read_text())
            checks[0]['status'] = 'rejected'
            return route.fulfill(json=checks)
        page.route('**/api-health.json', rejected)
        page.reload()
        page.get_by_text('credential rejected', exact=False).first.wait_for()
        assert page.locator('#trace path').count() == 2
    else:
        print(page.locator('#health').inner_text())
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get('CHROME_BIN')) as browser:
            for width in (360, 1280):
                exercise(browser, width)
