import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium, devices } from 'playwright-core';

const baseUrl = (process.env.MAPA_DEMO_URL ?? 'https://patriciofigueroa.github.io/mapa-errores-m1/').replace(/\/?$/, '/');
const mobile = devices['iPhone 13'];
assert.ok(mobile, 'Playwright device profile "iPhone 13" is unavailable');

const executablePath = process.env.MAPA_CHROMIUM_PATH;
const browser = await chromium.launch({
  ...(executablePath ? { executablePath } : { channel: 'chrome' }),
  args: ['--disable-gpu'],
});
const context = await browser.newContext({ ...mobile });
const page = await context.newPage();
page.setDefaultTimeout(20_000);

async function practice() {
  await page.goto(`${baseUrl}practicar`, { waitUntil: 'load' });
  await page.getByText('Todos los temas', { exact: false }).click();

  let answered = 0;
  while (answered < 5) {
    await page.locator('ion-radio:visible').first().click();
    answered += 1;
    const resultButton = page.getByRole('button', { name: 'Ver resultados', exact: true });
    if (await resultButton.isVisible()) {
      await resultButton.click();
      break;
    }
    await page.getByRole('button', { name: 'Siguiente', exact: true }).click();
  }

  assert.equal(answered, 5, 'Practice should contain five questions');
  await page.waitForURL('**/practicar/resultado', { timeout: 20_000 });
  await page.getByRole('heading', { name: 'Revisión de respuestas' }).waitFor();
  await page.getByRole('button', { name: 'Ver mi progreso', exact: true }).click();
  await page.waitForURL('**/practicar/progreso');
  await page.getByRole('heading', { name: 'Por error conceptual' }).waitFor();
  const answeredTotal = Number(await page.locator('.summary dd').first().innerText());
  assert.ok(answeredTotal >= answered, 'Progress should include the completed quiz');
  return 'five questions completed; result and progress screens loaded';
}

async function labelWithoutNetwork() {
  await page.goto(`${baseUrl}validar`, { waitUntil: 'load' });
  await page.getByLabel('Enunciado', { exact: true }).fill('¿Cuánto es $2+2$?');
  for (const [letter, value] of Object.entries({ A: '$4$', B: '$2$', C: '$8$', D: '$6$' })) {
    await page.getByLabel(`Alternativa ${letter}`, { exact: true }).fill(value);
  }
  await page.getByRole('combobox', { name: 'Alternativa correcta', exact: true }).selectOption('A');
  await page.getByRole('button', { name: 'Continuar a los juicios' }).click();
  await page.getByLabel('Juicio para B').selectOption('catalog');
  const entry = page.getByLabel('Error principal para B');
  const id = (await entry.locator('option').nth(1).getAttribute('value')) ?? '';
  assert.ok(id, 'Offline catalogue should furnish at least one label');
  await entry.selectOption(id);
  await page.getByLabel('Juicio para C').selectOption('ambiguous');
  await page.getByLabel('Juicio para D').selectOption('out_of_catalog');
  await page.getByRole('button', { name: 'Guardar revisión', exact: true }).click();
  await page.getByText('Revisión guardada en este navegador.', { exact: true }).waitFor();

  await page.reload({ waitUntil: 'load' });
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar etiquetas JSON' }).click();
  const file = await downloadPromise;
  const data = JSON.parse(await readFile(await file.path(), 'utf8'));
  assert.equal(data.source, 'teacher');
  assert.equal(data.questions.length, 1);
  assert.deepEqual(data.questions[0].labels, {
    B: { category: 'catalog', errors: [id] },
    C: { category: 'ambiguous', errors: [] },
    D: { category: 'out_of_catalog', errors: [] },
  });
  return 'three judgments saved and exported after an offline reload';
}

async function diagnose() {
  await page.goto(`${baseUrl}diagnosticar`, { waitUntil: 'load' });
  await page.getByRole('button', { name: 'Cargar ejemplo', exact: true }).click();
  await page.getByRole('button', { name: 'Cargar modelo', exact: true }).click();
  await Promise.race([
    page.getByRole('status').filter({ hasText: 'Modelo listo' }).waitFor({ timeout: 300_000 }),
    page.getByRole('alert').filter({ hasText: 'No se pudo cargar el modelo' }).waitFor({ timeout: 300_000 }).then(() => {
      throw new Error('Teacher UI reported model load failure');
    }),
  ]);
  await page.getByRole('button', { name: 'Diagnosticar', exact: true }).click();
  await page.getByRole('heading', { name: 'Hipótesis por alternativa' }).waitFor({ timeout: 60_000 });
  assert.equal(await page.locator('[data-distractor]').count(), 3, 'Diagnosis should show all three distractors');
  return 'model ready; diagnosis shown for three distractors';
}

try {
  await page.goto(baseUrl, { waitUntil: 'load' });
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, null, { timeout: 60_000 }).catch(async () => {
    await page.reload({ waitUntil: 'load' });
    await page.waitForFunction(() => navigator.serviceWorker.controller !== null, null, { timeout: 60_000 });
  });
  // Angular claims the page before its prefetch finishes. Inspect the cache so
  // the test never warms the catalogue by requesting it directly.
  const catalogUrl = `${baseUrl}assets/artifacts/catalog.json`;
  const prefetchDeadline = Date.now() + 60_000;
  let catalogCached = false;
  while (!catalogCached && Date.now() < prefetchDeadline) {
    catalogCached = await page.evaluate(async (url) => Boolean(await caches.match(url)), catalogUrl);
    if (!catalogCached) await delay(250);
  }
  assert.ok(catalogCached, 'The service worker should prefetch the catalogue');
  console.log('Service worker controls the mobile context and has prefetched the catalogue');

  await context.setOffline(true);
  console.log('Offline independent teacher labels:', await labelWithoutNetwork());
  await context.setOffline(false);
  console.log('Online practice:', await practice());
  console.log('Online teacher flow:', await diagnose());

  await context.setOffline(true);
  await page.goto(baseUrl, { waitUntil: 'load' });
  await page.reload({ waitUntil: 'load' });
  console.log('Offline reload:', (await page.getByRole('heading').first().innerText()).trim());
  console.log('Offline practice:', await practice());
  console.log('Offline teacher flow:', await diagnose());
  console.log('RESULT: PASS (mobile emulation; iPhone 13)');
} catch (error) {
  console.error('RESULT: FAIL', error);
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
