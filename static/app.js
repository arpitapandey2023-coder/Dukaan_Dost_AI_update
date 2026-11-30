const $ = id => document.getElementById(id);
let pendingAction = null;
const money = value => "₹" + Number(value || 0).toLocaleString("en-IN", {maximumFractionDigits:2});
async function api(path, options={}) {
  const response = await fetch(path, {headers:{"Content-Type":"application/json"}, ...options});
  const data = await response.json().catch(()=>({error:"Server se valid response nahi mila."}));
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
const post = (path, body) => api(path, {method:"POST", body:JSON.stringify(body)});
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function showMessage(message, error=false) {
  $("message").innerHTML = `<span class="response-dot" style="${error ? "background:#d97757" : ""}"></span><span>${esc(message)}</span>`;
}
async function refreshAll() {
  try {
    const [dash, customers, products, transactions] = await Promise.all([
      api("/api/dashboard"), api("/api/customers"), api("/api/products"), api("/api/transactions")
    ]);
    $("sales").textContent=money(dash.sales); $("expenses").textContent=money(dash.expenses);
    $("udhar").textContent=money(dash.udhar); $("lowStock").textContent=dash.low_stock;
    $("customerCount").textContent=dash.customer_count; $("productCount").textContent=dash.product_count;
    $("quickProductCount").textContent=dash.product_count;
    $("customersTable").innerHTML = customers.length ? `<table><thead><tr><th>CUSTOMER</th><th>PHONE</th><th>UDHAR BALANCE</th></tr></thead><tbody>${customers.map(c=>`<tr><td><strong>${esc(c.name)}</strong></td><td>${esc(c.phone||"—")}</td><td class="amount">${money(c.balance)}</td></tr>`).join("")}</tbody></table>` : `<p class="empty">No customers added yet.</p>`;
    $("productsTable").innerHTML = products.length ? `<table><thead><tr><th>PRODUCT</th><th>AVAILABLE</th><th>STATUS</th></tr></thead><tbody>${products.map(p=>`<tr><td><strong>${esc(p.name)}</strong></td><td>${Number(p.quantity)} ${esc(p.unit)}</td><td><span class="status-pill ${p.quantity<=p.low_stock_at?"low":""}">${p.quantity<=p.low_stock_at?"Low stock":"In stock"}</span></td></tr>`).join("")}</tbody></table>` : `<p class="empty">No products added yet.</p>`;
    $("transactionsTable").innerHTML = transactions.length ? `<table><thead><tr><th>TYPE</th><th>DETAILS</th><th>AMOUNT</th><th>DATE</th></tr></thead><tbody>${transactions.slice(0,10).map(t=>`<tr><td><span class="status-pill">${esc(t.kind)}</span></td><td>${esc(t.customer_name||t.product_name||t.description)}</td><td class="amount">${money(t.amount)}</td><td>${esc(t.created_at)}</td></tr>`).join("")}</tbody></table>` : `<p class="empty">No confirmed transactions yet.</p>`;
  } catch(error) { showMessage(error.message,true); }
}
async function processCommand(text) {
  const command = (text ?? $("command").value).trim();
  if(!command) { showMessage("Pehle command type ya speak karein.",true); return; }
  pendingAction=null; $("confirmArea").hidden=true; showMessage("Command samajh raha hoon...");
  try {
    const result=await post("/api/command",{text:command});
    showMessage(result.message);
    if(["credit","repayment","sale","expense","stock"].includes(result.action)) {
      pendingAction=result; $("confirmArea").hidden=false;
    }
  } catch(error) { showMessage(error.message,true); }
}
$("send").addEventListener("click",()=>processCommand());
$("command").addEventListener("keydown",event=>{if(event.key==="Enter")processCommand();});
document.querySelectorAll("[data-command]").forEach(button=>button.addEventListener("click",()=>{$("command").value=button.dataset.command;processCommand(button.dataset.command);}));
$("confirm").addEventListener("click",async()=>{
  if(!pendingAction)return;
  const action=pendingAction; $("confirm").disabled=true;
  try {
    const result=await post("/api/transaction",{kind:action.action,customer_id:action.customer_id,product_id:action.product_id,amount:action.amount,description:action.description});
    pendingAction=null; $("confirmArea").hidden=true; $("command").value="";
    showMessage(result.message); await refreshAll();
  } catch(error) { showMessage(error.message,true); }
  finally { $("confirm").disabled=false; }
});
$("cancel").addEventListener("click",()=>{pendingAction=null;$("confirmArea").hidden=true;showMessage("Transaction cancel kar diya.");});
$("mic").addEventListener("click",()=>{
  const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SpeechRecognition){showMessage("Is browser mein voice input available nahi. Aap type karke command bhej sakte hain.",true);return;}
  const recognition=new SpeechRecognition(); recognition.lang="hi-IN"; recognition.interimResults=false; recognition.maxAlternatives=1;
  $("mic").disabled=true; showMessage("Sun raha hoon... boliye.");
  recognition.onresult=event=>{$("command").value=event.results[0][0].transcript;showMessage("Aapki baat mil gayi. Send dabakar confirm karein.");};
  recognition.onerror=()=>showMessage("Voice clear nahi mili. Dobara try karein ya type karein.",true);
  recognition.onend=()=>{$("mic").disabled=false;}; recognition.start();
});
$("showCustomerForm").addEventListener("click",()=>{$("customerFormWrap").hidden=!$("customerFormWrap").hidden;});
$("showProductForm").addEventListener("click",()=>{$("productFormWrap").hidden=!$("productFormWrap").hidden;});
$("customerForm").addEventListener("submit",async event=>{event.preventDefault();try{await post("/api/customers",{name:$("customerName").value,phone:$("customerPhone").value});$("customerForm").reset();$("customerFormWrap").hidden=true;showMessage("Customer successfully add ho gaya.");await refreshAll();}catch(error){showMessage(error.message,true);}});
$("productForm").addEventListener("submit",async event=>{event.preventDefault();try{await post("/api/products",{name:$("productName").value,quantity:$("productQty").value,unit:$("productUnit").value||"pcs"});$("productForm").reset();$("productUnit").value="pcs";$("productFormWrap").hidden=true;showMessage("Product successfully add ho gaya.");await refreshAll();}catch(error){showMessage(error.message,true);}});
$("refresh").addEventListener("click",refreshAll);
$("today").textContent=new Date().toLocaleDateString("en-IN",{weekday:"short",day:"numeric",month:"short",year:"numeric"});
refreshAll();