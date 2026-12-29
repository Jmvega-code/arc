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
      const name = url.pathname.slice('/arc/'.length) || 'index.html';
      const file = path.join(dir, decodeURIComponent(name));
      if (url.href.startsWith(site) && !name.includes('..') && fs.existsSync(file)) return route.fulfill({path: file});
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
    // Tiro: cada stage de los datos publicados se abre, con su foto y su plano.
    const tiro = JSON.parse(fs.readFileSync(path.join(dir, 'tiro.json'), 'utf8'));
    await page.locator('[data-act="page:target"]').first().click();
    await page.locator('#acexr [data-page="catalog"]').click();
    const stages = [...new Set(tiro.days.flatMap(d => d.best).filter(b => !b.match_total).map(b => b.challenge))];
    assert.ok(stages.length > 0, 'Sin resultados de tiro');
    for (const name of stages) {
      const modal = page.locator('#acexr dialog[open]');
      await page.locator('#acexr #find').fill(name.trim());
      await page.locator('#acexr .tile').filter({has: page.getByText(name.trim(), {exact: true})}).first().click();
      if (tiro.stage_tips[name]) assert.ok(await modal.locator('.coach').count() > 0, 'Sin consejos: ' + name);
      if (tiro.photos[name.trim()]) {
        await modal.locator('[data-modal=photo]').click();
        const photo = modal.locator('.photo-full');
        await photo.evaluate(i => i.decode());
        assert.ok(await photo.evaluate(i => i.naturalWidth > 300), 'Foto rota: ' + name);
      }
      if (tiro.stage_maps[name]) {
        await modal.locator('[data-modal=map]').click();
        assert.ok(!/NaN|undefined/.test(await modal.locator('.map-svg').evaluate(e => e.outerHTML)), 'Plano roto: ' + name);
      }
      assert.ok(await modal.evaluate(e => e.scrollWidth <= e.clientWidth + 1), 'Desbordamiento: ' + name);
      await modal.locator('[data-close]').first().click();
    }
    assert.deepEqual(errors, []);
    assert.deepEqual(missing, []);
    console.log(`Arc abre bien, con su historial y ${stages.length} stages de tiro, sin errores.`);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exit(1); });
