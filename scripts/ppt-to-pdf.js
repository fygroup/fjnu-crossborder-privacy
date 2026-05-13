const puppeteer = require('puppeteer');
const path = require('path');

(async () => {
  const browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const pptPath = path.resolve(__dirname, '../ppt/答辩PPT.html');
  await page.goto('file://' + pptPath, { waitUntil: 'networkidle2' });

  // Wait for reveal.js to initialize
  await new Promise(r => setTimeout(r, 2000));

  const outputPath = path.resolve(__dirname, '../ppt/答辩PPT.pdf');
  await page.pdf({
    path: outputPath,
    width: '1280px',
    height: '720px',
    printBackground: true,
    preferCSSPageSize: false
  });

  await browser.close();
  console.log('PDF saved to:', outputPath);
})();
