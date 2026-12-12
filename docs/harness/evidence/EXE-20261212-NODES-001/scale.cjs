const {chromium}=require('playwright');
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require("node:url"),assert=require("node:assert/strict");
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true});
try{
const records=[];
for(const width of [390,1440]) for (const js of [true,false]){
 const page=await browser.newPage({viewport:{width,height:860},javaScriptEnabled:js,offline:true});
 const link=pathToFileURL(path.resolve(process.argv[2],'objects.html')).href;
 await page.goto(link+(js?'#node-map':'#node-EXTRA-98'));
 if(js){
   await page.locator('#node-search').fill('추가항목98');
   await page.keyboard.press('Enter');
   await page.waitForURL(/#node-EXTRA-98$/);
 }
 const isReachable=await page.locator('#node-EXTRA-98').evaluate(el=>{
    let r=el.getBoundingClientRect(),parent=el.parentElement.getBoundingClientRect();
    return r.top>=parent.top-1 && r.bottom<parent.bottom+1;
 });
 assert(isReachable);
 assert(await page.locator('[data-focus="EXTRA-98"]').isVisible());
 await page.locator('[data-focus="EXTRA-98"] .nm-edge').click();
 assert(await page.locator('[data-focus="MOD"]').isVisible());
 await page.locator('.nm-docs summary').click();
 assert.equal(await page.locator('[data-doc]').count(),105);
 records.push({width,js,target:"EXTRA-98",returnLink:"MOD",objectInBounds:isReachable,docs:105});
 await page.close();
}
fs.writeFileSync(path.resolve(__dirname,'large-browser.json'),JSON.stringify(records,null,2));
console.log(records)
} finally {await browser.close()}
})();
