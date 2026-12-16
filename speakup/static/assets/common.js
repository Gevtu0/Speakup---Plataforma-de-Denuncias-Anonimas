"use strict";
window.SpeakUp = (() => {
  const $ = id => document.getElementById(id);
  const categories = {harassment:"Assédio ou abuso", discrimination:"Discriminação", fraud:"Fraude ou irregularidade", safety:"Segurança e condições de trabalho", ethics:"Conduta ética", other:"Outro assunto"};
  const statuses = {received:"Recebida",reviewing:"Em análise",resolved:"Concluída",closed:"Encerrada"};
  function el(tag, className, text){
    const node=document.createElement(tag);
    if(className) node.className=className;
    if(text!==undefined && text!==null) node.textContent=String(text);
    return node;
  }
  function badge(status){
    const val=Object.hasOwn(statuses,status)?status:"closed";
    return el("span","badge status-"+val,statuses[status]||"Desconhecido");
  }
  function formatDate(value){
    const date=new Date(value);
    if(Number.isNaN(date.valueOf())) return "Data desconhecida";
    return date.toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"short"});
  }
  async function api(url, options={}){
    const headers={Accept:"application/json"};
    if(options.body!==undefined) headers["Content-Type"]="application/json";
    if(options.csrf) headers["X-CSRF-Token"]=options.csrf;
    let response;
    try{
      response=await fetch(url,{method:options.method||"GET",headers,body:options.body===undefined?undefined:JSON.stringify(options.body),credentials:"same-origin",cache:"no-store"});
    }catch{
      throw new Error("Não foi possível conectar ao servidor. Tente novamente.");
    }
    const data=await response.json().catch(()=>({}));
    if(!response.ok){
      const error=new Error(typeof data.detail==="string"?data.detail:"Não foi possível concluir a operação.");
      error.status=response.status;
      throw error;
    }
    return data;
  }
  function feedback(node,message="",ok=false){
    node.textContent=message;
    node.hidden=!message;
    node.classList.toggle("ok",ok);
  }
  function fillSelect(node,values,placeholder){
    node.replaceChildren();
    if(placeholder!==undefined){const option=el("option","",placeholder);option.value="";node.append(option);}
    for(const [key,label] of Object.entries(values)){
      const option=el("option","",label);option.value=key;node.append(option);
    }
  }
  function renderTimeline(events,administrative=false){
    const root=el("div","");
    root.append(el("h3","","Histórico de atualizações"));
    const list=el("ol","timeline");
    for(const e of events||[]){
      const li=el("li","");
      const title=el("strong","",statuses[e.status]||e.status);
      const occurred=el("time","",formatDate(e.created_at));occurred.dateTime=e.created_at;
      li.append(title,occurred,el("p","",e.public_note));
      if(administrative&&e.actor) li.append(el("p","muted","Administrado por: "+e.actor));
      if(administrative&&e.internal_note) li.append(el("p","internal-note","Nota interna: "+e.internal_note));
      list.append(li);
    }
    root.append(list);return root;
  }
  function renderPublicReport(node,report){
    node.replaceChildren();
    const header=el("div","meta-row");header.append(el("h2","",report.reference),badge(report.status));
    node.append(header,el("p","muted",(categories[report.category]||report.category)+" · Registrado em "+formatDate(report.created_at)),renderTimeline(report.events));
    node.hidden=false;
  }
  return {$,categories,statuses,el,badge,formatDate,api,feedback,fillSelect,renderTimeline,renderPublicReport};
})();
