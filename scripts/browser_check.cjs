const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const assert=require('node:assert/strict');const fs=require('node:fs/promises');const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});const page=await browser.newPage({viewport:{width:1440,height:1100},acceptDownloads:false});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const shots=path.resolve(__dirname,'../docs/screenshots');await fs.mkdir(shots,{recursive:true});
 try{
  await page.goto('http://127.0.0.1:8504');await page.getByRole('heading',{name:/Observe the scene/}).waitFor();await page.getByText(/Generated shapes contain no actual people/).waitFor();
  await page.getByRole('button',{name:'Run actual detector on synthetic test',exact:true}).click();await page.getByText(/Analysis completed within the stated bounds/).waitFor({timeout:60000});
  await page.getByText(/Last detector output · source: synthetic_geometry/).waitFor();await page.locator('[data-testid="stImage"]').first().waitFor();
  await page.setViewportSize({width:1440,height:1500});await page.screenshot({path:path.join(shots,'detection-desktop.png')});
  await page.getByRole('tab',{name:'Session history',exact:true}).click();await page.getByText(/Retains the most recent500/).waitFor();await page.locator('[role="tabpanel"]:visible [data-testid="stDataFrame"]').first().waitFor();await page.screenshot({path:path.join(shots,'history-desktop.png')});
  await page.getByRole('tab',{name:'Reports & methods',exact:true}).click();
  for(const [name,needle]of [['Download session CSV','synthetic_geometry'],['Download evidence JSON','weights_sha256']]){
   const pending=page.waitForEvent('download');await page.getByRole('button',{name,exact:true}).click();const dl=await pending;const response=await page.request.get(dl.url());assert(response.ok());assert((await response.text()).includes(needle));
  }
  await page.setViewportSize({width:390,height:844});await page.getByRole('tab',{name:'Detection desk',exact:true}).click();await page.evaluate(()=>{for(const e of document.querySelectorAll('*'))if(e.scrollTop)e.scrollTop=0;window.scrollTo(0,0)});await page.screenshot({path:path.join(shots,'detection-mobile.png')});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
  console.log(JSON.stringify({status:'passed',checks:['explicit-negative-synthetic-source','actual-native-detector-and-preview','history','csv-and-json-event-response-contents','mobile-no-overflow','no-page-errors'],screenshots:3,hardware_and_positive_people_accuracy:'not tested'}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
