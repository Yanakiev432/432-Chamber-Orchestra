// 432: draft-only provisioning from docs/tally-form-specs.md. No publish, contact or submission access.
import {readFile} from "node:fs/promises";
import {randomUUID} from "node:crypto";
import {resolve} from "node:path";
const text=(name,label,required=true)=>({name,label,type:"INPUT_TEXT",required});
const long=(name,label)=>({name,label,type:"TEXTAREA",required:true});
const email=(name,label)=>({name,label,type:"INPUT_EMAIL",required:true});
const choice=(name,label,options,required=true,type="MULTIPLE_CHOICE")=>({name,label,options,required,type});
const lang=()=>choice("LANGUAGE","Предпочитан език / Preferred language",["Български (BG)","English (EN)"]);
const yesno=["Да / Yes","Не / No"];
const consent=()=>choice("CONTACT_CONSENT","Съгласие за контакт / Contact consent",["Съгласен/на съм Фондация 432 Херца да се свърже с мен относно това предложение. / I agree that Foundation 432 Hertz may contact me regarding this submission."],true,"CHECKBOXES");
const specs=[
 {key:"expertise",title:"Предложете време и експертиза / Offer time and expertise",fields:[
 text("FIRSTNAME","Име / First name"),text("LASTNAME","Фамилия / Last name",false),email("EMAIL","Имейл / Email"),
 choice("EXPERTISE","Област на експертиза / Area of expertise",["Маркетинг / Marketing","Дизайн / Design","PR","Фотография и видео / Photography and video","Звук / Audio","Уеб разработка / Web development","Текст и превод / Writing and translation","Право и счетоводство / Legal and accounting","Събития / Events","Фондонабиране / Fundraising","Друго / Other"],true,"MULTI_SELECT"),
 long("OFFER","Как бихте помогнали? / How could you help?"),
 choice("AVAILABILITY","Ориентировъчна наличност / Approximate availability",["Еднократно / One-off","Периодично / Occasionally","Редовно / Regularly","По уговорка / By arrangement"],false,"DROPDOWN"),
 {name:"PORTFOLIO",label:"Портфолио или профил / Portfolio or profile",type:"INPUT_LINK",required:false},lang(),consent()]},
 {key:"host",title:"Предложете компания, домакин или патрон / Suggest a company, host, or patron",fields:[
 text("REFERRER_NAME","Вашето име / Your name"),email("REFERRER_EMAIL","Вашият имейл / Your email"),text("CONTACT_NAME","Име на контакт / Contact name"),text("ORGANISATION","Компания или организация / Company or organisation",false),
 long("CONTACT_CONTEXT","Как познавате този контакт? / How do you know this contact?"),long("WHY_RELEVANT","Защо е подходящ? / Why could they be relevant?"),choice("MENTION_PERMISSION","Можем ли да споменем името ви? / May we mention your name?",yesno),lang(),consent()]},
 {key:"sponsor",title:"Свържете ни с правилния човек / Connect us with the right person",fields:[
 text("REFERRER_NAME","Вашето име / Your name"),email("REFERRER_EMAIL","Вашият имейл / Your email"),text("CONTACT_NAME","Лице за контакт / Contact person"),text("ORGANISATION","Компания или организация / Company or organisation"),text("ROLE","Роля или длъжност / Role or title",false),
 long("RELATIONSHIP","Вашата връзка с контакта / Your relationship to the contact"),choice("INTRODUCTION","Можете ли да направите представяне? / Can you make an introduction?",yesno),long("CONTEXT","Контекст за разговора / Context for the conversation"),consent()]}
];
function block(type,payload,groupType=type,groupUuid=null){const uuid=randomUUID();return {uuid,type,groupUuid:groupUuid??uuid,groupType,payload};}
function build(spec){
 const blocks=[block("FORM_TITLE",{title:spec.title,html:spec.title,button:{label:"Изпрати / Submit"}}),
 block("TEXT",{html:"Фондация 432 Херца / 432 Chamber Orchestra. Предложенията се разглеждат лично. / Submissions are reviewed individually."}),
 block("TEXT",{html:'<a href="https://432hz-orchestra.com/bg/privacy/">Поверителност</a> / <a href="https://432hz-orchestra.com/en/privacy/">Privacy</a>. Не включвайте чувствителни данни или частни координати на трети лица. / Do not include sensitive information or private third-party contact details.'})];
 for(const f of spec.fields){
  blocks.push(block("TITLE",{html:f.label}));
  if(f.options){
   const group=randomUUID(), type={MULTIPLE_CHOICE:"MULTIPLE_CHOICE_OPTION",CHECKBOXES:"CHECKBOX",MULTI_SELECT:"MULTI_SELECT_OPTION",DROPDOWN:"DROPDOWN_OPTION"}[f.type];
   f.options.forEach((value,i)=>blocks.push(block(type,{name:f.name,text:value,index:i,isFirst:i===0,isLast:i===f.options.length-1,isRequired:f.required,hasDefaultAnswer:false},f.type,group)));
  }else{
   blocks.push(block(f.type,{name:f.name,isRequired:f.required,hasDefaultAnswer:false,...(f.type==="TEXTAREA"?{hasMaxCharacters:true,maxCharacters:1500}:{})}));
  }
 }
 return blocks;
}
function fail(code){throw new Error(code);}
async function main(){
 const args=process.argv.slice(2);
 if(args.length>1||args.some(a=>a!=="--create-drafts"))fail("ARGS");
 const create=args[0]==="--create-drafts";
 const raw=await readFile(resolve(".env.local"),"utf8");
 const lines=raw.split(/\r?\n/).filter(s=>/^\s*TALLY_API_KEY\s*=/.test(s));
 if(lines.length!==1)fail("CONFIG_KEY_COUNT");
 const key=lines[0].slice(lines[0].indexOf("=")+1).trim().replace(/^["']|["']$/g,"");
 if(!key||/\s/.test(key))fail("CONFIG_KEY_FORMAT");
 async function req(path,body){
  if(!(/^\/forms(?:\?page=\d+&limit=50|\/[A-Za-z0-9_-]+)?$/.test(path)||/^\/workspaces\?page=\d+$/.test(path)))fail("ENDPOINT_DENIED");
  if(body&&(path!=="/forms"||body.status!=="DRAFT"))fail("MUTATION_DENIED");
  const response=await fetch("https://api.tally.so"+path,{method:body?"POST":"GET",headers:{Authorization:"Bearer "+key,Accept:"application/json","Content-Type":"application/json"},redirect:"error",signal:AbortSignal.timeout(15000),...(body?{body:JSON.stringify(body)}:{})});
  if(!response.ok){
   // Expose only status and bounded structural validation paths, never provider message/body.
   const err=await response.json().catch(()=>({}));
   console.error(JSON.stringify({http:response.status,endpoint:path.split("?")[0],method:body?"POST":"GET",errorShape:Object.keys(err)}));
   fail("HTTP_"+response.status);
  }
  return response.json();
 }
 async function list(kind){
  const out=[];let total=null;
  for(let page=1;page<=20;page++){
   const b=await req("/"+kind+"?page="+page+(kind==="forms"?"&limit=50":""));
   if(!Array.isArray(b.items)||!Number.isInteger(b.total)||typeof b.hasMore!=="boolean"||(total!==null&&total!==b.total))fail("INVENTORY_INVALID");
   total=b.total;out.push(...b.items.map(({id,name,status,workspaceId})=>({id,name,status,workspaceId})));
   if(!b.hasMore){if(out.length!==total||new Set(out.map(x=>x.id)).size!==total)fail("INVENTORY_COUNT");return out;}
  }
  fail("PAGE_LIMIT");
 }
 const forms=await list("forms"), workspaces=await list("workspaces");
 console.log(JSON.stringify({inventory:{forms:forms.length,workspaces:workspaces.length}}));
 if(!create)return;
 // No new paid workspace. When no workspace is supplied, API uses default.
 // Never select an ambiguous workspace, edit a pre-existing form or retry a POST.
 if(workspaces.length>1)fail("WORKSPACE_AMBIGUOUS");
 const created=[];
 for(const spec of specs){
  const matches=forms.filter(f=>f.name===spec.title);
  if(matches.length>1)fail("DUPLICATE_FORM");
  if(matches.length===1){console.log(JSON.stringify({key:spec.key,id:matches[0].id,status:matches[0].status,action:"existing_not_modified"}));continue;}
  const blocks=build(spec);
  const form=await req("/forms",{status:"DRAFT",blocks,...(workspaces.length===1?{workspaceId:workspaces[0].id}:{})});
  if(form.status!=="DRAFT"||typeof form.id!=="string"||form.name!==spec.title)fail("CREATE_RESPONSE_UNEXPECTED");
  const actual=await req("/forms/"+form.id);
  if(actual.status!=="DRAFT"||!Array.isArray(actual.blocks))fail("DRAFT_READBACK_UNEXPECTED");
  const expected=blocks.filter(b=>b.payload.name);
  const verified=expected.every(b=>actual.blocks.some(a=>a.uuid===b.uuid&&a.type===b.type&&a.payload?.isRequired===b.payload.isRequired&&(!b.payload.text||a.payload?.text===b.payload.text)));
  console.log(JSON.stringify({key:spec.key,id:form.id,status:actual.status,expectedFields:spec.fields.length,blocks:actual.blocks.length,fieldReadback:verified,action:"created_draft"}));
  if(!verified)fail("READBACK_MISMATCH");
  created.push(form.id);
 }
 console.log(JSON.stringify({created:created.length,publications:0,submissionsRead:0}));
}
main().catch(e=>{console.error(JSON.stringify({status:"BLOCKED",reason:/^[A-Z_0-9]+$/.test(e.message)?e.message:"LOCAL_OR_NETWORK_ERROR"}));process.exitCode=1;});
