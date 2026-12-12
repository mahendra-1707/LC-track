"use strict";
(async function () {
 const token=sessionStorage.getItem("lc_user_token"), api=sessionStorage.getItem("lc_user_api");
 if(!token || !api) return;
 const link=document.getElementById("account-link");
 try {
  const response=await fetch(api+"/api/accounts/me",{headers:{Authorization:`Bearer ${token}`},cache:"no-store"});
  if(response.status===401){sessionStorage.removeItem("lc_user_token");sessionStorage.removeItem("lc_user_api");return;}
  if(!response.ok) return;
  const user=await response.json(); link.textContent=`${user.display_name} · Sign out`; link.href="#";
  const notice=sessionStorage.getItem("lc_notice");if(notice){sessionStorage.removeItem("lc_notice");alert(notice);}
  const config=await fetch(api+"/api/accounts/config",{cache:"no-store"}).then(result=>result.json()).catch(()=>({}));
  if(config.email_enabled && user.has_password){const item=document.createElement("li"), settings=document.createElement("a");settings.href="#";settings.textContent=user.email_verified?"Recovery email":"Set recovery email";settings.addEventListener("click",async event=>{event.preventDefault();const email=prompt("Enter the email address you want to use for password recovery:");if(!email)return;try{const result=await fetch(api+"/api/accounts/recovery-email",{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${token}`},body:JSON.stringify({email})});const body=await result.json();alert(body.message || body.detail || "Please try again.");}catch(_){alert("Could not connect. Please try again.");}});item.append(settings);link.parentElement.before(item);}
  link.addEventListener("click",async event=>{event.preventDefault();try{await fetch(api+"/api/accounts/logout",{method:"POST",headers:{Authorization:`Bearer ${token}`}});}catch(_){}sessionStorage.removeItem("lc_user_token");sessionStorage.removeItem("lc_user_api");location.reload();});
 } catch (_) { /* Keep the session for a later visit if the server is offline. */ }
})();
