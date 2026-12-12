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
  link.addEventListener("click",async event=>{event.preventDefault();try{await fetch(api+"/api/accounts/logout",{method:"POST",headers:{Authorization:`Bearer ${token}`}});}catch(_){}sessionStorage.removeItem("lc_user_token");sessionStorage.removeItem("lc_user_api");location.reload();});
 } catch (_) { /* Keep the session for a later visit if the server is offline. */ }
})();
