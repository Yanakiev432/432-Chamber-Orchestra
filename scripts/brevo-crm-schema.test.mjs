import test from "node:test";
import assert from "node:assert/strict";
import { folderName,listNames,attributes,createClient,readInventory,inspectInventory,
  audit,applySchema,summarize,validateReceipt } from "./brevo-crm-schema.mjs";

const complete=()=>({
  folders:[{id:7,name:folderName}],
  lists:listNames.map((name,i)=>({name,id:100+i,folderId:7})),
  attributes:attributes.map(x=>({...x,category:"normal"}))
});
const receipt=()=>({folder:{id:7,name:folderName},lists:listNames.map((name,i)=>({name,id:100+i}))});
function provider(inv=complete(),{fault=null}={}) {
  const calls=[];
  let id=1000;
  const request=async (url,options={})=>{
    const method=options.method??"GET";
    calls.push({url,method});
    if(fault) { const result=fault(url,options,calls); if(result!==undefined) return result; }
    if(url==="/account") return null;
    if(url==="/contacts/attributes") return {attributes:structuredClone(inv.attributes)};
    const m=/^\/contacts\/(folders|lists)\?limit=50&offset=(\d+)&sort=asc$/.exec(url);
    if(m){const rows=inv[m[1]];return {count:rows.length,[m[1]]:structuredClone(rows.slice(Number(m[2]),Number(m[2])+50))};}
    if(method==="POST"&&url==="/contacts/folders"){const row={id:++id,name:options.body.name};inv.folders.push(row);return {id:row.id};}
    if(method==="POST"&&url==="/contacts/lists"){const row={id:++id,...options.body};inv.lists.push(row);return {id:row.id};}
    if(method==="POST"&&url.startsWith("/contacts/attributes/normal/")){inv.attributes.push({name:url.split("/").at(-1),category:"normal",type:options.body.type});return null;}
    throw Error("unexpected request");
  };
  return {request,calls,inv};
}
const postCount=p=>p.calls.filter(x=>x.method==="POST").length;
test("canonical seven lists ten attributes unchanged",()=>{
  assert.equal(listNames.length,7);assert.equal(attributes.length,10);
  assert.equal(attributes.find(a=>a.name==="FIT_SCORE").type,"float");
});
test("complete historical account audit only GET",async()=>{
  const p=provider(), plan=await audit(p.request,validateReceipt(receipt()));
  assert.equal(plan.ready,true);assert.equal(summarize(plan).listsPresent,7);
  assert.equal(postCount(p),0);
});
test("pagination finds expected resources beyond first 50",async()=>{
  const inv=complete();inv.folders.unshift(...Array.from({length:60},(_,i)=>({id:1000+i,name:"other "+i})));
  inv.lists.unshift(...Array.from({length:60},(_,i)=>({id:2000+i,name:"other "+i,folderId:1000})));
  const p=provider(inv);assert.equal((await audit(p.request)).ready,true);
  assert.ok(p.calls.some(x=>x.url.includes("folders?limit=50&offset=50")));
  assert.ok(p.calls.some(x=>x.url.includes("lists?limit=50&offset=50")));
});
test("repeated page ID blocks",async()=>{
  const p=provider(complete(),{fault:(url)=>url.includes("folders?")?{count:2,folders:[{id:1,name:"a"},{id:1,name:"b"}]}:undefined});
  await assert.rejects(audit(p.request),/DUPLICATE_PAGE_ID/);
});
test("changing inventory count blocks",async()=>{
  const p=provider(complete(),{fault:(url)=>url.includes("folders?")?url.includes("offset=0&")?
    {count:51,folders:Array.from({length:50},(_,i)=>({id:i+1,name:"other"}))}:{count:52,folders:[{id:51,name:"other"}]}:undefined});
  await assert.rejects(audit(p.request),/INVENTORY_CHANGED/);
});
test("incomplete pagination blocks",async()=>{
  const p=provider(complete(),{fault:url=>url.includes("folders?")?{count:2,folders:[]}:undefined});
  await assert.rejects(audit(p.request),/INCOMPLETE_INVENTORY/);
});
test("unscoped list response blocks",async()=>{
  const p=provider(complete(),{fault:url=>url.includes("lists?")?{count:1,lists:[{id:1,name:"list"}]}:undefined});
  await assert.rejects(audit(p.request),/LIST_FOLDER_UNKNOWN/);
});
test("same-named list in another folder blocks instead of creating duplicate",async()=>{
  const inv=complete();inv.lists[0].folderId=8;const p=provider(inv);
  const a=await audit(p.request);assert.ok(a.conflicts.includes("LIST_OUTSIDE_FOLDER:"+listNames[0]));
  await assert.rejects(applySchema(p.request,{allowInitialSetup:true}),/SCHEMA_CONFLICT/);assert.equal(postCount(p),0);
});
test("duplicate folder blocks all mutations",async()=>{
  const inv=complete();inv.folders.push({id:8,name:folderName});const p=provider(inv);
  await assert.rejects(applySchema(p.request,{allowInitialSetup:true}),/SCHEMA_CONFLICT/);assert.equal(postCount(p),0);
});
test("duplicate list names block",async()=>{
  const inv=complete();inv.lists.push({...inv.lists[0],id:777});const p=provider(inv);
  assert.ok((await audit(p.request)).conflicts.includes("DUPLICATE_LIST:"+listNames[0]));
});
test("incorrect type/category blocks instead of overwriting",async()=>{
  const inv=complete();inv.attributes[0].type="float";inv.attributes[1].category="category";const p=provider(inv);
  await assert.rejects(applySchema(p.request,{allowInitialSetup:true}),/SCHEMA_CONFLICT/);
  assert.equal(postCount(p),0);
});
test("missing resources are not a successful audit",async()=>{
  const inv=complete();inv.attributes.pop();inv.lists.pop();const p=provider(inv);
  const result=summarize(await audit(p.request));assert.equal(result.status,"INCOMPLETE");assert.equal(result.missingLists.length,1);assert.equal(result.missingAttributes.length,1);
});
test("historical folder identity mismatch blocks",async()=>{
  const p=provider();const a=receipt();a.folder.id=999;
  await assert.rejects(applySchema(p.request,{receipt:validateReceipt(a)}),/SCHEMA_CONFLICT/);assert.equal(postCount(p),0);
});
test("historical list identity mismatch blocks",async()=>{
  const p=provider();const a=receipt();a.lists[0].id=999;
  await assert.rejects(applySchema(p.request,{receipt:validateReceipt(a)}),/SCHEMA_CONFLICT/);assert.equal(postCount(p),0);
});
test("invalid historical receipt rejected",()=>{
  const a=receipt();a.lists[1].id=a.lists[0].id;
  assert.throws(()=>validateReceipt(a),/RECEIPT_INVALID/);
});
test("new setup requires explicit confirmation",async()=>{
  const p=provider({folders:[],lists:[],attributes:[]});
  await assert.rejects(applySchema(p.request),/INITIAL_SETUP_CONFIRMATION_REQUIRED/);assert.equal(postCount(p),0);
});
test("initial setup creates exact resources and verifies final state",async()=>{
  const p=provider({folders:[],lists:[],attributes:[]});
  const result=await applySchema(p.request,{allowInitialSetup:true});
  assert.equal(result.lists.length,7);assert.equal(result.attributes.length,10);assert.equal(postCount(p),18);
  assert.equal((await audit(p.request,validateReceipt(result))).ready,true);
});
test("rerun complete setup creates nothing",async()=>{
  const p=provider();await applySchema(p.request,{receipt:validateReceipt(receipt())});assert.equal(postCount(p),0);
});
test("repair adds only missing compatible attribute",async()=>{
  const inv=complete();inv.attributes.pop();const p=provider(inv);
  const out=await applySchema(p.request,{receipt:validateReceipt(receipt())});
  assert.deepEqual(out.summary.created.attributes,["NOTES"]);assert.equal(postCount(p),1);
});
test("post-apply verification fails when remote does not persist",async()=>{
  const inv=complete();inv.attributes.pop();
  const p=provider(inv,{fault:(url,opts)=>opts.method==="POST"&&url.includes("/attributes/")?null:undefined});
  await assert.rejects(applySchema(p.request,{receipt:validateReceipt(receipt())}),/POST_APPLY_VERIFICATION_FAILED/);
});
test("authentication errors stop before writes",async()=>{
  const p=provider(complete(),{fault:url=>{if(url==="/account")throw Error("HTTP_401");}});
  await assert.rejects(applySchema(p.request,{allowInitialSetup:true}),/HTTP_401/);assert.equal(postCount(p),0);
});
test("client confines secret to fixed origin and refuses other endpoints/methods",async()=>{
  const observed=[];const key="synthetic-key";
  const request=createClient(key,async(url,opts)=>{observed.push({url,opts});return new Response("{}");});
  await request("/account");assert.equal(observed[0].url,"https://api.brevo.com/v3/account");
  assert.equal(observed[0].opts.redirect,"error");assert.equal(observed[0].opts.headers["api-key"],key);
  await assert.rejects(request("/contacts"),/ENDPOINT_DENIED/);
  await assert.rejects(request("/contacts/lists",{method:"DELETE"}),/ENDPOINT_DENIED/);
  await assert.rejects(request("/smtp/email",{method:"POST",body:{}}),/ENDPOINT_DENIED/);
  assert.equal(observed.length,1);
});
test("client never echoes provider error body",async()=>{
  const request=createClient("synthetic-key",async()=>new Response("private-example-data",{status:401}));
  await assert.rejects(request("/account"),e=>e.message==="HTTP_401");
});
test("client bounds response size",async()=>{
  const request=createClient("synthetic-key",async()=>new Response("x".repeat(2_000_001)));
  await assert.rejects(request("/contacts/attributes"),/RESPONSE_TOO_LARGE/);
});
test("audit output excludes unrelated names and IDs",async()=>{
  const inv=complete();inv.folders.push({id:999,name:"unrelated-private-name"});const p=provider(inv);
  const summary=JSON.stringify(summarize(await audit(p.request)));
  assert.ok(!summary.includes("unrelated-private-name"));assert.ok(!summary.includes("999"));
});

test("live Brevo category attributes may omit type",async()=>{
  const inv=complete();inv.attributes.push({name:"OTHER_ENUM",category:"category"});
  const p=provider(inv);assert.equal((await audit(p.request)).ready,true);assert.equal(postCount(p),0);
});
test("category missing type with required name still conflicts",async()=>{
  const inv=complete();inv.attributes[0]={name:"LANGUAGE",category:"category"};
  const p=provider(inv);assert.ok((await audit(p.request)).conflicts.includes("ATTRIBUTE_TYPE_OR_CATEGORY:LANGUAGE"));
  await assert.rejects(applySchema(p.request,{allowInitialSetup:true}),/SCHEMA_CONFLICT/);assert.equal(postCount(p),0);
});
test("normal attribute without type fails closed",async()=>{
  const inv=complete();delete inv.attributes[0].type;
  await assert.rejects(audit(provider(inv).request),/ATTRIBUTE_SCHEMA/);
});
