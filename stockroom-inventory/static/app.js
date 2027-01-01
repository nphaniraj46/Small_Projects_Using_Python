const $=s=>document.querySelector(s), tabs=[...document.querySelectorAll('nav button')];
const dialog=$('dialog'), rows=$('#rows'), form=$('form');
let products=[], page=0, submit;
function el(tag,text,parent){
 const node=document.createElement(tag);
 node.textContent=text;
 parent.append(node);
 return node;
}
async function api(path,method='GET',body){
 const res=await fetch('/api/'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const value=await res.json();
 if(!res.ok)throw Error(value.error||'Request failed');
 return value;
}
function table(head,items,render){
 const t=el('table','',rows), tr=t.createTHead().insertRow();
 head.forEach(h=>el('th',h,tr));
 const body=t.createTBody();
 items.forEach(i=>render(body.insertRow(),i));
 if(!items.length)el('div',page?'No movements yet. Adjust a product to record one.':'No matching products.',rows);
}
function draw(){
 rows.replaceChildren();
 const items=products.filter(p=>(p.name+' '+p.sku).toLowerCase().includes($('#search').value.toLowerCase().trim()) &&
 ({all:true,available:p.stock>0,low:p.stock>0&&p.stock<=5,out:!p.stock})[$('#filter').value]);
 table(['Product','SKU','Units','Status','Actions'],items,(tr,p)=>{
  for(const v of [p.name,p.sku,p.stock])el('td',v,tr);
  const tag=el('em',!p.stock?'Out of stock':p.stock<=5?'Low stock':'In stock',tr.insertCell());
  tag.className=!p.stock?'out':p.stock<=5?'low':'';
  const box=tr.insertCell(), url='products/'+p.id;
  el('button','Adjust',box).onclick=()=>openForm('Adjust '+p.sku,[['delta','Change in units (+ or -)','number'],['reason','Reason','text','Stock count']],d=>api(url+'/stock','POST',{delta:Number(d.delta),reason:d.reason}));
  el('button','Edit',box).onclick=()=>openForm('Rename product',[['name','Product name','text',p.name]],d=>api(url,'PATCH',d));
  el('button','Delete',box).onclick=()=>openForm('Delete '+p.sku+'?',[],()=>api(url,'DELETE'),'Delete');
 });
}
function openForm(title,fields,action,verb='Save'){
 $('h2').textContent=title; $('#fields').replaceChildren();$('form p').textContent='';
 for(const [key,name,type,value=''] of fields){
  const input=el('input','',el('label',name,$('#fields')));
  Object.assign(input,{name:key,type,required:true,value,maxLength:key==='sku'?24:60});
  if(key==='stock')input.min=0;
 }
 $('button[type=submit]').textContent=verb; submit=action;dialog.showModal();
}
$('#cancel').onclick=()=>dialog.close();
form.onsubmit=async e=>{
 e.preventDefault();const btn=$('button[type=submit]');btn.disabled=true;
 try{await submit(Object.fromEntries(new FormData(form)));dialog.close();await load()}
 catch(err){$('form p').textContent=err.message}finally{btn.disabled=false}
};
$('#reset').onclick=()=>openForm('Restore the six sample products?',[],()=>api('reset','POST',{}),'Reset');
$('#add').onclick=()=>openForm('New product',[['name','Product name','text'],['sku','SKU','text'],['stock','Opening units','number',0]],async d=>{
 await api('products','POST',{...d,stock:Number(d.stock)});$('#search').value='';$('#filter').value='all';page=0;
});
function render(){
 rows.replaceChildren();$('#tools').style.display=page?'none':'flex';
 tabs.forEach((b,i)=>b.classList.toggle('active',page===i));
 if(!page)return draw();
 if(page===1)return api('transactions').then(items=>{
  if(page===1)table(['SKU','Reason','Change','Balance','Time (UTC)'],items,(tr,m)=>{
   for(const v of [m.sku,m.reason,m.delta>0?'+'+m.delta:m.delta,m.balance,m.created])el('td',v,tr);
  });
 });
 const box=el('div','',rows);
 el('h2','API explorer',box);
 const select=el('select','',box);select.setAttribute('aria-label','GET endpoint');
 for(const path of ['products','products?status=low','products?status=out','transactions',...products.map(p=>'products/'+p.id)])
  el('option','GET /api/'+path,select).value=path;
 const pre=el('pre','',box);
 select.onchange=async()=>{try{pre.textContent=JSON.stringify(await api(select.value),null,2)}catch(e){pre.textContent=e.message}};
 select.onchange();
 for(const s of ['POST /api/products   {"name":"Cable","sku":"C-10","stock":5}','PATCH /api/products/{id}   {"name":"Charging cable"}','POST /api/products/{id}/stock   {"delta":-2,"reason":"Sale"}','DELETE /api/products/{id}   (zero stock only)'])el('code',s,box);
}
function fail(e){$('#message').textContent=e.message}
async function load(){
 try{
  $('#message').textContent='';products=await api('products');
  const counts=[products.length,products.reduce((n,p)=>n+p.stock,0),products.filter(p=>p.stock>0&&p.stock<=5).length,products.filter(p=>!p.stock).length];
  document.querySelectorAll('strong').forEach((s,i)=>s.textContent=counts[i]);await render();
 }catch(e){fail(e)}
}
tabs.forEach((b,i)=>b.onclick=()=>{page=i;Promise.resolve(render()).catch(fail)});
$('#search').oninput=$('#filter').onchange=draw;
load();
