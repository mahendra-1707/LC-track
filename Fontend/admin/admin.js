"use strict";
const $ = id => document.getElementById(id);
const apiBase = ["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8000" : location.origin;
let emailEnabled = false, googleClientId = "", resetToken = "";
const catalog = {
 trains: {label:"Trains", singular:"train", fields:[["train_number","Train number"],["train_name","Train name"],["source_station_id","Source station","station"],["destination_station_id","Destination station","station"],["days_of_operation","Days of operation","optional"]]},
 stations: {label:"Stations", singular:"station", fields:[["name","Station name"],["station_code","Station code"],["latitude","Latitude","number"],["longitude","Longitude","number"]]},
 crossings: {label:"Gates", singular:"gate", fields:[["name","Gate name"],["crossing_code","Gate code"],["station_id","Nearest station","station"],["latitude","Latitude","number"],["longitude","Longitude","number"],["railway_division","Railway division","optional"]]},
 users: {label:"Users", singular:"user"},
 feedback: {label:"Feedback", singular:"feedback"}
};
const timingFields = [["station_id","Station","station"],["arrival_time","Arrival time","time"],["departure_time","Departure time","time"],["day_offset","Day offset (0 for first day)","offset"],["stop_sequence","Stop number","integer"]];
let auth = null, kind = "trains", editing = null, original = {}, editingKind = "trains", registering = false, data = {trains:[], stations:[], crossings:[], users:[], schedules:[], feedback:[]};
const expandedTrains = new Set();
function message(text, error=false) { $("message").textContent=text; $("message").hidden=!text; $("message").className=error?"error":""; }
async function request(path, options={}) {
 const response = await fetch(apiBase+path,{cache:"no-store",...options,headers:{"Content-Type":"application/json", ...(auth ? {Authorization:`Basic ${auth}`} : {})}});
 const result = await response.json().catch(()=>({}));
 if(!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Please check the entered details.");
 return result;
}
async function load() {
 const result=await Promise.all(["trains","stations","crossings","schedules"].map(key=>request(`/api/${key}`)).concat([request("/api/admin/users"),request("/api/admin/feedback")]));
 [data.trains,data.stations,data.crossings,data.schedules,data.users,data.feedback]=result; render();
}
function button(label, fn, className) {const b=document.createElement("button"); b.type="button"; b.className=className; b.textContent=label; b.addEventListener("click",fn); return b;}
function station(id) { return data.stations.find(s=>s.id===id)?.name || `Station ${id}`; }
function trainCard(row) {
 const card=document.createElement("article"); card.className="train-card";
 const header=document.createElement("div"); header.className="train-header";
 const title=document.createElement("div"), name=document.createElement("h3"), number=document.createElement("span");
 name.textContent=row.train_name; number.className="train-number"; number.textContent=row.train_number; title.append(name,number);
 const actions=document.createElement("div"); actions.className="train-actions";
 actions.append(button("Edit train",()=>edit(row),"secondary"),button("Delete",()=>remove(row),"secondary danger")); header.append(title,actions);
 const route=document.createElement("p"); route.className="train-route"; route.textContent=`${station(row.source_station_id)} → ${station(row.destination_station_id)}${row.days_of_operation ? ` · ${row.days_of_operation}` : ""}`;
 const schedules=data.schedules.filter(schedule=>schedule.train_id===row.id);
 const details=document.createElement("details"); details.className="timing-details"; details.open=expandedTrains.has(row.id);
 details.addEventListener("toggle",()=>{if(details.open) expandedTrains.add(row.id); else expandedTrains.delete(row.id);});
 const summary=document.createElement("summary"); summary.textContent=`Station timings (${schedules.length})`; details.append(summary);
 const list=document.createElement("div"); list.className="timing-list";
 if(!schedules.length){const empty=document.createElement("p"); empty.textContent="No timings added yet."; list.append(empty);}
 for(const schedule of schedules){
  const item=document.createElement("div"); item.className="timing-row";
  const location=document.createElement("div"), label=document.createElement("strong"), meta=document.createElement("span");
  label.textContent=schedule.station_name || station(schedule.station_id); meta.className="timing-meta"; meta.textContent=`Stop ${schedule.stop_sequence} · Day ${schedule.day_offset+1}`; location.append(label,meta);
  const times=document.createElement("div"); times.className="timing-times";
  for(const [title,value] of [["Arrival",schedule.arrival_time],["Departure",schedule.departure_time]]) {const box=document.createElement("div"), caption=document.createElement("span"), time=document.createElement("strong"); caption.textContent=title; time.textContent=value ? value.slice(0,5) : "—"; box.append(caption,time); times.append(box);}
  const controls=document.createElement("div"); controls.className="timing-actions"; controls.append(button("Edit",()=>edit(schedule,"schedules"),"secondary"),button("Delete",()=>removeTiming(schedule),"secondary danger"));
  item.append(location,times,controls); list.append(item);
 }
 details.append(list,button("+ Add timing",()=>edit({train_id:row.id,day_offset:0},"schedules",true),"secondary timing-add"));
 card.append(header,route,details); return card;
}
function render() {
 const tabs=$("tabs"); tabs.replaceChildren();
 Object.keys(catalog).forEach(key=>{const item=button(`${catalog[key].label} (${data[key].length})`,()=>{kind=key; $("editor").hidden=true; message(""); render();}, key===kind?"active":""); tabs.append(item);});
 $("add").textContent=`+ Add ${catalog[kind].singular}`; $("list-title").textContent=catalog[kind].label;
 $("add").hidden=kind==="users" || kind==="feedback";
 const columns=kind==="feedback"?["Name","Email","Feedback","Submitted"]:["Name",kind==="users"?"Username":"Code",kind==="users"?"Registered":"Details",kind==="users"?"":"Actions"];
 columns.forEach((label,i)=>document.querySelectorAll("thead th")[i].textContent=label);
 $("train-list").hidden=kind!=="trains"; $("catalog-table").hidden=kind==="trains";
 $("train-list").replaceChildren();
 if(kind==="trains") {data.trains.forEach(row=>$("train-list").append(trainCard(row))); $("empty").hidden=data.trains.length>0; return;}
 const body=$("records"); body.replaceChildren(); $("empty").hidden=data[kind].length>0;
 for (const row of data[kind]) {
  const tr=document.createElement("tr");
  if(kind==="feedback") { [row.name,row.email || "—",row.message,new Date(row.created_at).toLocaleString()].forEach(value=>{const td=document.createElement("td");td.textContent=value;td.style.whiteSpace="pre-wrap";tr.append(td);});body.append(tr);continue; }
  if(kind==="users") { [row.display_name,row.username,new Date(row.created_at).toLocaleString(),""].forEach(value=>{const td=document.createElement("td");td.textContent=value;tr.append(td);});body.append(tr);continue; }
  const details=kind==="trains" ? `${station(row.source_station_id)} ? ${station(row.destination_station_id)}${row.days_of_operation ? " ? "+row.days_of_operation : ""}` : kind==="stations" ? `${row.latitude}, ${row.longitude}` : `${station(row.station_id)} ? ${row.latitude}, ${row.longitude}`;
  [row.name||row.train_name,row.station_code||row.crossing_code||row.train_number,details].forEach(value=>{const td=document.createElement("td");td.textContent=value;tr.append(td);});
  const actions=document.createElement("td"); actions.append(button("Edit",()=>edit(row),"secondary"),button("Delete",()=>remove(row),"secondary danger")); tr.append(actions);body.append(tr);
 }
}
function edit(row=null, target=kind, isNew=false) {
 editingKind=target; editing=isNew ? null : (row?.id ?? null); original=row?{...row}:{}; $("form-title").textContent=`${editing?"Edit":"Add"} ${target==="schedules"?"train timing":catalog[target].singular}`; const fields=$("fields");fields.replaceChildren();
 for(const [key,title,type] of (target==="schedules"?timingFields:catalog[target].fields)){
  const label=document.createElement("label");label.textContent=title+(["optional","time"].includes(type)?" (optional)":"");let input;
  if(type==="station"){ input=document.createElement("select"); const empty=new Option("Select station","");input.add(empty);data.stations.forEach(s=>input.add(new Option(`${s.name} (${s.station_code})`,s.id)));}
  else {input=document.createElement("input"); input.type=type==="time"?"time":["number","integer","offset"].includes(type)?"number":"text";if(type==="number") input.step="any";if(type==="time") input.step="1";if(type==="integer") input.min="1";if(type==="offset") input.min="0";}
  input.name=key;input.required=!["optional","time"].includes(type);input.value=original[key]??"";label.append(input);fields.append(label);
 }
 $("editor").hidden=false; $("editor").scrollIntoView({behavior:"smooth",block:"start"});
}
async function removeTiming(row){
 if(!confirm(`Delete the timing at ${row.station_name || station(row.station_id)}?`)) return;
 try{await request(`/api/admin/schedules/${row.id}`,{method:"DELETE"});await load();message("Train timing deleted.");}catch(error){message(error.message,true);}
}
async function remove(row){
 const name=row.name||row.train_name;if(!confirm(`Delete ${name}?`))return;
 try{await request(`/api/admin/${kind}/${row.id}`,{method:"DELETE"});await load();message(`${name} deleted.`);}catch(error){message(error.message,true);}
}
$("login-form").addEventListener("submit",async event=>{
 event.preventDefault();
 $("auth-error").hidden=true;
 try{
  const credentials={username:$("username").value.trim(),password:$("password").value};
  if(!registering){
   let isAdmin=false;
   try{auth=btoa(`${credentials.username}:${credentials.password}`);await request("/api/admin/session");isAdmin=true;}
   catch(error){auth=null;if(error instanceof TypeError) throw error;}
   if(isAdmin){await load();$("password").value="";$("login").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;message("");return;}
  }
  auth=null;
  const result=await request(`/api/accounts/${registering?"register":"login"}`,{method:"POST",body:JSON.stringify(registering?{...credentials,display_name:$("display-name").value,email:$("registration-email").value.trim() || null}:credentials)});
  if(registering && $("registration-email").value && emailEnabled) sessionStorage.setItem("lc_notice","Check your email to verify your recovery address.");
  sessionStorage.setItem("lc_user_token",result.token);sessionStorage.setItem("lc_user_api",apiBase);location.href="../index.html";
 } catch(error){auth=null;$("auth-error").textContent=error instanceof TypeError ? "Cannot connect to the backend. Make sure it is running, then try again." : error.message;$("auth-error").hidden=false;}
});
$("auth-toggle").addEventListener("click",()=>{registering=!registering;$("auth-title").textContent=registering?"Create account":"Sign in";$("auth-description").textContent=registering?"Create a user account to get started.":"Sign in with your user or admin account.";$("auth-submit").textContent=registering?"Create account":"Sign in";$("auth-toggle").textContent=registering?"Already registered? Sign in":"New here? Create a user account";$("name-label").hidden=!registering;$("display-name").required=registering;$("password").autocomplete=registering?"new-password":"current-password";$("auth-error").hidden=true;});
$("auth-toggle").addEventListener("click",()=>{$("email-label").hidden=!registering;$("registration-email").required=registering && emailEnabled;$("forgot-toggle").hidden=registering;});
function authView(view, note="") {
 $("login-form").hidden=view!=="login"; $("forgot-form").hidden=view!=="forgot"; $("reset-form").hidden=view!=="reset";
 $("forgot-toggle").hidden=view!=="login" || registering; $("google-signin").hidden=view!=="login" || !googleClientId;
 $("auth-title").textContent=view==="forgot"?"Forgot password":view==="reset"?"Choose a new password":registering?"Create account":"Sign in";
 $("auth-description").textContent=view==="forgot"?"Enter the verified recovery email for your user account. Admin credentials are managed in Render.":view==="reset"?"Enter a new password for your user account.":registering?"Create a user account to get started.":"Sign in with your user or admin account.";
 $("auth-notice").textContent=note; $("auth-notice").hidden=!note; $("auth-error").hidden=true;
}
$("forgot-toggle").addEventListener("click",()=>authView("forgot"));
document.querySelectorAll(".auth-back").forEach(item=>item.addEventListener("click",()=>{resetToken="";authView("login");}));
$("forgot-form").addEventListener("submit",async event=>{event.preventDefault();try{const result=await request("/api/accounts/forgot-password",{method:"POST",body:JSON.stringify({email:$("forgot-email").value})});authView("login",result.message);}catch(error){$("auth-notice").textContent=error.message;$("auth-notice").hidden=false;}});
$("reset-form").addEventListener("submit",async event=>{event.preventDefault();try{const result=await request("/api/accounts/reset-password",{method:"POST",body:JSON.stringify({token:resetToken,password:$("new-password").value})});resetToken="";$("new-password").value="";authView("login",result.message);}catch(error){$("auth-notice").textContent=error.message;$("auth-notice").hidden=false;}});
async function configureAccountOptions() {
 try {
  const config=await request("/api/accounts/config"); emailEnabled=config.email_enabled;googleClientId=config.google_client_id;$("registration-email").required=registering && emailEnabled;
  if(googleClientId){const script=document.createElement("script");script.src="https://accounts.google.com/gsi/client";script.async=true;script.onload=()=>{google.accounts.id.initialize({client_id:googleClientId,callback:async response=>{try{const result=await request("/api/accounts/google",{method:"POST",body:JSON.stringify({credential:response.credential})});sessionStorage.setItem("lc_user_token",result.token);sessionStorage.setItem("lc_user_api",apiBase);location.href="../index.html";}catch(error){$("auth-notice").textContent=error.message;$("auth-notice").hidden=false;}}});google.accounts.id.renderButton($("google-signin"),{theme:"outline",size:"large",text:"signin_with"});if(!$("login-form").hidden)$("google-signin").hidden=false;};document.head.append(script);}
 } catch (_) { /* The existing username login remains available. */ }
 const fragment=new URLSearchParams(location.hash.slice(1)), verify=fragment.get("verify"), reset=fragment.get("reset");
 if(verify || reset) history.replaceState(null,"",location.pathname+location.search);
 if(reset){resetToken=reset;authView("reset");}
 if(verify){try{const result=await request("/api/accounts/verify-email",{method:"POST",body:JSON.stringify({token:verify})});authView("login",result.message);}catch(error){authView("login",error.message);}}
}
configureAccountOptions();
$("record-form").addEventListener("submit",async event=>{
 event.preventDefault(); const payload={...original};
 for(const [key,,type] of (editingKind==="schedules"?timingFields:catalog[editingKind].fields)){const value=event.currentTarget.elements[key].value; payload[key]=["station","number","integer","offset"].includes(type)?Number(value):["optional","time"].includes(type)&&!value?null:value;}
 if(editingKind==="schedules"&&!payload.arrival_time&&!payload.departure_time){message("Enter an arrival or departure time.",true);return;}
 try{await request(`/api/admin/${editingKind}${editing ? "/"+editing : ""}`,{method:editing?"PUT":"POST",body:JSON.stringify(payload)});const action=editing?"updated":"added";$("editor").hidden=true;await load();message(`${editingKind==="schedules"?"Train timing":catalog[editingKind].singular} ${action} successfully.`);}catch(error){message(error.message,true);}
});
$("add").addEventListener("click",()=>edit()); $("cancel").addEventListener("click",()=>{$("editor").hidden=true;}); $("refresh").addEventListener("click",async()=>{try{await load();message("Details refreshed.");}catch(error){message(error.message,true);}});
$("logout").addEventListener("click",()=>{auth=null;$("login").hidden=false;$("workspace").hidden=true;$("editor").hidden=true;$("logout").hidden=true;});
setInterval(()=>{if(auth && $("editor").hidden && !document.hidden) load().catch(()=>message("Could not refresh database records. Check the backend connection.",true));},10000);
