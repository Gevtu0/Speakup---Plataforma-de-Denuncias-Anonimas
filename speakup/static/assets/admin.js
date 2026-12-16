"use strict";
(() => {
 const {$,categories,statuses,el,badge,formatDate,api,feedback,fillSelect,renderTimeline}=window.SpeakUp;
 let user=null,page=1,total=0,selected=null,detail=null,listVersion=0,detailVersion=0;
 fillSelect($("filter-status"),statuses,"Todos");fillSelect($("filter-category"),categories,"Todas");
 function setLoggedIn(value){
   listVersion++;detailVersion++;
   user=value?.role==="admin"?value:null;
   $("admin-login").hidden=Boolean(user);$("dashboard").hidden=!user;$("admin-logout").hidden=!user;
   if(user){$("admin-identity").textContent="Administrador: "+user.username;loadReports();}
   else{selected=null;detail=null;$("admin-identity").textContent="";$("report-rows").replaceChildren();$("stats").replaceChildren();closeDetail();}
 }
 function handleError(node,error){
   if(error.status===401){setLoggedIn(null);feedback($("login-feedback"),"Sessão expirada. Entre novamente.");}
   else feedback(node,error.message);
 }
 $("admin-login-form").addEventListener("submit",async e=>{
   e.preventDefault();const form=e.currentTarget;const button=form.querySelector('button[type="submit"]');button.disabled=true;feedback($("login-feedback"));
   try{const data=await api("/api/admin/login",{method:"POST",body:{username:$("admin-username").value,password:$("admin-password").value}});form.reset();setLoggedIn(data.user);}
   catch(error){feedback($("login-feedback"),error.message);}
   finally{button.disabled=false;}
 });
 $("admin-logout").addEventListener("click",async()=>{
   try{await api("/api/auth/logout",{method:"POST",body:{},csrf:user.csrf});setLoggedIn(null);}
   catch(error){handleError($("list-feedback"),error);}
 });
 function renderStats(stats){
   const list=$("stats");list.replaceChildren();
   for(const [key,label] of Object.entries(statuses)){
     const card=el("div","stat-card");card.append(el("span","",label),el("strong","",stats[key]||0));list.append(card);
   }
 }
 async function loadReports(){
   if(!user)return;
   const current=++listVersion;feedback($("list-feedback"));
   const query=new URLSearchParams({status:$("filter-status").value,category:$("filter-category").value,search:$("search-ref").value,page:String(page)});
   try{
     const data=await api("/api/admin/reports?"+query);
     if(current!==listVersion||!user)return;
     total=data.total;renderStats(data.stats);$("total-label").textContent=total+" registro(s)";
     $("empty-reports").hidden=Boolean(data.items.length);
     const rows=$("report-rows");rows.replaceChildren();
     for(const item of data.items){
       const row=el("tr",item.reference===selected?"active":"");row.dataset.reference=item.reference;
       const name=el("td",""),link=el("button","ref-link",item.reference);link.type="button";
       link.addEventListener("click",()=>openDetail(item.reference));
       name.append(link,el("span","muted",categories[item.category]||item.category),el("span","muted",item.linked?"Vinculado":"Anônimo"));
       const state=el("td","");state.append(badge(item.status));
       row.append(name,state,el("td","",formatDate(item.created_at)));
       rows.append(row);
     }
     $("pagination").hidden=total<=data.page_size;$("page-label").textContent="Página "+page;
     $("page-prev").disabled=page<=1;$("page-next").disabled=page*data.page_size>=total;
   }catch(error){if(current===listVersion)handleError($("list-feedback"),error);}
 }
 function closeDetail(){
   detailVersion++;detail=null;selected=null;
   $("detail-content").hidden=true;$("detail-empty").hidden=false;
   $("detail-description").textContent="";$("detail-reference").textContent="";$("detail-meta").replaceChildren();$("admin-timeline").replaceChildren();$("update-form").reset();
   document.querySelectorAll("#report-rows tr").forEach(row=>row.classList.remove("active"));
 }
 $("close-detail").addEventListener("click",closeDetail);
 function renderDetail(data){
   detail=data;selected=data.reference;
   document.querySelectorAll("#report-rows tr").forEach(row=>row.classList.toggle("active",row.dataset.reference===selected));
   $("detail-reference").textContent=data.reference;
   const meta=$("detail-meta");meta.replaceChildren();
   const row=el("div","meta-row");row.append(el("span","",categories[data.category]||data.category),badge(data.status));
   meta.append(row,el("p","muted","Registrado em "+formatDate(data.created_at)),el("p","muted",data.account_username?"Conta vinculada: "+data.account_username:"Sem vínculo com conta"));
   $("detail-description").textContent=data.description;
   $("admin-timeline").replaceChildren(renderTimeline(data.events,true));
   const transitions=Object.fromEntries(data.transitions.map(k=>[k,statuses[k]]));fillSelect($("update-status"),transitions,"Selecione o status");
   $("public-note").value="";$("internal-note").value="";
   $("detail-content").hidden=false;$("detail-empty").hidden=true;feedback($("update-feedback"));
 }
 async function openDetail(ref,scroll=true){
   const current=++detailVersion;
   try{
     const data=await api("/api/admin/reports/"+encodeURIComponent(ref));
     if(current!==detailVersion||!user)return;
     renderDetail(data);
     if(scroll&&window.matchMedia("(max-width:900px)").matches)$("detail-card").scrollIntoView({block:"start",behavior:"smooth"});
   }catch(error){if(current===detailVersion)handleError($("list-feedback"),error);}
 }
 $("update-form").addEventListener("submit",async e=>{
   e.preventDefault();if(!detail||!user)return;
   const button=e.currentTarget.querySelector('button[type="submit"]'),ref=selected;
   button.disabled=true;feedback($("update-feedback"));
   try{
     await api("/api/admin/reports/"+encodeURIComponent(ref),{method:"PATCH",csrf:user.csrf,body:{status:$("update-status").value,public_note:$("public-note").value,internal_note:$("internal-note").value,version:detail.version}});
     await loadReports();
     if(selected===ref&&user){await openDetail(ref,false);if(selected===ref)feedback($("update-feedback"),"Andamento atualizado.",true);}
   }catch(error){if(selected===ref)handleError($("update-feedback"),error);}
   finally{button.disabled=false;}
 });
 $("filter-form").addEventListener("submit",e=>{e.preventDefault();page=1;loadReports();});
 $("page-prev").addEventListener("click",()=>{if(page>1){page--;loadReports();}});
 $("page-next").addEventListener("click",()=>{if(page*30<total){page++;loadReports();}});
 $("refresh").addEventListener("click",()=>{loadReports();if(selected)openDetail(selected,false);});
 api("/api/session").then(data=>setLoggedIn(data.user)).catch(()=>setLoggedIn(null));
})();
