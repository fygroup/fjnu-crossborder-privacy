const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

(async () => {
  const browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });

  const outputDir = path.join(__dirname, '../../screenshots');
  if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

  // 1. Homepage
  await page.goto('http://localhost:3001', { waitUntil: 'networkidle2' });
  await page.screenshot({ path: path.join(outputDir, '01-homepage.png'), fullPage: false });
  console.log('Screenshot: homepage');

  // 2. Click demo button and wait for results
  await page.click('#demoBtn');
  await new Promise(r => setTimeout(r, 3500));
  await page.screenshot({ path: path.join(outputDir, '02-results.png'), fullPage: false });
  console.log('Screenshot: results');

  // 3. Scroll to see more results
  await page.evaluate(() => window.scrollBy(0, 600));
  await new Promise(r => setTimeout(r, 500));
  await page.screenshot({ path: path.join(outputDir, '03-metrics.png'), fullPage: false });
  console.log('Screenshot: metrics');

  await browser.close();
  console.log('All screenshots saved to:', outputDir);
})();
