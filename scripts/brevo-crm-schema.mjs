// Brevo schema readiness for 432. No contact rows, emails, or secret logging.
export const folderName = "432 Chamber Orchestra CRM";
export const listNames = Object.freeze([
  "01 Listening Circle", "02 Sponsor Prospects", "03 Donors / Patrons",
  "04 Time & Expertise", "05 Hosts / Venues", "06 Media", "07 Do Not Contact"
]);
export const attributes = Object.freeze([
  ["LANGUAGE","text"], ["HELP_TYPE","text"], ["SOURCE","text"],
  ["LEAD_TYPE","text"], ["SECTOR","text"], ["FIT_SCORE","float"],
  ["CONSENT_SOURCE","text"], ["CONSENT_DATE","date"],
  ["NEXT_ACTION","text"], ["NOTES","text"]
].map(([name,type]) => Object.freeze({name,type})));

export class CrmError extends Error {
  constructor(code) { super(code); this.name = "CrmError"; }
}
const require = (condition, code) => { if (!condition) throw new CrmError(code); };
const isId = x => Number.isSafeInteger(x) && x > 0;
const isRecord = x => x !== null && typeof x === "object" && !Array.isArray(x);
const maxPages = 200;
const limit = 50;

export function createClient(key, fetchImpl = globalThis.fetch) {
  require(typeof key === "string" && key.trim().length > 0, "KEY_MISSING");
  return async (pathname, {method = "GET", body} = {}) => {
    const read = pathname === "/account" || pathname === "/contacts/attributes" ||
      /^\/contacts\/(?:folders|lists)\?limit=50&offset=\d+&sort=asc$/.test(pathname);
    const write = pathname === "/contacts/folders" || pathname === "/contacts/lists" ||
      attributes.some(a => pathname === "/contacts/attributes/normal/" + a.name);
    require((method === "GET" && read && body === undefined) ||
      (method === "POST" && write && isRecord(body)), "ENDPOINT_DENIED");
    let response;
    try {
      response = await fetchImpl("https://api.brevo.com/v3" + pathname, {
        method, redirect: "error", signal: AbortSignal.timeout(15000),
        headers: {Accept:"application/json","Content-Type":"application/json","api-key":key},
        ...(body === undefined ? {} : {body:JSON.stringify(body)})
      });
    } catch { throw new CrmError("NETWORK_OR_TIMEOUT"); }
    require(response.ok, "HTTP_" + response.status);
    if (response.status === 204) return null;
    // The smoke check never consumes or prints the account's private details.
    if (pathname === "/account") { if (response.body) await response.body.cancel(); return null; }
    try {
      const reader = response.body.getReader();
      const chunks = [];
      let size = 0;
      try {
        for (;;) {
          const {done,value} = await reader.read();
          if (done) break;
          size += value.byteLength;
          require(size <= 2_000_000, "RESPONSE_TOO_LARGE");
          chunks.push(value);
        }
      } finally { await reader.cancel().catch(() => {}); }
      const text = Buffer.concat(chunks).toString("utf8");
      return text ? JSON.parse(text) : null;
    } catch (e) {
      if (e instanceof CrmError) throw e;
      throw new CrmError("RESPONSE_INVALID");
    }
  };
}

async function paginated(request, kind) {
  const rows = [], seen = new Set();
  let total = null;
  for (let page = 0; page < maxPages; page++) {
    const body = await request("/contacts/" + kind + "?limit=50&offset=" + (page*limit) + "&sort=asc");
    require(isRecord(body) && Number.isSafeInteger(body.count) && body.count >= 0 &&
      Array.isArray(body[kind]) && body[kind].length <= limit, "PAGINATION_SCHEMA");
    require(total === null || total === body.count, "INVENTORY_CHANGED");
    total = body.count;
    require(total <= maxPages * limit, "PAGE_LIMIT");
    for (const row of body[kind]) {
      require(isRecord(row) && isId(row.id) && typeof row.name === "string", "ROW_SCHEMA");
      require(kind !== "lists" || isId(row.folderId), "LIST_FOLDER_UNKNOWN");
      require(!seen.has(row.id), "DUPLICATE_PAGE_ID");
      seen.add(row.id);
      // Do not retain subscriber counts or any unrelated payload properties.
      rows.push(kind === "lists" ? {id:row.id,name:row.name,folderId:row.folderId} : {id:row.id,name:row.name});
    }
    require(rows.length <= total, "COUNT_MISMATCH");
    if (rows.length === total) return rows;
    require(body[kind].length === limit, "INCOMPLETE_INVENTORY");
  }
  throw new CrmError("PAGE_LIMIT");
}

export async function readInventory(request) {
  const folders = await paginated(request,"folders");
  const lists = await paginated(request,"lists");
  const body = await request("/contacts/attributes");
  require(isRecord(body) && Array.isArray(body.attributes), "ATTRIBUTE_SCHEMA");
  const attrs = body.attributes.map(a => {
    require(isRecord(a) && typeof a.name === "string" &&
      typeof a.category === "string" &&
      (typeof a.type === "string" || (a.category === "category" && a.type === undefined)),
      "ATTRIBUTE_SCHEMA");
    // Brevo's enumerated category attributes can omit type. Preserve them in
    // the inventory so collisions with required normal attributes still fail.
    return {name:a.name,type:a.type??null,category:a.category};
  });
  return {folders,lists,attributes:attrs};
}

// A historical local setup receipt pins known resource identities, not account ownership.
// Never recreate a disappeared historical folder/list or silently rebind it.
export function validateReceipt(receipt) {
  require(isRecord(receipt) && isRecord(receipt.folder) &&
    receipt.folder.name === folderName && isId(receipt.folder.id) &&
    Array.isArray(receipt.lists) && receipt.lists.length === listNames.length, "RECEIPT_INVALID");
  require(receipt.lists.every(l => isRecord(l) && listNames.includes(l.name) && isId(l.id)) &&
    new Set(receipt.lists.map(l=>l.name)).size === listNames.length &&
    new Set(receipt.lists.map(l=>l.id)).size === listNames.length, "RECEIPT_INVALID");
  return {folder:{id:receipt.folder.id,name:folderName},lists:receipt.lists.map(({id,name})=>({id,name}))};
}

export function inspectInventory(inv, receipt = null) {
  const conflicts = [];
  const matches = inv.folders.filter(x=>x.name===folderName);
  if(matches.length>1) conflicts.push("DUPLICATE_FOLDER");
  const folder = matches.length===1 ? matches[0] : null;
  const lists = [], missingLists = [], missingAttributes = [], foundAttributes = [];
  if(receipt && (!folder || folder.id!==receipt.folder.id)) conflicts.push("HISTORICAL_FOLDER_DRIFT");
  for (const name of listNames) {
    const all = inv.lists.filter(x=>x.name===name);
    const inFolder = folder ? all.filter(x=>x.folderId===folder.id) : [];
    if (all.length>1) conflicts.push("DUPLICATE_LIST:" + name);
    if (all.some(x=>!folder || x.folderId!==folder.id)) conflicts.push("LIST_OUTSIDE_FOLDER:" + name);
    if (inFolder.length===1) lists.push(inFolder[0]);
    else if (!all.length) missingLists.push(name);
    if (receipt && (inFolder.length!==1 || inFolder[0].id!==receipt.lists.find(x=>x.name===name).id))
      conflicts.push("HISTORICAL_LIST_DRIFT:" + name);
  }
  for(const a of attributes) {
    const all=inv.attributes.filter(x=>x.name===a.name);
    if(!all.length) missingAttributes.push(a);
    else if(all.length!==1 || all[0].category!=="normal" || all[0].type!==a.type)
      conflicts.push("ATTRIBUTE_TYPE_OR_CATEGORY:" + a.name);
    else foundAttributes.push(a);
  }
  const ready = Boolean(folder) && lists.length===listNames.length &&
    foundAttributes.length===attributes.length && conflicts.length===0;
  return {ready,folder,lists,missingLists,missingAttributes,foundAttributes,conflicts};
}
export function summarize(plan) {
  // Fixed schema names only; never output unrelated CRM resource names or private account data.
  return {status:plan.ready?"READY":plan.conflicts.length?"CONFLICT":"INCOMPLETE",
    folderPresent:Boolean(plan.folder),listsPresent:plan.lists.length,
    attributesPresent:plan.foundAttributes.length,missingLists:plan.missingLists,
    missingAttributes:plan.missingAttributes.map(a=>a.name),conflicts:plan.conflicts};
}
export async function audit(request, receipt = null) {
  await request("/account");
  return inspectInventory(await readInventory(request),receipt);
}

// Single operator only. POSTs are never retried. After partial failure run audit again.
// This function cannot create contacts, activate workflows, send email, delete or move resources.
export async function applySchema(request,{receipt=null,allowInitialSetup=false}={}) {
  const plan=await audit(request,receipt);
  require(plan.conflicts.length===0,"SCHEMA_CONFLICT");
  require(receipt || allowInitialSetup,"INITIAL_SETUP_CONFIRMATION_REQUIRED");
  let folder=plan.folder;
  const created={folders:[],lists:[],attributes:[]};
  if(!folder) {
    const result=await request("/contacts/folders",{method:"POST",body:{name:folderName}});
    require(isRecord(result)&&isId(result.id),"CREATE_FOLDER_RESPONSE");
    folder={id:result.id,name:folderName};created.folders.push(folderName);
  }
  for(const name of plan.missingLists) {
    const result=await request("/contacts/lists",{method:"POST",body:{name,folderId:folder.id}});
    require(isRecord(result)&&isId(result.id),"CREATE_LIST_RESPONSE");
    created.lists.push(name);
  }
  for(const a of plan.missingAttributes) {
    await request("/contacts/attributes/normal/"+a.name,{method:"POST",body:{type:a.type}});
    created.attributes.push(a.name);
  }
  const final=await audit(request,receipt);
  require(final.ready && final.folder.id===folder.id,"POST_APPLY_VERIFICATION_FAILED");
  return {timestamp:new Date().toISOString(),folder:{id:final.folder.id,name:folderName},
    lists:final.lists.map(({id,name})=>({id,name})),attributes:attributes.map(a=>a.name),
    summary:{created,skipped:{folders:plan.folder?[folderName]:[],lists:plan.lists.map(x=>x.name),
      attributes:plan.foundAttributes.map(x=>x.name)}}};
}
