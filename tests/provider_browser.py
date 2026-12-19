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


def exercise_nsw(browser, width):
    page = browser.new_page(viewport={'width':width,'height':900})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    if not LIVE:
        page.route('**/*', navigate)
    else:
        page.route('**/assets/tool-metrics.js*', lambda route: route.abort())
    page.goto(URL + 'nsw/', wait_until='domcontentloaded')
    page.wait_for_selector('#panel:visible')
    print(width, page.locator('#health').inner_text(), page.locator('#comparison').inner_text())
    assert page.locator('#sites article').count() == 3
    assert page.locator('#sites button').count() == 36
    assert page.locator('tbody tr').count() == 72
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    newest = page.locator('#month').input_value()
    page.locator('#sites button').first.click()
    assert page.locator('#month').input_value() == '0'
    assert page.locator('#back').is_disabled()
    page.locator('#forward').click()
    assert page.locator('#month').input_value() == '1'
    page.locator('#back').click()
    page.locator('#month').select_option(index=5)
    assert page.locator('#sites button[aria-pressed=true]').count() == 3
    page.locator('#volume').click()
    assert page.locator('#month').input_value() == '5'
    assert ' ML' in page.locator('#scale').inner_text()
    page.locator('#percent').click()
    page.locator('#latest').click()
    assert page.locator('#month').input_value() == newest
    assert '%' in page.locator('#comparison').inner_text()
    page.locator('summary').click()
    assert page.locator('tbody tr').first.is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    if not LIVE:
        def rejected(route):
            checks = json.loads((BASE / 'api-health.json').read_text())
            for row in checks:
                if row['key'].startswith('NSW_WATER_'):
                    row['status'] = 'rejected'
            return route.fulfill(json=checks)
        page.route('**/api-health.json', rejected)
        page.reload()
        page.get_by_text('credential rejected', exact=False).first.wait_for()
        assert page.locator('#panel').is_visible()
        page.route('**/nsw.json', lambda route: route.fulfill(status=503))
        page.reload()
        page.get_by_text('Monthly data unavailable', exact=False).first.wait_for()
        assert not page.locator('#panel').is_visible()
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get('CHROME_BIN')) as browser:
            for width in (360, 1280):
                exercise(browser, width)
                exercise_nsw(browser, width)
