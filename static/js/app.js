// Mente em Foco: interface. Regras, moderação, pontuação e mensagens ficam no servidor (Python).
// Aqui só ficam a tela, a voz do navegador (Web Speech API) e a memória da aba.
const $=s=>document.querySelector(s);
let CH=[],CFG=null;
const S={ch:0,role:"estudante",id:"",msgs:[],voice:true,busy:false,on:false,n:0,ctx:null};

async function api(path,body){
 const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 if(!r.ok)throw new Error(r.status);return r.json()}

// ---------- elenco
function buildCast(){
 const cast=$(".cast");
 CH.forEach((c,i)=>{const b=document.createElement("button");b.className="pick";b.style.setProperty("--c",c.c);b.setAttribute("aria-pressed",i===S.ch);
  b.innerHTML=`<div class="panel"><img alt="Personagem ${c.n}"></div><b></b><span></span>`;
  b.querySelector("img").src=c.img;b.querySelector("b").textContent=c.n;b.querySelector("span").textContent=c.t;
  b.onclick=()=>{S.ch=i;cast.querySelectorAll(".pick").forEach((x,j)=>x.setAttribute("aria-pressed",j===i))};cast.append(b)})}

(async()=>{
 try{CFG=await api("/api/config");CH=CFG.personas}
 catch(e){$("#home .note").textContent="Não foi possível carregar o servidor. Recarregue a página.";return}
 buildCast();initMic();if(location.hash)fromHash()})();

// ---------- utilidades da conversa
function uid(){return (crypto.randomUUID?crypto.randomUUID():String(Math.random()).slice(2)+Date.now()).replace(/-/g,"").slice(0,8)}
function mem(){$("#mem").textContent=`Na memória agora: ${S.msgs.length} mensagem${S.msgs.length==1?"":"s"}`}
function add(w,t){S.msgs.push({w,t});const d=document.createElement("div");d.className="b "+w;d.textContent=t;$("#log").append(d);$("#log").scrollTop=1e5;mem()}
function sys(t){const d=document.createElement("div");d.className="sys";d.textContent=t;$("#log").append(d);$("#log").scrollTop=1e5}

function say(t){if(!S.voice||!("speechSynthesis"in window))return;speechSynthesis.cancel();const c=CH[S.ch],u=new SpeechSynthesisUtterance(t.replace(/\b[kK]{3,}\b/g,"ha ha ha"));u.lang="pt-BR";
 const v=speechSynthesis.getVoices().find(v=>/pt[-_]BR/i.test(v.lang));if(v)u.voice=v;u.pitch=c.p;u.rate=c.r;
 u.onstart=()=>$("#stage").classList.add("speaking");u.onend=u.onerror=()=>$("#stage").classList.remove("speaking");speechSynthesis.speak(u)}

// ---------- fluxo da conversa
document.querySelectorAll("[data-role]").forEach(b=>b.onclick=()=>start(b.dataset.role));
function start(role){if(!CH.length)return;S.role=role;S.msgs=[];S.id=uid();S.on=false;S.n=0;const c=CH[S.ch];
 $("#sala").hidden=false;$("#live").hidden=true;$("#fim").hidden=true;$("#fila").hidden=false;$("#risk").hidden=true;$("#log").textContent="";
 $("#idl").textContent=`ID temporário: ${S.id} · ${role==="estudante"?"Estudante":"Ouvinte"}`;mem();
 $("#filat").textContent="Preparando as mensagens automáticas…";
 $("#sala").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"});
 "speechSynthesis"in window&&speechSynthesis.getVoices();
 const ab=api("/api/abertura",{ch:S.ch,role,ctx:S.ctx}).then(r=>r.text).catch(()=>"");
 ab.then(o=>{ $("#fila").hidden=true;$("#live").hidden=false;$("#stage").style.setProperty("--c",c.c);$("#simg").src=c.img;$("#who").textContent=c.n;S.on=true;
  if(S.ctx&&S.ctx.safety&&role==="estudante")$("#risk").hidden=false;if(o){add("bot",o);say(o)}$("#inp").focus()})}

async function send(raw){const t=raw.trim();if(!t||S.busy||!S.on)return;S.busy=true;
 try{
  let m;try{m=await api("/api/moderar",{text:t})}catch(e){sys("Sem conexão com o servidor. Tente de novo.");return}
  if(m.blocked){sys("Mensagem bloqueada: ofensas e xingamentos não são enviados aqui. Reescreva sem xingar.");return}
  $("#inp").value="";add("me",t);
  if(m.risk){$("#risk").hidden=false;add("bot",m.reply);say(m.reply);return}
  const d=document.createElement("div");d.className="b bot";d.textContent="…";$("#log").append(d);
  let r;try{r=(await api("/api/responder",{ch:S.ch,role:S.role,n:S.n++})).text}catch(e){r=null}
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
$("#end").onclick=()=>{"speechSynthesis"in window&&speechSynthesis.cancel();if(rec&&on)rec.stop();
 S.msgs.length=0;S.id="";S.on=false;S.ctx=null;$("#log").textContent="";$("#inp").value="";mem();$("#idl").textContent="ID temporário apagado";
 $("#live").hidden=true;$("#fim").hidden=false;$("#obg").textContent="";$("#novo").hidden=true;rated=0;paint(0)};
let rated=0;
function paint(n){document.querySelectorAll(".star").forEach((s,i)=>{s.textContent=i<n?"★":"☆"})}
(function(){const w=$("#stars");for(let i=1;i<=5;i++){const b=document.createElement("button");b.className="star";b.textContent="☆";b.setAttribute("aria-label",i+(i==1?" estrela":" estrelas"));
 b.onmouseenter=()=>{if(!rated)paint(i)};b.onmouseleave=()=>{if(!rated)paint(0)};
 b.onclick=()=>{rated=i;paint(i);$("#obg").textContent=`Obrigado! Você deu ${i} de 5. A avaliação é anônima: sem nome e sem ID.`;$("#novo").hidden=false};w.append(b)}})();
$("#novo").onclick=()=>{$("#sala").hidden=true;scrollTo({top:0})};

// ---------- espaço de reflexão (perguntas do servidor; pontuação feita no servidor)
let A={},st=-1,R=null;
const Qs=()=>CFG.reflexao.q;
function show(n){st=n;const N=Qs().length;$("#rin").hidden=n!==-1;$("#rstep").hidden=n<0||n>=N;$("#res").hidden=n!==N;if(n>=0&&n<N)draw();scrollTo({top:0})}
function draw(){const Q=Qs(),d=Q[st],box=$("#dom");box.textContent="";box.style.setProperty("--c",d.c);
 $("#prog").textContent=`Parte ${st+1} de ${Q.length}`;
 const h=document.createElement("h3"),p=document.createElement("p");h.textContent=d.t;p.className="lead";p.textContent=d.i;box.append(h,p);
 A[d.k]=A[d.k]||[];const OP=CFG.reflexao.opts,opts=d.sens?[...OP,CFG.reflexao.skip]:OP;
 d.q.forEach((q,qi)=>{const f=document.createElement("fieldset"),l=document.createElement("legend"),o=document.createElement("div");l.textContent=q;o.className="opts";
  opts.forEach((x,v)=>{const val=v===4?"x":String(v),lb=document.createElement("label"),r=document.createElement("input"),sp=document.createElement("span");
   r.type="radio";r.name=`q${st}_${qi}`;r.value=val;r.checked=A[d.k][qi]===val;r.onchange=()=>{A[d.k][qi]=val};sp.textContent=x;lb.append(r,sp);o.append(lb)});
  f.append(l,o);box.append(f)});
 $("#rnext").textContent=st===Q.length-1?"Ver minha sugestão":"Continuar"}
async function result(){
 try{R=await api("/api/reflexao",{answers:A})}catch(e){$("#prog").textContent="Sem conexão com o servidor. Tente de novo.";return}
 const box=$("#rsug");box.textContent="";
 $("#rsafe").hidden=!R.safety;$("#rskip").hidden=!R.skip;$("#hp").textContent=R.hp;$("#rlead").textContent=R.lead;
 R.sugestoes.forEach(s=>{const sec=document.createElement("div"),h=document.createElement("h3"),p=document.createElement("p"),ul=document.createElement("ul");
  sec.className="sug";sec.style.setProperty("--c",s.c);h.textContent=s.h;p.textContent=s.p;s.a.forEach(t=>{const li=document.createElement("li");li.textContent=t;ul.append(li)});sec.append(h,p,ul);box.append(sec)});
 if(R.forca){const p=document.createElement("p");p.className="note";p.textContent=R.forca;box.append(p)}
 show(Qs().length)}
$("#rgo").onclick=()=>show(0);
$("#rback").onclick=()=>show(st-1);
$("#rnext").onclick=()=>st===Qs().length-1?result():show(st+1);
$("#clr").onclick=()=>{A={};R=null;S.ctx=null;show(-1)};
// levar só os temas (nunca respostas ou números) para a conversa
$("#toChat").onclick=()=>{const c=R&&R.ctx;S.ctx=c&&$("#shr").checked&&(c.areas.length||c.safety)?{areas:c.areas,safety:c.safety}:null;tab(1);start("estudante")};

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
 c.style.transform=RM?"scale(.85)":`scale(${sc})`;$("#bstage").dataset.ph=ph||"";$("#bt").textContent=txt;bnum(cnt?Math.round(ms/1000):0)}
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
