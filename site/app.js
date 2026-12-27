"use strict";

const catalogPath = "/v2/catalog.json";
const $ = (id) => document.getElementById(id);
const categories = {storage:"网盘存储",metadata:"元数据刮削",subtitle:"字幕引擎",danmaku:"弹幕源",music:"在线音乐",lyrics:"歌词",notification:"推送通知",automation:"自动化",utility:"实用工具",online:"在线资源"};
const runtimes = {"http-sidecar":"HTTP Sidecar","http":"HTTP","node":"Node.js","native":"原生","native-rust":"原生 Rust","wasm":"WebAssembly","wasi":"WASI"};
const platformLabels = {"x86_64-unknown-linux-gnu":"Linux AMD64","aarch64-unknown-linux-gnu":"Linux ARM64","x86_64-unknown-linux-musl":"Linux AMD64 (musl)","aarch64-unknown-linux-musl":"Linux ARM64 (musl)",any:"通用","linux-amd64":"Linux AMD64","linux-arm64":"Linux ARM64"};
const auditLabels = {unverified:"未独立审计",verified:"已审计",community_reviewed:"社区评审",ci_reproducible:"CI 可复现"};
const pricingLabels = {free:"免费",donation:"赞助",freemium:"基础免费",paid_external:"外部付费"};
const sandboxLabels = {host_process:"宿主进程",sandboxed:"沙箱",wasm:"WebAssembly"};

const state = {plugins:[], sort:"latest", status:"loading", revocations:[], error:"", epoch:0, previousFocus:null};
let toastTimeout;

function el(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined && value !== null) node.textContent = String(value);
  return node;
}
function string(value, fallback="未声明") {
  return typeof value === "string" && value.trim() ? value : fallback;
}
function label(map, value, fallback="未声明") { return typeof value==="string" && value ? map[value] || value : fallback; }
function arr(a){ return Array.isArray(a)?a:[]; }
function httpsURL(value){
  if(typeof value !== "string" || !value) return null;
  try { const u = new URL(value); return u.protocol === "https:" && !u.username && !u.password ? u.href : null; }
  catch { return null; }
}
function dateLabel(value){
  const d = new Date(value);
  return value && !Number.isNaN(d.valueOf()) ? new Intl.DateTimeFormat("zh-CN",{year:"numeric",month:"2-digit",day:"2-digit",timeZone:"Asia/Shanghai"}).format(d).replace(/\//g,".") : "未声明";
}
function sizeLabel(value){
  if(typeof value!=="number" || !Number.isFinite(value) || value<0) return "未声明";
  if(value>=1024*1024) return (value/1024/1024).toFixed(2)+" MB";
  if(value>=1024) return (value/1024).toFixed(1)+" KB";
  return value+" B";
}
function makeLink(text, url, className) {
  const a=el("a",className,text);
  a.href=url;a.target="_blank";a.rel="noopener noreferrer";
  return a;
}
function showToast(message){
  clearTimeout(toastTimeout);
  const toast=$("toast");toast.hidden=false;toast.textContent=message;
  toastTimeout=setTimeout(()=>{toast.hidden=true;},3000);
}
async function copy(value, input=null){
  try {
    if(navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(value); }
    else {
      const temp=document.createElement("textarea");
      temp.value=value;temp.style.position="fixed";temp.style.opacity="0";
      document.body.append(temp);temp.select();
      const ok=document.execCommand("copy");temp.remove();
      if(!ok) throw new Error("copy failed");
    }
    showToast("已复制到剪贴板");
  } catch {
    if(input){input.focus();const range=document.createRange();range.selectNodeContents(input);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);showToast("未能自动复制，已选中地址，请手动复制。");}
    else showToast("未能自动复制，请选中文本手动复制。");
  }
}

const rawSource="https://raw.githubusercontent.com/iLay1678/fbz-plugins/main/v2/catalog.json";
const host=location.hostname.toLowerCase();
const isLocal=host==="localhost"||host.endsWith(".localhost")||/^127\./.test(host)||host==="[::1]"||host==="::1";
const useSignedSource=location.protocol==="https:"&&!isLocal;
const sourceUrl=useSignedSource?new URL(catalogPath,location.origin).href:rawSource;
if(!useSignedSource){
  $("source-label").textContent="GitHub Raw 兼容源";
  $("source-help").textContent="当前为本地或非 HTTPS 预览；此兼容源无目录签名响应头。";
}
$("source-display").textContent=sourceUrl;
$("copy-source").addEventListener("click",()=>copy(sourceUrl,$("source-display")));
$("copy-top").addEventListener("click",()=>copy(sourceUrl,$("source-display")));
$("copy-install").addEventListener("click",()=>copy(sourceUrl,$("source-display")));

function savedTheme(){ try { return localStorage.getItem("ilay-fbz-theme"); }catch{return null;} }
function applyTheme(current) {
  document.documentElement.dataset.theme=current;
  const dark=current==="dark";
  const toggle=$("theme-toggle");
  toggle.setAttribute("aria-label",dark?"切换为浅色模式":"切换为深色模式");
  toggle.title=toggle.getAttribute("aria-label");
  // Static, bundled SVG markup only. No catalog data is inserted as HTML.
  toggle.innerHTML=dark
    ? '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.8"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19m0-14-1.4 1.4M6.4 17.6 5 19" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>'
    : '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M20.8 14.1A8.9 8.9 0 0 1 9.9 3.2a9 9 0 1 0 10.9 10.9Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  document.querySelector('meta[name="theme-color"]').content=dark?"#111815":"#f5f7f6";
}
const systemTheme=window.matchMedia("(prefers-color-scheme: dark)");
const initial=savedTheme();
applyTheme(["light","dark"].includes(initial)?initial:systemTheme.matches?"dark":"light");
$("theme-toggle").addEventListener("click",()=>{
  const next=document.documentElement.dataset.theme==="dark"?"light":"dark";
  applyTheme(next);try{localStorage.setItem("ilay-fbz-theme",next);}catch{}
});
systemTheme.addEventListener?.("change",event=>{ if(!savedTheme())applyTheme(event.matches?"dark":"light"); });

function setStatus(level,message,note){
  const node=$("catalog-state");node.dataset.status=level;node.querySelector("span").textContent=message;
  $("signature-note").textContent=note;
}
function hexBytes(hex){
  if(typeof hex!=="string" || hex.length%2!==0 || !/^[0-9a-f]+$/i.test(hex)) throw new Error("invalid hex");
  return Uint8Array.from(hex.match(/.{2}/g),part=>parseInt(part,16));
}
function bytesHex(bytes){return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,"0")).join("");}
async function inspectSignature(response, bytes, catalog){
  const headerHash=response.headers.get("X-FBZ-Hub-Catalog-Sha256");
  const headerSig=response.headers.get("X-FBZ-Hub-Signature");
  const hubKey=catalog.hub.publicKeyHex;
  if(!headerHash && !headerSig){
    return {level:"warn",message:"目录已读取 · 无签名头",note:"当前响应未提供目录签名头（例如本地预览或静态兼容源）。可浏览元数据，但应通过可信签名市场源安装。"};
  }
  if(!headerHash || !headerSig || !/^[0-9a-f]{64}$/i.test(headerHash)
    || typeof hubKey!=="string" || !/^[0-9a-f]{64}$/i.test(hubKey)
    || !/^ed25519:[a-zA-Z0-9_.-]+:[0-9a-f]{128}$/i.test(headerSig)){
    throw new Error("目录签名信息不完整或格式错误");
  }
  if(!window.crypto?.subtle){
    return {level:"warn",message:"已读取 · 浏览器未验签",note:"响应包含目录签名头，但当前浏览器不支持 Web Crypto。请由 FBZ 验证签名与可信公钥。"};
  }
  const digest=bytesHex(await crypto.subtle.digest("SHA-256",bytes));
  if(digest.toLowerCase()!==headerHash.toLowerCase()) throw new Error("目录 SHA-256 与响应头不一致");
  try {
    const key=await crypto.subtle.importKey("raw",hexBytes(hubKey),{name:"Ed25519"},false,["verify"]);
    const signature=hexBytes(headerSig.split(":")[2]);
    const message=new TextEncoder().encode("fbz-hub-catalog-v2\n"+digest);
    if(!await crypto.subtle.verify({name:"Ed25519"},key,signature,message)) throw new Error("目录 Ed25519 签名不一致");
  } catch (error) {
    if(error.name==="NotSupportedError"){
      return {level:"warn",message:"摘要匹配 · 浏览器不支持验签",note:"目录摘要与响应头一致，但浏览器不支持 Ed25519 验签；应由 FBZ 核对签名与可信公钥。"};
    }
    throw error;
  }
  return {level:"ok",message:"目录签名匹配",note:"当前字节的 SHA-256 和 Ed25519 签名与响应头及目录公钥一致。此公钥由目录自己声明，不证明独立信任；仍应在 FBZ 核对可信公钥。"};
}

function validateCatalog(data){
  if(!data || data.schemaVersion!=="2.0" || !data.hub || typeof data.hub!=="object"
   || !Array.isArray(data.plugins) || !Array.isArray(data.revocations)) throw new Error("目录格式不是受支持的 FBZ v2");
  const ids=new Set();
  for(const plugin of data.plugins){
    if(!plugin || typeof plugin!=="object" || typeof plugin.id!=="string" || !plugin.id
      || typeof plugin.name!=="string" || !plugin.name
      || typeof plugin.version!=="string" || !plugin.version || ids.has(plugin.id)) throw new Error("目录插件缺少必要标识或存在重复 ID");
    ids.add(plugin.id);
  }
}
const facetDefinitions = [
  {id:"category",list:"category-list",key:p=>p.category,labels:categories,all:"全部插件",fixed:Object.keys(categories),counts:true},
  {id:"runtime",list:"runtime-list",key:p=>p.runtime,labels:runtimes,all:"全部环境"},
  {id:"pricing-filter",list:"pricing-list",key:p=>p.pricing?.model,labels:pricingLabels,all:"全部价格",fixed:Object.keys(pricingLabels)}
];
function updateFacets(){
  for(const facet of facetDefinitions){
    const select=$(facet.id),previous=select.value;
    const values=[...new Set([...(facet.fixed||[]),...state.plugins.map(facet.key).filter(v=>typeof v==="string"&&v)])];
    select.replaceChildren(new Option(facet.all,""));
    values.forEach(v=>select.add(new Option(label(facet.labels,v),v)));
    if(values.includes(previous)) select.value=previous;
  }
  renderFacets();
}
function renderFacets(){
  for(const facet of facetDefinitions){
    const select=$(facet.id),list=$(facet.list),selected=select.value;
    list.replaceChildren();
    for(const option of select.options){
      const value=option.value,button=el("button","facet-button");
      button.type="button";button.setAttribute("aria-pressed",String(value===selected));
      if(facet.id==="runtime" && value) button.append(el("i","runtime-dot"));
      button.append(el("span","",option.textContent));
      if(facet.counts)button.append(el("small","facet-count",state.status==="ready" ? String(value?state.plugins.filter(p=>facet.key(p)===value).length:state.plugins.length):"—"));
      button.addEventListener("click",()=>{select.value=value;render();list.querySelector('[aria-pressed="true"]')?.focus();});
      list.append(button);
    }
  }
}
function filterRating(p){const r=p.rating;return Number.isFinite(r?.average)&&Number.isSafeInteger(r?.count)&&r.count>0?r.average:-1;}
function filterCount(p){const count=p.rating?.count;return Number.isSafeInteger(count)&&count>0?count:0;}
function sortPlugins(a,b){
  if(state.sort==="name")return a.name.localeCompare(b.name,"zh-CN");
  if(state.sort==="rating"){
    const diff=filterRating(b)-filterRating(a)||filterCount(b)-filterCount(a);
    if(diff)return diff;
  }
  return (Date.parse(b.release?.publishedAt)||0)-(Date.parse(a.release?.publishedAt)||0)||a.name.localeCompare(b.name,"zh-CN");
}
function pluginPlatforms(p){
  return arr(p.compatibility?.platforms).map(v=>label(platformLabels,v)).join("、") || "未声明";
}
function pluginTags(p){
  return arr(p.tags).filter(v=>typeof v==="string" && v.trim()).slice(0,8);
}
function pluginRating(p){
  // A score of 0 with no votes is not a rating. Only display a catalog-provided real count.
  const count=p.rating?.count, average=p.rating?.average;
  return Number.isFinite(count)&&count>0&&Number.isFinite(average) ? average.toFixed(1)+" / 5（"+count+" 条）" :"暂无评分";
}
function isRevoked(p) {
  // Keep revocations visible. Block downloads for explicit matching IDs, versions,
  // publisher key IDs, package digest, or public key when present in catalog records.
  const matching=new Set([p.id,p.publisher?.keyId,p.publisher?.publicKeyHex,p.checksumSha256].filter(Boolean));
  return state.revocations.some(item=>{
    if(typeof item==="string") return matching.has(item);
    if(!item || typeof item!=="object")return false;
    if((item.pluginId===p.id || item.id===p.id) && (!item.version || item.version===p.version))return true;
    return ["keyId","publisherKeyId","publicKeyHex","checksumSha256","sha256"].some(k=>typeof item[k]==="string"&&matching.has(item[k]));
  });
}
function canDownload(p) {
  return state.status==="ready"&&!isRevoked(p)&&httpsURL(p.downloadUrl)&&
    typeof p.checksumSha256==="string"&&/^[0-9a-f]{64}$/i.test(p.checksumSha256)&&
    typeof p.signature==="string"&&/^ed25519:[a-zA-Z0-9_.-]+:[0-9a-f]{128}$/i.test(p.signature);
}

function appendMeta(node, labelText, value) {
  const div=el("div");div.append(el("span","",labelText),el("strong","",value));node.append(div);
}

function makeCard(p){
  const article=el("article","plugin-card");
  const top=el("div","card-top");
  const icon=el("div","plugin-icon");
  icon.setAttribute("aria-hidden","true");
  // Render a simple text monogram rather than loading remote icon URLs.
  icon.textContent=p.id.split(".").at(-1).replace(/[^a-zA-Z0-9]/g,"").slice(0,3).toUpperCase()||"FBZ";
  const text=el("div","card-top-text");const title=el("h3"),titleButton=el("button","card-title-button",p.name);
  titleButton.type="button";titleButton.addEventListener("click",()=>openDetails(p));title.append(titleButton,el("span","version","v"+p.version));
  text.append(title,el("span","plugin-id",p.id));
  const rating=el("span","rating-badge",filterCount(p)?"★ "+filterRating(p).toFixed(1)+" · "+filterCount(p):"☆ —");
  rating.title=pluginRating(p);rating.setAttribute("aria-label",pluginRating(p));
  top.append(icon,text,rating);
  article.append(top,el("p","plugin-desc",string(p.description,"暂无描述")));
  const tags=el("div","tags");tags.append(el("span","tag emphasis",label(categories,p.category)));
  for(const tag of pluginTags(p))tags.append(el("span","tag",tag));
  if(isRevoked(p))tags.append(el("span","tag warning","目录已吊销"));
  article.append(tags);
  const meta=el("div","card-meta");
  appendMeta(meta,"运行环境",label(sandboxLabels,p.security?.sandboxLevel)+" · "+label(runtimes,p.runtime));
  appendMeta(meta,"兼容平台",pluginPlatforms(p));
  appendMeta(meta,"发布者",string(p.publisher?.handle,string(p.author)));
  appendMeta(meta,"更新日期",dateLabel(p.release?.publishedAt));
  article.append(meta);
  const actions=el("div","card-actions");
  const details=el("button","button quiet","查看详情");details.type="button";details.addEventListener("click",()=>openDetails(p));
  if(canDownload(p)){
    actions.append(makeLink("下载 ZIP · "+sizeLabel(p.release?.sizeBytes),httpsURL(p.downloadUrl),"button primary"));
  }else{
    const disabled=el("button","button quiet",isRevoked(p)?"已吊销，下载不可用":"缺少有效下载信息");
    disabled.type="button";disabled.disabled=true;actions.append(disabled);
  }
  actions.append(details,el("span","pricing",string(p.pricing?.priceLabel,label(pricingLabels,p.pricing?.model,""))));
  article.append(actions);
  return article;
}

function setEmpty(title,message,actionText,action){
  $("empty-title").textContent=title;$("empty-message").textContent=message;
  const b=$("empty-action");b.hidden=!actionText;b.textContent=actionText||"";b.onclick=action||null;
  $("empty-state").hidden=false;$("plugin-grid").replaceChildren();
}
function clearFilters(){$("search").value="";for(const f of facetDefinitions)$(f.id).value="";render();}
function render(){
  renderFacets();
  const grid=$("plugin-grid");grid.setAttribute("aria-busy",state.status==="loading"?"true":"false");
  $("empty-state").hidden=true;grid.replaceChildren();
  if(state.status==="loading"){
    $("result-count").textContent="—";$("result-summary").textContent="正在获取目录…";
    setEmpty("正在加载插件","请稍候，正在从市场源读取真实数据。","",null);
    return;
  }
  if(state.status==="error"){
    $("result-count").textContent="—";$("result-summary").textContent="读取失败";
    setEmpty("暂时无法读取目录",state.error||"请检查网络连接或稍后重试。","重试",loadCatalog);
    return;
  }
  const query=$("search").value.trim().toLocaleLowerCase();
  const category=$("category").value,runtime=$("runtime").value,pricing=$("pricing-filter").value;
  const plugins=state.plugins.filter(p=>{
    const search= [p.id,p.name,p.description,p.author,p.publisher?.handle,p.category,label(categories,p.category),
      p.runtime,label(runtimes,p.runtime),pluginPlatforms(p),...pluginTags(p)].filter(v=>typeof v==="string").join("\n").toLocaleLowerCase();
    return (!query || query.split(/\s+/).every(w=>search.includes(w)))&&(!category||p.category===category)&&(!runtime||p.runtime===runtime)&&(!pricing||p.pricing?.model===pricing);
  }).sort(sortPlugins);
  $("catalog-title").textContent=query?"搜索结果":category?label(categories,category):"全部插件";
  $("result-count").textContent=String(plugins.length);
  $("result-summary").textContent="显示 "+plugins.length+" / "+state.plugins.length+" 个插件";
  if(!state.plugins.length) {
    setEmpty("暂无已收录插件","当前目录还没有插件，后续发布会在这里自动显示。","刷新目录",loadCatalog);
  }else if(!plugins.length){
    setEmpty("未找到匹配插件","试试其他关键词，或重置分类与运行时筛选。","清空筛选",clearFilters);
  }else grid.append(...plugins.map(makeCard));
}

function detailSection(title,parent){
  const node=el("section","detail-section");node.append(el("h3","",title));parent.append(node);return node;
}
function detailData(labelText,value,parent){
  const node=el("div");node.append(el("span","",labelText),el("b","",value));parent.append(node);
}
function detailCopy(labelText,value,parent){
  const node=el("div","code-row"),row=el("div");
  const input=el("code","code-value",string(value));
  node.append(el("label","",labelText));
  row.append(input);
  if(typeof value==="string"&&value){
    const btn=el("button","button quiet","复制");btn.type="button";btn.setAttribute("aria-label","复制"+labelText);btn.addEventListener("click",()=>copy(value));row.append(btn);
  }
  node.append(row);parent.append(node);
}
function openDetails(p){
  const container=$("detail-content");container.replaceChildren();
  $("detail-title").textContent=p.name;
  container.append(el("p","detail-lead",string(p.description,"暂无描述")));
  const basic=detailSection("发行信息",container),grid=el("div","detail-data");
  for(const [k,v] of [["插件 ID",p.id],["版本","v"+p.version],["发布者",string(p.publisher?.handle,string(p.author))],["版本日期",dateLabel(p.release?.publishedAt)],["运行时",label(runtimes,p.runtime)],["兼容平台",pluginPlatforms(p)],["API 版本",string(p.compatibility?.apiVersion)],["适用 FBZ 版本",p.compatibility?.minFbzVersion||p.compatibility?.maxFbzVersion ? (p.compatibility.minFbzVersion||"未声明下限")+" – "+(p.compatibility.maxFbzVersion||"未声明上限"):"未声明，实际兼容性需验证"],["安装包大小",sizeLabel(p.release?.sizeBytes)],["定价",string(p.pricing?.priceLabel,label(pricingLabels,p.pricing?.model))],["评分",pluginRating(p)]])detailData(k,v,grid);
  basic.append(grid);
  const change=detailSection("版本更新",container);change.append(el("p","",string(p.release?.changelog,"暂无版本更新说明")));
  const security=detailSection("安全与权限",container);
  const secGrid=el("div","detail-data");
  detailData("运行边界",label(sandboxLabels,p.security?.sandboxLevel),secGrid);
  detailData("审计状态",label(auditLabels,p.security?.auditStatus),secGrid);
  detailData("源码状态",p.security?.openSource===true?"已声明开源":p.security?.openSource===false?"未公开源码":"未声明",secGrid);
  detailData("吊销状态",isRevoked(p)?"目录存在匹配吊销记录":"未发现匹配吊销记录",secGrid);
  security.append(secGrid);
  const hosts=arr(p.security?.allowedHosts).filter(v=>typeof v==="string");
  security.append(el("p","","声明外连域名："+(hosts.join("、")||"未声明")));
  security.append(el("p","","声明域名不代表宿主机网络限制。实际权限和外连请求由 FBZ 及插件配置决定。"));
  const perms=arr(p.permissions);
  if(perms.length){
    const ul=el("ul");
    for(const perm of perms){
      const li=el("li");li.append(el("strong","",string(perm?.key)),document.createTextNode(" — "+string(perm?.reason,"未说明原因")));ul.append(li);
    }
    security.append(ul);
  }else security.append(el("p","","目录未声明权限项，不代表不需要权限。"));
  const crypt=detailSection("签名与完整性",container);
  crypt.append(el("p","","以下为真实目录中的发行信息；本页不下载或执行插件来验证安装包。请在 FBZ 中核对可信发布者及原包签名。"));
  detailCopy("SHA-256",p.checksumSha256,crypt);detailCopy("发布者 Key ID",p.publisher?.keyId,crypt);detailCopy("发布者公钥",p.publisher?.publicKeyHex,crypt);detailCopy("独立签名",p.signature,crypt);
  const footer=el("div","detail-foot");
  if(canDownload(p))footer.append(makeLink("下载 ZIP",httpsURL(p.downloadUrl),"button primary"));
  if(p.security?.openSource===true && httpsURL(p.security.repoUrl))footer.append(makeLink("源码仓库 ↗",httpsURL(p.security.repoUrl),"button quiet"));
  footer.append(makeLink("查看市场仓库 ↗","https://github.com/iLay1678/fbz-plugins","button quiet"));
  container.append(footer);
  state.previousFocus=document.activeElement;$("plugin-dialog").showModal();$("dialog-close").focus();
}
$("dialog-close").addEventListener("click",()=>$("plugin-dialog").close());
$("plugin-dialog").addEventListener("close",()=>state.previousFocus?.isConnected&&state.previousFocus.focus());
$("plugin-dialog").addEventListener("click",e=>{if(e.target===$("plugin-dialog"))$("plugin-dialog").close();});

async function loadCatalog(){
  const epoch=++state.epoch;
  state.status="loading";state.plugins=[];state.revocations=[];state.error="";
  $("plugin-count").textContent="—";$("publisher-count").textContent="—";$("rating-count").textContent="—";$("hero-date").textContent="—";
  $("hero-protocol").textContent="v2 目录";
  $("reload").disabled=true;
  setStatus("loading","正在获取目录","正在读取目录快照及响应头。");
  render();
  try{
    const response=await fetch(catalogPath,{cache:"no-cache",credentials:"same-origin",headers:{Accept:"application/json"}});
    if(!response.ok) throw new Error("目录请求失败（HTTP "+response.status+"）");
    const bytes=await response.arrayBuffer();
    if(bytes.byteLength>5*1024*1024)throw new Error("目录大小超过浏览器预览限制");
    let data;
    try{data=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));}catch{throw new Error("返回内容不是有效 JSON");}
    validateCatalog(data);
    const integrity=await inspectSignature(response,bytes,data);
    if(epoch!==state.epoch)return;
    state.plugins=data.plugins;state.revocations=data.revocations;state.status="ready";
    $("plugin-count").textContent=String(data.plugins.length);
    $("publisher-count").textContent=String(new Set(data.plugins.map(p=>p.publisher?.publicKeyHex||p.publisher?.handle||p.author).filter(v=>typeof v==="string"&&v)).size);
    $("rating-count").textContent=String(data.plugins.reduce((sum,p)=>sum+filterCount(p),0));
    $("hero-date").textContent=dateLabel(data.generatedAt);
    $("hero-protocol").textContent="v"+data.schemaVersion+" · JSON";
    setStatus(integrity.level,integrity.message,integrity.note);
    if(state.revocations.length){
      $("signature-note").textContent+=" 当前目录包含 "+state.revocations.length+" 条吊销记录，匹配的插件不提供下载。";
    }
    updateFacets();render();
  }catch(error){
    if(epoch!==state.epoch)return;
    state.status="error";state.error=error.name==="TypeError"?"网络请求失败。请稍后重试，或核对市场源地址。":string(error.message,"目录读取失败。");
    setStatus("error","目录读取或验证失败","当前目录未通过读取/完整性检查，暂不展示插件或下载链接。");
    render();
  }finally{if(epoch===state.epoch)$("reload").disabled=false;}
}
$("search").addEventListener("input",render);
$("category").addEventListener("change",render);
$("runtime").addEventListener("change",render);
$("pricing-filter").addEventListener("change",render);
$("reset-filters").addEventListener("click",clearFilters);
for(const button of document.querySelectorAll("[data-sort]")){
  button.addEventListener("click",()=>{state.sort=button.dataset.sort;for(const b of document.querySelectorAll("[data-sort]"))b.setAttribute("aria-pressed",String(b===button));render();});
}
document.addEventListener("keydown",event=>{
  if(event.key!=="/"||event.ctrlKey||event.metaKey||event.altKey||$("plugin-dialog").open||event.target.matches("input,textarea,select,[contenteditable]"))return;
  event.preventDefault();$("search").focus();
});
for(const target of [$("install"),$("trust")]){
  for(const link of document.querySelectorAll('a[href="#'+target.id+'"]'))link.addEventListener("click",()=>{target.open=true;});
  if(location.hash==="#"+target.id)target.open=true;
}
updateFacets();
$("reload").addEventListener("click",loadCatalog);
loadCatalog();
