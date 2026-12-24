// node tests/smoke.cjs con Playwright y Chromium. Abre _site como lo sirve Pages, sin red.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');

const dir = path.resolve(__dirname, '..', '_site');
const site = 'https://jmvega-code.github.io/arc/';

(async () => {
  // En el Mac, sin el Chromium de Playwright, usa Chrome.
  const browser = await chromium.launch().catch(() => chromium.launch({channel: 'chrome'}));
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}, locale: 'es-ES', timezoneId: 'America/Los_Angeles'});
    const errors = [], missing = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      // Los datos de tiro son de otra web: aquí se prueba que Arc funciona aunque falten.
      if (url.pathname.startsWith('/ACEXR/')) return route.abort();
      const name = url.pathname.slice('/arc/'.length) || 'index.html';
      const file = path.join(dir, path.basename(name));
      if (url.href.startsWith(site) && fs.existsSync(file)) return route.fulfill({path: file});
      missing.push(url.href);
      return route.fulfill({status: 404});
    });
    await page.goto(site);
    for (const tab of ['week', 'target', 'home']) {
      await page.locator(`[data-act="page:${tab}"]`).first().click();
      const text = await page.evaluate(() => document.body.innerText);
      assert.ok(text.length > 100, 'Pantalla vacía: ' + tab);
      assert.ok(!/undefined|NaN|\[object/.test(text), 'Texto roto: ' + tab);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'Desbordamiento: ' + tab);
    }
    assert.ok(await page.evaluate(() => ARC_DATA.sesiones.length > 0), 'Sin historial');
    assert.deepEqual(errors, []);
    assert.deepEqual(missing, []);
    console.log('Arc abre bien, con su historial y sin errores.');
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exit(1); });
