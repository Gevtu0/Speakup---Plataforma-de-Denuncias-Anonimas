"use strict";
(() => {
 const {$,categories,el,badge,api,feedback,formatDate,fillSelect,renderPublicReport}=window.SpeakUp;
 const routes={home:"inicio",report:"registrar",track:"acompanhar",account:"conta"};
 let active="home",user=null,mode="login",historyPage=1,historyTotal=0,lastCode=null,historyRequest=0,historyDetailRequest=0;
 function clearSuccess(){
   lastCode=null;$("new-code").textContent="";$("new-reference").textContent="";
   $("report-success").hidden=true;$("report-card").hidden=false;feedback($("copy-message"));
 }
 function activate(view,changeHash=true){
   if(!Object.hasOwn(routes,view))view="home";
   if(active==="report"&&view!=="report"&&!$("report-success").hidden)clearSuccess();
   if(active==="track"&&view!=="track"){
     $("track-code").value="";$("track-result").replaceChildren();$("track-result").hidden=true;feedback($("track-message"));
   }
   active=view;
   document.querySelectorAll(".view").forEach(section=>{section.hidden=section.id!=="view-"+view;});
   document.querySelectorAll("nav [data-view]").forEach(button=>{
     const current=button.dataset.view===view;
     button.classList.toggle("current",current);
     if(current) button.setAttribute("aria-current","page");else button.removeAttribute("aria-current");
   });
   if(changeHash&&location.hash!=="#"+routes[view])history.pushState(null,"","#"+routes[view]);
   if(view==="account")renderAccount();
   window.scrollTo({top:0,behavior:"instant"});
 }
 function routeFromHash(){return Object.keys(routes).find(k=>"#"+routes[k]===location.hash)||"home";}
 document.querySelectorAll("[data-view]").forEach(button=>button.addEventListener("click",e=>{e.preventDefault();activate(button.dataset.view);}));
 window.addEventListener("hashchange",()=>activate(routeFromHash(),false));
 window.addEventListener("popstate",()=>activate(routeFromHash(),false));
 fillSelect($("category"),categories,"Selecione uma categoria");
 function setIdentity(value){
   historyRequest++;historyDetailRequest++;
   user=value?.role==="user"?value:null;
   $("linked-mode").disabled=!user;
   if(!user){document.querySelector('input[name="mode"][value="anonymous"]').checked=true;}
   $("linked-help").textContent=user?"O relato ficará no seu histórico e seu apelido será visível aos administradores.":"Entre em sua conta para utilizar esta opção.";
   $("link-account").hidden=Boolean(user);
   $("account-nav").textContent=user?"Minha conta":"Entrar";
   if(active==="account")renderAccount();
 }
 $("description").addEventListener("input",()=>{$("char-count").textContent=$("description").value.length+" / 5000";});
 $("report-form").addEventListener("submit",async e=>{
   e.preventDefault();const form=e.currentTarget,button=form.querySelector('button[type="submit"]');button.disabled=true;
   feedback($("report-message"));
   try{
     const linked=form.elements.mode.value==="linked";
     const result=await api("/api/reports",{method:"POST",body:{category:$("category").value,description:$("description").value,linked},csrf:linked?user?.csrf:null});
     lastCode=result.code;$("new-code").textContent=result.code;
     $("new-reference").textContent="Protocolo público: "+result.reference+(result.linked?" · Vinculado à conta":" · Sem vínculo com conta");
     $("report-card").hidden=true;$("report-success").hidden=false;
     form.reset();$("char-count").textContent="0 / 5000";$("report-success").focus();
   }catch(error){feedback($("report-message"),error.message);}
   finally{button.disabled=false;}
 });
 $("copy-code").addEventListener("click",async()=>{
   if(!lastCode)return;
   try{await navigator.clipboard.writeText(lastCode);feedback($("copy-message"),"Código copiado.",true);}
   catch{const selection=window.getSelection(),range=document.createRange();range.selectNodeContents($("new-code"));selection.removeAllRanges();selection.addRange(range);feedback($("copy-message"),"Selecione e copie o código manualmente.",true);}
 });
 $("track-new").addEventListener("click",()=>{const code=lastCode;activate("track");if(code){$("track-code").value=code;$("track-code").focus();}});
 $("track-form").addEventListener("submit",async e=>{
   e.preventDefault();const button=e.currentTarget.querySelector('button[type="submit"]');button.disabled=true;feedback($("track-message"));$("track-result").hidden=true;
   try{
     const report=await api("/api/reports/track",{method:"POST",body:{code:$("track-code").value.trim()}});
     renderPublicReport($("track-result"),report);$("track-code").value="";$("track-result").focus();
   }catch(error){feedback($("track-message"),error.message);}
   finally{button.disabled=false;}
 });
 function changeMode(next){
   mode=next;feedback($("auth-message"));$("password").value="";
   const register=mode==="register";
   $("login-tab").classList.toggle("active",!register);$("register-tab").classList.toggle("active",register);
   $("login-tab").setAttribute("aria-pressed",String(!register));$("register-tab").setAttribute("aria-pressed",String(register));
   $("register-note").hidden=!register;$("password").minLength=register?12:1;
   $("password").autocomplete=register?"new-password":"current-password";
   $("password-help").textContent=register?"Escolha uma senha com 12 a 128 caracteres.":"Informe sua senha.";
   $("auth-submit").textContent=register?"Criar conta":"Entrar";
 }
 $("login-tab").addEventListener("click",()=>changeMode("login"));
 $("register-tab").addEventListener("click",()=>changeMode("register"));
 $("auth-form").addEventListener("submit",async e=>{
   e.preventDefault();const form=e.currentTarget;$("auth-submit").disabled=true;feedback($("auth-message"));
   try{
     const data=await api("/api/auth/"+mode,{method:"POST",body:{username:$("username").value,password:$("password").value}});
     form.reset();historyPage=1;setIdentity(data.user);
   }catch(error){feedback($("auth-message"),error.message);}
   finally{$("auth-submit").disabled=false;}
 });
 async function renderHistory(){
   if(!user)return;
   const requestId=++historyRequest;
   feedback($("history-message"));$("history-list").replaceChildren(el("p","empty","Carregando…"));$("history-result").hidden=true;
   try{
     const data=await api("/api/account/reports?page="+historyPage);
     if(requestId!==historyRequest||!user)return;
     historyTotal=data.total;const list=$("history-list");list.replaceChildren();
     if(!data.items.length) list.append(el("p","empty","Nenhum relato vinculado nesta página."));
     for(const item of data.items){
       const button=el("button","history-item");button.type="button";
       const col=el("span","");col.append(el("strong","",item.reference),el("small","muted",(categories[item.category]||item.category)+" · "+formatDate(item.created_at)));
       button.append(col,badge(item.status));
       button.addEventListener("click",async()=>{
         const detailId=++historyDetailRequest;
         feedback($("history-message"));
         try{const report=await api("/api/account/reports/"+encodeURIComponent(item.reference));if(user&&requestId===historyRequest&&detailId===historyDetailRequest){renderPublicReport($("history-result"),report);$("history-result").scrollIntoView({block:"nearest"});}}
         catch(error){if(user&&detailId===historyDetailRequest)feedback($("history-message"),error.message);}
       });list.append(button);
     }
     $("history-pagination").hidden=historyTotal<=data.page_size;
     $("history-page").textContent="Página "+data.page;
     $("history-prev").disabled=historyPage<=1;$("history-next").disabled=historyPage*data.page_size>=historyTotal;
   }catch(error){if(requestId!==historyRequest)return;if(error.status===401)setIdentity(null);else feedback($("history-message"),error.message);}
 }
 function renderAccount(){
   $("account-auth").hidden=Boolean(user);$("account-history").hidden=!user;
   if(user){$("account-name").textContent=user.username;renderHistory();}
   else{$("account-name").textContent="";$("history-list").replaceChildren();$("history-result").replaceChildren();$("history-result").hidden=true;}
 }
 $("history-prev").addEventListener("click",()=>{if(historyPage>1){historyPage--;renderHistory();}});
 $("history-next").addEventListener("click",()=>{if(historyPage*30<historyTotal){historyPage++;renderHistory();}});
 $("logout").addEventListener("click",async()=>{
   try{await api("/api/auth/logout",{method:"POST",body:{},csrf:user.csrf});historyPage=1;setIdentity(null);}
   catch(error){if(error.status===401)setIdentity(null);else feedback($("history-message"),error.message);}
 });
 activate(routeFromHash(),false);
 api("/api/session").then(data=>setIdentity(data.user)).catch(()=>setIdentity(null));
})();
