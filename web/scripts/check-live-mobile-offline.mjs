import assert from 'node:assert/strict';
import { chromium, devices } from 'playwright-core';

const baseUrl = 'https://patriciofigueroa.github.io/mapa-errores-m1/';
const mobile = devices['iPhone 13'];
assert.ok(mobile, 'Playwright device profile "iPhone 13" is unavailable');

const browser = await chromium.launch({ channel: 'chrome', args: ['--disable-gpu'] });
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
  return 'five questions completed; result screen loaded';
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
  console.log('Service worker controls the mobile context');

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
