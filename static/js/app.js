// Mente em Foco: interface. Regras, moderação, pontuação e mensagens ficam no servidor (Python).
// Aqui só ficam a tela, a voz do navegador (Web Speech API) e a memória da aba.
const $=s=>document.querySelector(s);
let CH=[],CFG=null;
let rated=0,ratingId="";
const S={ch:0,role:"estudante",id:"",token:"",msgs:[],voice:true,busy:false,on:false,n:0,ctx:null,
 human:false,lastSeq:0,seen:new Set(),poll:null,queuePoll:null,pollBusy:false,pollWarn:false,
 listenerBadge:"",trainingLoading:false,reflectionSummary:"",reflectionTopics:[]};

async function api(path,body,headers={}){
 const options={cache:"no-store",headers:{...headers}};
 if(body!==undefined){options.method="POST";options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body)}
 const r=await fetch(path,options);
 if(!r.ok)throw new Error(r.status);return r.json()}

// ---------- elenco
function buildCast(){
 const cast=$(".cast");
 CH.forEach((c,i)=>{const b=document.createElement("button");b.className="pick";b.style.setProperty("--c",c.c);b.setAttribute("aria-pressed",i===S.ch);
  const panel=document.createElement("div"),img=document.createElement("img"),name=document.createElement("b"),tag=document.createElement("span");
  panel.className="panel";img.alt=`Personagem ${c.n}`;img.src=c.img;name.textContent=c.n;tag.textContent=c.t;
  panel.append(img);b.append(panel,name,tag);
  b.onclick=()=>{S.ch=i;cast.querySelectorAll(".pick").forEach((x,j)=>x.setAttribute("aria-pressed",j===i))};cast.append(b)})}

(async()=>{
 try{CFG=await api("/api/config");CH=CFG.personas}
 catch(e){$("#home .note").textContent="Não foi possível carregar o servidor. Recarregue a página.";return}
 buildCast();initMic();if(location.hash)fromHash()})();

// ---------- utilidades da conversa
function mem(){$("#mem").textContent=S.human?"Chat temporário entre colegas":"Conversa com personagem"}
function add(w,t){S.msgs.push({w,t});const d=document.createElement("div");d.className="b "+w;d.textContent=t;$("#log").append(d);$("#log").scrollTop=1e5;mem()}
function sys(t){const d=document.createElement("div");d.className="sys";d.textContent=t;$("#log").append(d);$("#log").scrollTop=1e5}

function say(t){if(!S.voice||!("speechSynthesis"in window))return;speechSynthesis.cancel();const c=CH[S.ch],u=new SpeechSynthesisUtterance(t.replace(/\b[kK]{3,}\b/g,"ha ha ha"));u.lang="pt-BR";
 const v=speechSynthesis.getVoices().find(v=>/pt[-_]BR/i.test(v.lang));if(v)u.voice=v;u.pitch=S.human?1:c.p;u.rate=S.human?1:c.r;
 u.onstart=()=>$("#stage").classList.add("speaking");u.onend=u.onerror=()=>$("#stage").classList.remove("speaking");speechSynthesis.speak(u)}

// ---------- fluxo da conversa
document.querySelectorAll("[data-role]").forEach(b=>b.onclick=()=>start(b.dataset.role));
document.querySelectorAll("[data-bot-role]").forEach(b=>b.onclick=()=>startCharacter(b.dataset.botRole));
function stopPolling(){clearInterval(S.poll);clearInterval(S.queuePoll);S.poll=S.queuePoll=null}
function clearSession(){stopPolling();S.msgs=[];S.id="";S.token="";S.on=false;S.human=false;S.lastSeq=0;S.seen.clear();S.n=0;S.pollBusy=false;S.pollWarn=false;S.listenerBadge="";S.reflectionSummary="";S.reflectionTopics=[]}
function resetRatingFeedback(){
 $("#ratingFeedback").hidden=true;$("#ratingText").value="";$("#ratingStatus").textContent="";
 $("#ratingThread").textContent="";$("#sendRatingFeedback").disabled=false;ratingId=""
}
async function start(role){
 if(!CH.length||S.on||S.token)return;
 if(role==="ouvinte"&&!S.listenerBadge){await iniciarTreinamento();return}
 const badge=S.listenerBadge,reflectionSummary=S.reflectionSummary,reflectionTopics=S.reflectionTopics;clearSession();S.listenerBadge=badge;S.reflectionSummary=reflectionSummary;S.reflectionTopics=reflectionTopics;S.role=role;S.busy=false;rated=0;paint(0);
 document.querySelectorAll(".star").forEach(s=>s.disabled=false);
 $("#home").hidden=true;$("#sala").hidden=false;$("#live").hidden=true;$("#fim").hidden=true;resetRatingFeedback();$("#fila").hidden=false;$("#risk").hidden=true;$("#log").textContent="";
 $("#listenerNotice").hidden=true;$("#listenerQueueNotice").hidden=role!=="ouvinte";
 $("#listenerBadgeDisplay").hidden=role!=="ouvinte";
 $("#filad").textContent="";$("#usarPersonagem").hidden=true;$("#cancelarFila").hidden=false;
 $("#filat").textContent="Procurando alguém para conversar…";
 $("#sala").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"});
 try{
  const body=role==="ouvinte"?{role,badge}:{role};
  const r=await api("/api/chat/entrar",body);S.id=r.id;S.token=r.token;S.listenerBadge="";
  $("#idl").textContent=`ID temporário: ${S.id.slice(0,8)} · ${role==="estudante"?"Estudante":"Ouvinte"}`;
  "speechSynthesis"in window&&speechSynthesis.getVoices();
  S.queuePoll=setInterval(checkQueue,1000);await checkQueue();
 }catch(e){
  if(e.message==="403"){S.listenerBadge="";$("#sala").hidden=true;await iniciarTreinamento();return}
  $("#filat").textContent="Não foi possível entrar na fila. Tente novamente.";$("#filad").textContent="Verifique a conexão e tente iniciar outra conversa."}
}
async function iniciarTreinamento(){
 if(S.trainingLoading)return;S.trainingLoading=true;
 $("#home").hidden=true;$("#sala").hidden=true;$("#escutaTreino").hidden=false;
 $("#escutaResultado").textContent="";$("#escutaFeedback").textContent="";
 $("#escutaEntrar").hidden=true;$("#escutaEnviar").hidden=false;$("#escutaEnviar").disabled=true;
 $("#escutaPerguntas").textContent="Carregando situações…";
 $("#escutaTreino").scrollIntoView({behavior:"smooth"});
 try{
  const {questions}=await api("/api/escuta/quiz"),box=$("#escutaPerguntas");box.textContent="";
  $("#escutaEnviar").disabled=false;
  questions.forEach((question,index)=>{
   const fieldset=document.createElement("fieldset"),legend=document.createElement("legend");
   legend.textContent=`${index+1}. ${question.question}`;fieldset.append(legend);
   question.options.forEach((option,optionIndex)=>{
    const label=document.createElement("label"),radio=document.createElement("input"),text=document.createElement("span");
    radio.type="radio";radio.name=`escuta${index}`;radio.value=optionIndex;radio.required=true;
    text.textContent=option;label.append(radio,text);fieldset.append(label)
   });
   box.append(fieldset)
  })
 }catch(e){
  $("#escutaPerguntas").textContent="Não foi possível carregar o treinamento. Tente novamente.";
  $("#escutaResultado").textContent="Verifique sua conexão e volte a tentar.";
  $("#escutaEnviar").disabled=true
 }finally{S.trainingLoading=false}
}
$("#escutaForm").onsubmit=async event=>{
 event.preventDefault();if(!$("#escutaForm").reportValidity())return;
 const answers=[...$("#escutaPerguntas").querySelectorAll("fieldset")].map((fieldset,index)=>
  Number(fieldset.querySelector(`input[name="escuta${index}"]:checked`).value));
 $("#escutaEnviar").disabled=true;$("#escutaResultado").textContent="Conferindo suas respostas…";$("#escutaFeedback").textContent="";
 try{
  const result=await api("/api/escuta/avaliar",{answers});
  const feedback=$("#escutaFeedback");
  result.feedback.forEach((item,index)=>{
   const p=document.createElement("p");p.textContent=`${index+1}. ${item.correct?"✓":"•"} ${item.text}`;feedback.append(p)
  });
  if(result.passed){
   S.listenerBadge=result.badge;
   $("#escutaResultado").textContent=`Você acertou ${result.score} de ${result.total} e conquistou o selo de ouvinte!`;
   $("#escutaEnviar").hidden=true;$("#escutaEntrar").hidden=false
  }else{
   $("#escutaResultado").textContent=`Você acertou ${result.score} de ${result.total}. São necessários ${result.required} acertos. Revise as orientações e tente novamente.`;
   $("#escutaEnviar").disabled=false
  }
 }catch(e){
  $("#escutaResultado").textContent="Não foi possível avaliar suas respostas. Tente novamente.";
  $("#escutaEnviar").disabled=false
 }
};
$("#escutaEntrar").onclick=()=>{$("#escutaTreino").hidden=true;start("ouvinte")};
$("#escutaCancelar").onclick=()=>{
 S.listenerBadge="";$("#escutaTreino").hidden=true;$("#home").hidden=false;scrollTo({top:0})
}
async function startCharacter(role){
 if(!CH.length||S.on||S.token)return;clearSession();S.role=role;S.busy=false;rated=0;paint(0);
 document.querySelectorAll(".star").forEach(s=>s.disabled=false);
 $("#home").hidden=true;$("#sala").hidden=false;$("#live").hidden=false;$("#fim").hidden=true;resetRatingFeedback();
 $("#fila").hidden=true;$("#risk").hidden=true;$("#listenerNotice").hidden=role!=="ouvinte";
 $("#listenerQueueNotice").hidden=true;$("#listenerBadgeDisplay").hidden=true;$("#log").textContent="";
 await openCharacterChat(role)
}
async function checkQueue(){
 if(!S.token)return;try{
  const state=await api("/api/chat/status",undefined,{"X-Token":S.token});
  if(state.estado==="fila"){
   $("#filat").textContent="Procurando um colega para conversar…";
   $("#filad").textContent=`Sua posição na fila: ${state.posicao_fila}.`;
  }else if(state.estado==="pareado"){
   clearInterval(S.queuePoll);S.queuePoll=null;openHumanChat();
  }else if(state.estado==="sem_par"){
   clearInterval(S.queuePoll);S.queuePoll=null;$("#filat").textContent="Ainda não há colega disponível.";
   $("#filad").textContent="Você pode esperar ou conversar com um personagem.";
   $("#usarPersonagem").hidden=false;$("#cancelarFila").hidden=false;
  }else if(state.estado==="encerrada"){otherEnded()}
 }catch(e){clearInterval(S.queuePoll);S.queuePoll=null;$("#filat").textContent="Não foi possível consultar a fila.";
  $("#filad").textContent="Verifique sua conexão. Você pode cancelar e tentar novamente."}
}
async function openHumanChat(){
 if(S.human)return;
 S.human=true;S.on=true;S.lastSeq=0;S.seen.clear();S.pollWarn=false;$("#fila").hidden=true;$("#live").hidden=false;
 $("#reflectionSummaryPanel").hidden=true;$("#reflectionSummaryTopics").textContent="";$("#live").classList.remove("has-summary");
 $("#listenerNotice").hidden=S.role!=="ouvinte";$("#listenerQueueNotice").hidden=true;
 $("#stage").classList.add("human");$("#stage").style.setProperty("--c","#B8EBD3");$("#simg").hidden=true;
 $("#who").textContent=S.role==="estudante"?"Colega ouvinte":"Colega estudante";mem();
 $("#log").textContent="";
 if(S.reflectionSummary){
  const summary=S.reflectionSummary,topics=S.reflectionTopics;S.reflectionSummary="";S.reflectionTopics=[];$("#inp").disabled=true;
  try{
   const result=await api("/api/chat/enviar",{token:S.token,text:summary,kind:"reflection_summary",topics});
   if(result.blocked)sys("O resumo não pôde ser enviado pela moderação.");
   else{
    if(result.risk){$("#risk").hidden=false;add("bot",result.reply);say(result.reply)}
   }
  }catch(e){sys("Não foi possível confirmar o envio do resumo. Você pode continuar a conversa sem ele.")}
  finally{$("#inp").disabled=false}
 }
 S.poll=setInterval(pollMessages,1500);pollMessages();$("#inp").focus()
}
$("#cancelarFila").onclick=async()=>{
 if(S.token){try{await api("/api/chat/sair-da-fila",{token:S.token})}catch(e){$("#filad").textContent="Não foi possível confirmar o cancelamento. Verifique a conexão e tente novamente.";return}}
 clearSession();$("#sala").hidden=true;$("#home").hidden=false;$("#home").scrollIntoView({behavior:"smooth"})
};
async function openCharacterChat(role){
 S.role=role;S.human=false;S.on=true;S.msgs=[];S.n=0;S.reflectionSummary="";$("#fila").hidden=true;$("#live").hidden=false;
 $("#stage").classList.remove("human");$("#simg").hidden=false;
 const c=CH[S.ch];$("#stage").style.setProperty("--c",c.c);$("#simg").src=c.img;$("#who").textContent=c.n;
 $("#idl").textContent="Conversa com personagem";mem();
 try{
  const o=(await api("/api/abertura",{ch:S.ch,role,ctx:S.ctx})).text;
  if(S.ctx&&S.ctx.safety&&role==="estudante")$("#risk").hidden=false;
  add("bot",o);say(o);$("#inp").focus()
 }catch(e){sys("Não foi possível iniciar a conversa com o personagem.")}
}
$("#usarPersonagem").onclick=async()=>{
 const token=S.token;try{if(token)await api("/api/chat/sair-da-fila",{token})}catch(e){$("#filad").textContent="Não foi possível sair da fila. Tente cancelar e novamente." ;return}
 S.token="";S.id="";await openCharacterChat(S.role)
};
function renderHuman(msg,advance=true){
 if(advance)S.lastSeq=Math.max(S.lastSeq,msg.seq);if(S.seen.has(msg.seq))return;S.seen.add(msg.seq);
 if(msg.kind==="reflection_summary"){
  if(S.role==="ouvinte")showReflectionSummary(msg.topics);
  return;
 }
 const own=msg.de===S.id;add(own?"me":"bot",msg.t);if(!own)say(msg.t)
}
function fillReflectionTopics(container,topics){
 container.textContent="";
 const domains=new Map(CFG.reflexao.q.map(domain=>[domain.k,domain]));
 topics.forEach(topic=>{
  const domain=domains.get(topic.key);if(!domain)return;
  const section=document.createElement("section"),title=document.createElement("h3"),text=document.createElement("p");
  section.className="reflection-topic";section.style.setProperty("--topic-color",domain.c);
  title.textContent=domain.t;text.textContent=topic.text;section.append(title,text);container.append(section)
 })
}
function showReflectionSummary(topics){
 fillReflectionTopics($("#reflectionSummaryTopics"),topics);
 const empty=$("#reflectionSummaryEmpty");empty.hidden=topics.length>0;
 empty.textContent="O estudante preferiu não responder perguntas na reflexão.";
 $("#reflectionSummaryPanel").hidden=false;$("#live").classList.add("has-summary")
}
async function pollMessages(){
 if(!S.token||!S.human||!S.on||S.pollBusy)return;S.pollBusy=true;
 try{
  const headers={"X-Token":S.token};
  const state=await api("/api/chat/status",undefined,headers);
  if(state.estado==="encerrada"){otherEnded();return}
  if(!S.token||!S.on)return;
  const r=await api(`/api/chat/mensagens?depois=${S.lastSeq}`,undefined,headers);
  r.mensagens.forEach(renderHuman);S.pollWarn=false
 }catch(e){if(e.message==="409"||e.message==="401")otherEnded();else if(!S.pollWarn){sys("Sem conexão para receber mensagens. Tentando novamente.");S.pollWarn=true}}
 finally{S.pollBusy=false}
}
function otherEnded(){
 if(!S.on&&$("#fim").hidden)return;
 stopPolling();S.on=false;$("#live").hidden=true;$("#fila").hidden=true;$("#fim").hidden=false;
 $("#fimt").textContent="Seu colega encerrou a conversa.";
 $("#obg").textContent="A conversa foi apagada do servidor.";
 $("#inp").value="";$("#log").textContent="";S.msgs=[];S.token="";S.id="";S.human=false;S.seen.clear();$("#novo").hidden=false;$(".star").focus()
 S.ctx=null;rated=0;paint(0);document.querySelectorAll(".star").forEach(s=>s.disabled=false)
}
async function send(raw){const t=raw.trim();if(!t||S.busy||!S.on)return;S.busy=true;
 try{
  if(S.human){
   let r;try{r=await api("/api/chat/enviar",{token:S.token,text:t})}catch(e){
    if(e.message==="401")otherEnded();else sys(e.message==="429"?"Aguarde um segundo antes de enviar outra mensagem.":"Não foi possível enviar. Tente novamente.");return}
   if(r.blocked){sys("Mensagem bloqueada: ofensas e incentivo à morte ou à autoagressão não são permitidos.");return}
   $("#inp").value="";
   if(r.risk){$("#risk").hidden=false;add("bot",r.reply);say(r.reply);return}
   renderHuman({seq:r.seq,de:S.id,t,ts:Date.now()/1000},false);
   return
  }
  let m;try{m=await api("/api/moderar",{text:t})}catch(e){sys("Sem conexão com o servidor. Tente de novo.");return}
  if(m.blocked){sys("Mensagem bloqueada: ofensas e incentivo à morte ou à autoagressão não são permitidos.");return}
  $("#inp").value="";
  if(m.risk){$("#risk").hidden=false;add("bot",m.reply);say(m.reply);return}
  add("me",t);
  const d=document.createElement("div");d.className="b bot";d.textContent="…";$("#log").append(d);
  let r;try{r=(await api("/api/responder",{ch:S.ch,role:S.role,n:S.n++,text:t})).text}catch(e){r=null}
  d.remove();if(r){add("bot",r);say(r)}else sys("Sem conexão com o servidor. Tente de novo.")
 }finally{S.busy=false}}
$("#send").onclick=()=>send($("#inp").value);
$("#inp").onkeydown=e=>{if(e.key==="Enter")send($("#inp").value)};

// ---------- voz de entrada (Web Speech API do navegador)
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;let rec=null,on=false;
function setMic(v){on=v;$("#mic").setAttribute("aria-pressed",v)}
function initMic(){if(SR)$("#mic").hidden=false}
$("#mic").onclick=()=>{"speechSynthesis"in window&&speechSynthesis.cancel();
 if(on){rec&&rec.stop();return}
 rec=new SR();rec.lang="pt-BR";rec.interimResults=true;
 rec.onresult=e=>{const t=[...e.results].map(r=>r[0].transcript).join("");$("#inp").value=t;if(e.results[e.results.length-1].isFinal)send(t)};
 rec.onend=()=>setMic(false);rec.onerror=()=>setMic(false);rec.start();setMic(true)};
$("#vz").onclick=()=>{S.voice=!S.voice;$("#vz").setAttribute("aria-pressed",S.voice);$("#vz").textContent="Voz alta: "+(S.voice?"ligada":"desligada");if(!S.voice)speechSynthesis.cancel()};

// ---------- encerramento: apaga tudo
$("#end").onclick=async()=>{
 "speechSynthesis"in window&&speechSynthesis.cancel();if(rec&&on)rec.stop();
 let deleted=true;
 if(S.token){try{await api("/api/chat/encerrar",{token:S.token})}catch(e){deleted=false}}
 clearSession();S.ctx=null;$("#stage").classList.remove("human");$("#simg").hidden=false;
 $("#log").textContent="";$("#inp").value="";$("#idl").textContent="ID temporário apagado";$("#mem").textContent="Conversa encerrada";
 $("#live").hidden=true;$("#fila").hidden=true;$("#fim").hidden=false;resetRatingFeedback();$("#fimt").textContent=deleted?"Conversa apagada.":"Sessão local encerrada.";
 $("#obg").textContent=deleted?"":"Não foi possível confirmar a exclusão no servidor. Verifique a conexão.";
 $("#novo").hidden=true;rated=0;paint(0);document.querySelectorAll(".star").forEach(s=>s.disabled=false)};
function paint(n){document.querySelectorAll(".star").forEach((s,i)=>{s.textContent=i<n?"★":"☆"})}
(function(){const w=$("#stars");for(let i=1;i<=5;i++){const b=document.createElement("button");b.className="star";b.textContent="☆";b.setAttribute("aria-label",i+(i==1?" estrela":" estrelas"));
 b.onmouseenter=()=>{if(!rated)paint(i)};b.onmouseleave=()=>{if(!rated)paint(0)};
 b.onclick=async()=>{if(rated)return;try{const result=await api("/api/chat/avaliar",{nota:i});rated=i;ratingId=result.id;paint(i);$("#obg").textContent=`Obrigado! Você deu ${i} de 5.`;$("#ratingPrompt").textContent=i<=3?"O que poderíamos melhorar? Deixe uma sugestão para ajudar a tornar o site melhor.":"O que você mais gostou no site?";$("#ratingFeedback").hidden=false;$("#ratingText").focus();document.querySelectorAll(".star").forEach(s=>s.disabled=true)}
  catch(e){$("#obg").textContent="Não foi possível registrar a avaliação. Tente novamente."}};w.append(b)}})();
$("#ratingForm").onsubmit=async event=>{
 event.preventDefault();
 const texto=$("#ratingText").value.trim();
 if(!texto||!rated)return;
 $("#sendRatingFeedback").disabled=true;$("#ratingStatus").textContent="Enviando sua resposta…";
 try{
  await api("/api/chat/feedback",{id:ratingId,texto});
  const message=document.createElement("p");message.className="b me";message.textContent=texto;$("#ratingThread").append(message);
  $("#ratingText").value="";$("#ratingStatus").textContent="Resposta salva. Obrigado por compartilhar!";
  $("#novo").hidden=false
 }catch(e){
  $("#ratingStatus").textContent=e.message==="400"?"Confira sua resposta e tente novamente.":"Não foi possível salvar sua resposta. Verifique a conexão e tente novamente.";
  $("#sendRatingFeedback").disabled=false
 }
};
$("#novo").onclick=()=>{$("#sala").hidden=true;$("#home").hidden=false;scrollTo({top:0})};
addEventListener("pagehide",()=>{
 if(S.token&&navigator.sendBeacon){
  const body=new Blob([JSON.stringify({token:S.token})],{type:"application/json"});
  navigator.sendBeacon("/api/chat/encerrar",body)
 }
});

// ---------- espaço de reflexão (perguntas do servidor; pontuação feita no servidor)
let A={},st=-1,R=null;
const Qs=()=>CFG.reflexao.q;
function show(n){st=n;const N=Qs().length;$("#rin").hidden=n!==-1;$("#rstep").hidden=n<0||n>=N;$("#res").hidden=n!==N;if(n>=0&&n<N)draw();scrollTo({top:0})}
function draw(){const Q=Qs(),d=Q[st],box=$("#dom");box.textContent="";box.style.setProperty("--c",d.c);
 $("#prog").textContent=`Parte ${st+1} de ${Q.length}`;
 const h=document.createElement("h3"),p=document.createElement("p");h.textContent=d.t;p.className="lead";p.textContent=d.i;box.append(h,p);
 A[d.k]=A[d.k]||[];const OP=CFG.reflexao.opts,opts=OP;
 d.q.forEach((q,qi)=>{const f=document.createElement("fieldset"),l=document.createElement("legend"),o=document.createElement("div");l.textContent=q;o.className="opts";
  opts.forEach((x,v)=>{const val=String(v),lb=document.createElement("label"),r=document.createElement("input"),sp=document.createElement("span");
   r.type="radio";r.name=`q${st}_${qi}`;r.value=val;r.required=true;r.checked=A[d.k][qi]===val;r.onchange=()=>{A[d.k][qi]=val;updateRNext()};sp.textContent=x;lb.append(r,sp);o.append(lb)});
  f.append(l,o);box.append(f)});
 $("#rnext").textContent=st===Q.length-1?"Ver minha sugestão":"Continuar";updateRNext()}
function updateRNext(){const d=Qs()[st];if(!d){$("#rnext").disabled=true;return}
 const complete=d.q.every((_,qi)=>["0","1","2","3"].includes(A[d.k]?.[qi]));
 $("#rnext").disabled=!complete;
}
function ensureCompleteCurrent(){const d=Qs()[st];if(!d)return true
 const fieldsets=$("#dom").querySelectorAll("fieldset");
 const missing=d.q.findIndex((_,qi)=>!["0","1","2","3"].includes(A[d.k]?.[qi]));
 if(missing<0)return true;
 $("#prog").textContent=`Parte ${st+1} de ${Qs().length} — responda todas as perguntas desta parte.`;
 fieldsets[missing]?.querySelector("input")?.focus();
 return false
}
async function result(){
 try{R=await api("/api/reflexao",{answers:A})}catch(e){$("#prog").textContent="Sem conexão com o servidor. Tente de novo.";return}
 $("#shr").checked=false;fillReflectionTopics($("#sharePreview"),R.summary_topics);$("#sharePreview").hidden=true;
 const box=$("#rsug");box.textContent="";
 $("#rsafe").hidden=!R.safety;$("#rskip").hidden=!R.skip;$("#hp").textContent=R.hp;$("#rlead").textContent=R.lead;
 R.sugestoes.forEach(s=>{const sec=document.createElement("div"),h=document.createElement("h3"),p=document.createElement("p"),ul=document.createElement("ul");
  sec.className="sug";sec.style.setProperty("--c",s.c);h.textContent=s.h;p.textContent=s.p;s.a.forEach(t=>{const li=document.createElement("li");li.textContent=t;ul.append(li)});sec.append(h,p,ul);box.append(sec)});
 if(R.forca){const p=document.createElement("p");p.className="note";p.textContent=R.forca;box.append(p)}
 show(Qs().length)}
$("#rgo").onclick=()=>show(0);
$("#rback").onclick=()=>show(st-1);
$("#rnext").onclick=()=>{if(!ensureCompleteCurrent())return;st===Qs().length-1?result():show(st+1)};
$("#clr").onclick=()=>{A={};R=null;S.ctx=null;show(-1)};
$("#shr").onchange=()=>{$("#sharePreview").hidden=!$("#shr").checked};
$("#toChat").onclick=()=>{const c=R&&R.ctx,share=$("#shr").checked;S.ctx=c&&share&&(c.areas.length||c.safety)?{areas:c.areas,safety:c.safety}:null;S.reflectionSummary=share&&R?R.summary:"";S.reflectionTopics=share&&R?R.summary_topics:[];tab(1);start("estudante")};

// ---------- respirar agora
const B={t:[],iv:0,run:false,voice:true,again:false,N:6},RM=matchMedia("(prefers-reduced-motion:reduce)").matches;
function bsay(t,cb){let done=false,cur=null;const go=()=>{if(!cur||B.sp===cur)$("#bpanel").classList.remove("speaking");if(!done){done=true;cb&&cb()}};
 if(!B.voice||!("speechSynthesis"in window)){cb&&B.t.push(setTimeout(go,900));return}
 speechSynthesis.cancel();const c=CH[S.ch],u=new SpeechSynthesisUtterance(t);u.lang="pt-BR";const v=speechSynthesis.getVoices().find(v=>/pt[-_]BR/i.test(v.lang));if(v)u.voice=v;u.pitch=c.p;u.rate=Math.min(c.r,1)*.9;
 cur=B.sp=u;u.onstart=()=>$("#bpanel").classList.add("speaking");u.onend=u.onerror=go;if(cb)B.t.push(setTimeout(go,15000));speechSynthesis.speak(u)}
function bstop(){B.sp=null;$("#bpanel").classList.remove("speaking");B.run=false;B.t.forEach(clearTimeout);B.t=[];clearInterval(B.iv);B.iv=0;"speechSynthesis"in window&&speechSynthesis.cancel()}
function bdots(n,all){const w=$("#bdots");if(!w.children.length)for(let i=0;i<B.N;i++)w.append(document.createElement("i"));
 [...w.children].forEach((d,i)=>{d.className=all||i<n?"on":i===n?"now":""})}
function bnum(sec){clearInterval(B.iv);const el=$("#bnum");el.textContent=sec||"";if(!sec)return;let s=sec;
 B.iv=setInterval(()=>{s--;el.textContent=s>0?s:"";if(s<=0)clearInterval(B.iv)},1000)}
function bph(txt,sc,ms,ph,cnt){const c=$("#bc");c.style.transition=RM?"none":`transform ${ms}ms ease-in-out,box-shadow 1s`;void c.offsetWidth;
 c.style.transform=RM?"scale(.85)":`scale(${sc})`;$("#bstage").dataset.ph=ph||"";
 $("#bimg").src=ph==="in"?CH[S.ch].breath_in:ph==="out"?CH[S.ch].breath_out:CH[S.ch].img;
 $("#bt").textContent=txt;bnum(cnt?Math.round(ms/1000):0)}
function bctl(running){$("#bgo").hidden=running;$("#bstopb").hidden=!running}
function bcyc(n){if(!B.run)return;
 if(n>=B.N){bph("Respire do seu jeito",.8,1500,"");bdots(0,true);$("#bn").textContent="Você fez as "+B.N+" respirações";
  $("#bgo").textContent="Mais um minuto";B.again=true;B.run=false;bctl(false);$("#bafter").hidden=false;bsay(CFG.breath[S.ch].c);return}
 $("#bn").textContent=`Respiração ${n+1} de ${B.N}`;bdots(n);
 bph("Puxe o ar pelo nariz",1,4000,"in",true);if(n<2)bsay("Puxa o ar devagar");
 B.t.push(setTimeout(()=>{if(!B.run)return;bph("Solte devagar",.62,6000,"out",true);if(n<2)bsay("Solta, bem devagar");B.t.push(setTimeout(()=>bcyc(n+1),6000))},4000))}
function setB(){if(!CH.length)return;const c=CH[S.ch];bstop();B.again=false;$("#bimg").src=c.img;$("#bpanel").style.setProperty("--c",c.c);
 const e=$("#bc");e.style.transition="none";e.style.transform="scale(.62)";$("#bstage").dataset.ph="";bnum(0);bdots(-1);
 $("#blead").textContent=`Uma pausa de um minuto, com a voz de ${c.n}. Respire junto com o círculo, sem forçar.`;
 $("#bt").textContent="Quando quiser, comece.";$("#bn").textContent=`${B.N} respirações · cerca de 1 minuto`;
 $("#bgo").textContent="Começar";bctl(false);$("#bafter").hidden=true;$("#bvz").textContent="Voz: "+(B.voice?"ligada":"desligada")}
$("#bgo").onclick=()=>{bstop();B.run=true;bctl(true);$("#bafter").hidden=true;
 if(B.again){bcyc(0);return}
 $("#bt").textContent="Vamos começar";$("#bn").textContent="Ajeite-se e solte os ombros";bsay(CFG.breath[S.ch].i,()=>bcyc(0))};
$("#bstopb").onclick=setB;
$("#bafterChat").onclick=()=>tab(1);$("#bafterRef").onclick=()=>tab(2);
$("#bvz").onclick=()=>{B.voice=!B.voice;$("#bvz").setAttribute("aria-pressed",B.voice);$("#bvz").textContent="Voz: "+(B.voice?"ligada":"desligada");if(!B.voice)"speechSynthesis"in window&&speechSynthesis.cancel()};
["#brC","#rbr1","#rbr2"].forEach(x=>$(x).onclick=()=>tab(3));

// ---------- abas
const HS={2:"#reflexao",3:"#respirar"};
function tab(n){[1,2,3].forEach(i=>{$("#v"+i).hidden=n!==i;$("#t"+i).setAttribute("aria-current",n===i?"page":"false")});
 "speechSynthesis"in window&&speechSynthesis.cancel();bstop();if(n===3)setB();
 try{history.replaceState(null,"",HS[n]||location.pathname+location.search)}catch(e){}scrollTo({top:0})}
$("#t1").onclick=()=>tab(1);$("#t2").onclick=()=>tab(2);$("#t3").onclick=()=>tab(3);
const fromHash=()=>tab(location.hash==="#reflexao"?2:location.hash==="#respirar"?3:1);
if(location.hash)fromHash();
addEventListener("hashchange",fromHash);
