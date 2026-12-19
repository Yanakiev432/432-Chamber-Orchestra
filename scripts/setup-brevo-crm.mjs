import { mkdir, readFile, writeFile, rename, unlink } from "node:fs/promises";
import { existsSync } from "node:fs";
import { createHash, randomBytes } from "node:crypto";
import path from "node:path";
import { CrmError, createClient, audit, applySchema, summarize, validateReceipt } from "./brevo-crm-schema.mjs";

const root = process.cwd();
const envPath = path.join(root, ".env.local");
const outputPath = path.join(root, "generated", "brevo-crm-setup-result.json");

async function getKey() {
  // Use only the pre-existing local configuration; never print or persist the key.
  if (process.env.BREVO_API_KEY?.trim()) return process.env.BREVO_API_KEY.trim();
  if (!existsSync(envPath)) throw new CrmError("KEY_MISSING");
  const raw = await readFile(envPath,"utf8");
  const lines = raw.split(/\r?\n/).filter(s=>/^\s*BREVO_API_KEY\s*=/.test(s));
  if (lines.length !== 1) throw new CrmError(lines.length ? "KEY_AMBIGUOUS" : "KEY_MISSING");
  let value = lines[0].slice(lines[0].indexOf("=")+1).trim();
  if ((value.startsWith('"')&&value.endsWith('"'))||(value.startsWith("'")&&value.endsWith("'")))
    value=value.slice(1,-1);
  if(!value) throw new CrmError("KEY_MISSING");
  return value;
}
async function historical() {
  if(!existsSync(outputPath)) return {raw:null,receipt:null};
  const raw=await readFile(outputPath);
  if(raw.length>100_000) throw new CrmError("RECEIPT_SIZE");
  try { return {raw,receipt:validateReceipt(JSON.parse(raw.toString("utf8")))}; }
  catch { throw new CrmError("RECEIPT_INVALID"); }
}
async function saveResult(result,previous) {
  const dir=path.dirname(outputPath);
  await mkdir(dir,{recursive:true});
  // Refuse to overwrite a locally changed historical receipt.
  const current=existsSync(outputPath)?await readFile(outputPath):null;
  if((current===null)!==(previous===null)||(current&&!current.equals(previous)))
    throw new CrmError("LOCAL_RECEIPT_CHANGED");
  if(previous) {
    const hash=createHash("sha256").update(previous).digest("hex");
    const backup=path.join(dir,"brevo-crm-setup-result."+hash+".json");
    try { await writeFile(backup,previous,{flag:"wx",mode:0o600}); }
    catch(e) { if(e.code!=="EEXIST"||!(await readFile(backup)).equals(previous)) throw new CrmError("RECEIPT_BACKUP_FAILED"); }
  }
  const temp=outputPath+"."+randomBytes(8).toString("hex")+".tmp";
  try {
    await writeFile(temp,JSON.stringify(result,null,2)+"\n",{flag:"wx",mode:0o600});
    await rename(temp,outputPath);
  } finally { await unlink(temp).catch(()=>{}); }
}
async function main(){
  const flags=process.argv.slice(2);
  const known=["--audit","--smoke","--apply","--allow-initial-setup"];
  if(flags.some(x=>!known.includes(x))||new Set(flags).size!==flags.length||
    flags.filter(x=>x!=="--allow-initial-setup").length>1||
    (flags.includes("--allow-initial-setup")&&!flags.includes("--apply")))
    throw new CrmError("ARGUMENTS_INVALID");
  const request=createClient(await getKey());
  if(flags.includes("--smoke")){
    await request("/account");
    console.log("Brevo smoke test succeeded.");
    return;
  }
  const {raw,receipt}=await historical();
  if(flags.includes("--apply")){
    const result=await applySchema(request,{receipt,allowInitialSetup:flags.includes("--allow-initial-setup")});
    await saveResult(result,raw);
    console.log(JSON.stringify({status:"READY",created:result.summary.created,
      lists:result.lists.length,attributes:result.attributes.length,receiptSaved:true}));
    return;
  }
  const plan=await audit(request,receipt);
  console.log(JSON.stringify({...summarize(plan),historicalReceiptPresent:Boolean(receipt),
    contactsRead:0,workflowsActivated:0,emailsSent:0}));
  if(!plan.ready) process.exitCode=1;
}
try { await main(); }
catch(e) {
  console.error(JSON.stringify({status:"BLOCKED",reason:e instanceof CrmError?e.message:"LOCAL_OR_SCHEMA_ERROR",
    instruction:"Review the existing configuration and run the read-only audit before any apply."}));
  process.exitCode=1;
}
