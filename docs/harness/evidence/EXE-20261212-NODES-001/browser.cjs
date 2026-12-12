// Run from the harness root with Playwright available. CHROME optionally selects an installed browser.
const {chromium}=require('playwright');
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
(async()=>{
  const root=process.cwd(), project=require(path.join(root,"Work/project.json"));
  const wiki=process.argv[2] || path.join(root,"Wiki");
  const url=pathToFileURL(path.resolve(wiki,"index.html")).href;
  const audit=[];
  const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true});
  try {
    for (const width of [320,390,768,1440]) for (const js of [false,true]) {
      const page=await browser.newPage({viewport:{width,height:900},javaScriptEnabled:js,offline:true});
      page.setDefaultTimeout(3800);
      const errors=[];
      page.on("pageerror",error=>errors.push(error.message));
      page.on("request",req=>{if(!req.url().startsWith("file:")) errors.push(req.url())});
      await page.goto(url);
      const $=s=>page.locator(s);
      const click=async s=>$(s).first().click();
      const active=async id=>{
        assert(await $('[data-focus="'+id+'"]').isVisible(),id+' at '+page.url());
        assert.equal(await $('.nm-focus:visible').count(),1);
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      };
      await click('a[href="objects.html#node-map"]');
      await active("REQ");
      assert.equal(await $('.nm-choice:visible').count(),6);
      assert.equal(await $("#node-search").isVisible(),js);
      const entries=project.objects;
      assert.equal(await $(".nm-obj").count(),entries.length);
      assert.equal(await $(".nm-edge").count(),project.relations.length*2);
      let visits=0, edges=0;
      for(const o of entries){
        await click('[data-type="'+o.type+'"]');
        await click('#node-'+o.id);
        await active(o.id);
        if(js) await page.waitForFunction(title=>document.querySelector('#node-route').textContent.includes(title),o.title);
        await click('.nm-focus:visible a[href="#'+o.id+'-proof"]');
        assert(await $('#'+o.id+'-proof').isVisible());
        await click('#'+o.id+' a[href="#node-'+o.id+'"]');
        await active(o.id);
        await click('.nm-focus:visible a[href="#'+o.id+'"]');
        assert(await $('#'+o.id+' .hero').isVisible());
        await page.goBack();
        await active(o.id);
        visits++;
        for(const [index,[a,,b]] of project.relations.entries()){
          if(a!==o.id && b!==o.id) continue;
          await click('.nm-focus:visible [data-edge="'+index+'"]');
          await active(a===o.id?b:a);
          await page.goBack();
          await active(o.id);
          edges++;
        }
      }
      await click('.nm-docs summary');
      assert(await $('[data-doc="REPORT.ko.md"]').isVisible());
      if(js) {
        await page.keyboard.press('/');
        assert.equal(await page.evaluate(()=>document.activeElement.id),"node-search");
        await page.keyboard.insertText('notfoundexample');
        assert.equal(await $("#node-results a").count(),0);
        await page.keyboard.press('Escape');
        await page.keyboard.insertText('REPORT.ko');
        assert.equal(await $('#node-results a').first().getAttribute("href"),'REPORT.ko.md');
        await page.keyboard.press('Escape');
        await page.keyboard.insertText('노드맵');
        await page.keyboard.press('ArrowDown');
        await page.keyboard.press('Enter');
        await page.waitForURL(/#node-REQ$/);
        await active('REQ');
        await $('.nm-root').focus();
        for (const key of ['ArrowRight','ArrowDown','ArrowRight','ArrowRight'])
          await page.keyboard.press(key);
        await active("TASK");
        assert.equal(await page.evaluate(()=>document.activeElement.hash),'#TASK');
        await page.keyboard.press('ArrowLeft');
        assert.equal(await page.evaluate(()=>document.activeElement.id),'node-TASK');
        await click(".nm-docs summary");
        await click('[data-type="Module"]');
        if(width===1440 || width===390) {
          await page.setViewportSize({width,height:width===390?2300:1250});
          await $('#node-map').screenshot({path:path.join(__dirname,'map-'+width+'.png')});
        }
      }
      assert.deepEqual(errors,[]);
      assert.equal(edges,project.relations.length*2);
      audit.push({width,js,visits,edges,overflow:false,errors,back:true,proof:true,keyboardAndSearch:js});
      await page.close();
      console.log(width,js,visits,edges);
    }
    fs.writeFileSync(path.join(__dirname,'browser.json'),JSON.stringify(audit,null,2)+'\n');
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
