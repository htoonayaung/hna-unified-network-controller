/* Optional browser QA in approved isolated runtime with Playwright installed.
 * Run against localhost only; no production or external target. */
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const token=process.env.HNA_MVP_TOKEN;
if(!token)throw Error("Set local test token in environment");
const port=Number(process.env.HNA_TEST_PORT||8080);
if(!Number.isInteger(port)||port<1||port>65535)throw Error("Invalid test port");
const url="http://127.0.0.1:"+port;
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1080}});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.goto(url);
  await page.locator("#token").fill("wrong-token");
  await page.getByRole("button",{name:"Open controller"}).click();
  await page.locator("#login-error").getByText("Valid offline access token required").waitFor();
  await page.locator("#token").fill(token);
  await page.getByRole("button",{name:"Open controller"}).click();
  await page.getByRole("heading",{name:"Network overview"}).waitFor();
  assert.equal(await page.locator("#topology .node").count(),10);
  assert.equal(await page.locator("#topology .edge").count(),18);
  assert.equal(await page.locator("#tunnels tr").count(),5);
  await page.getByRole("button",{name:"Inspect R5",exact:true}).click();
  await page.locator("#device-detail").getByText("P / Core",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Calculate candidate paths"}).click();
  await page.locator("#result").getByText("Primary · FEASIBLE",{exact:true}).waitFor();
  await page.locator("#result").getByText("Backup · FEASIBLE",{exact:true}).waitFor();
  assert.ok(await page.locator("#topology .path-primary").count()>0);
  assert.ok(await page.locator("#topology .path-backup").count()>0);
  await page.locator("#bandwidth").fill("200");
  await page.getByRole("button",{name:"Calculate candidate paths"}).click();
  await page.locator("#result").getByText("Primary · NO_FEASIBLE_PATH",{exact:true}).waitFor();
  assert.equal(await page.locator("#topology .path-primary").count(),0);
  await page.setViewportSize({width:390,height:844});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
  await page.getByRole("button",{name:"Lock",exact:true}).click();
  await page.getByRole("heading",{name:"Controller access"}).waitFor();
  assert.equal(await page.locator("#workspace").isVisible(),false);
  assert.deepEqual(errors,[]);
  console.log("Browser smoke PASS: auth, topology, inspector, real CSPF highlights, infeasible result, responsive layout, lock.");
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
