const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

(async () => {
  const browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });

  const outputDir = path.join(__dirname, '../screenshots');
  if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

  // 1. Homepage
  await page.goto('http://localhost:3001', { waitUntil: 'networkidle2' });
  await page.screenshot({ path: path.join(outputDir, '01-homepage.png'), fullPage: false });
  console.log('Screenshot: 01-homepage');

  // 2. Click demo button and wait for results
  await page.click('#demoBtn');
  await new Promise(r => setTimeout(r, 3500));
  await page.screenshot({ path: path.join(outputDir, '02-results.png'), fullPage: false });
  console.log('Screenshot: 02-results');

  // 3. Scroll to metrics
  await page.evaluate(() => window.scrollBy(0, 600));
  await new Promise(r => setTimeout(r, 500));
  await page.screenshot({ path: path.join(outputDir, '03-metrics.png'), fullPage: false });
  console.log('Screenshot: 03-metrics');

  // 4. Scroll to legal analysis
  await page.evaluate(() => window.scrollBy(0, 700));
  await new Promise(r => setTimeout(r, 500));
  await page.screenshot({ path: path.join(outputDir, '04-legal-analysis.png'), fullPage: false });
  console.log('Screenshot: 04-legal-analysis');

  // 5. Scroll to report section
  await page.evaluate(() => window.scrollBy(0, 800));
  await new Promise(r => setTimeout(r, 500));
  await page.screenshot({ path: path.join(outputDir, '05-report.png'), fullPage: false });
  console.log('Screenshot: 05-report');

  // 6. Full page screenshot
  await page.goto('http://localhost:3001', { waitUntil: 'networkidle2' });
  await page.click('#demoBtn');
  await new Promise(r => setTimeout(r, 3500));
  await page.screenshot({ path: path.join(outputDir, '06-fullpage.png'), fullPage: true });
  console.log('Screenshot: 06-fullpage');

  await browser.close();
  console.log('All screenshots saved to:', outputDir);
})();
