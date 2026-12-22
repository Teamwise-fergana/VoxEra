const id = key => document.getElementById(key);
document.querySelectorAll(".tab").forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll(".tab,.panel").forEach(el => el.classList.remove("active"));
    btn.classList.add("active");
    id("tab-"+btn.dataset.tab).classList.add("active");
  };
});
async function api(url,data) {
  const resp = await fetch(url, data ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)} : {});
  const result = await resp.json();
  if (!resp.ok) throw new Error(result.error || "So‘rov bajarilmadi.");
  return result;
}
async function action(button, status, run) {
  id(button).disabled = true;
  id(status).textContent = "Tayyorlanmoqda…";
  try { await run(); }
  catch(e) { id(status).textContent = e.message; }
  finally { id(button).disabled = false; }
}
id("ttsBtn").disabled=true;
api("/api/voices").then(voices=>{
  for (const prefix of ["tts"]) {
    const lang=id(prefix+"Lang"), voice=id(prefix+"Voice");
    lang.onchange=()=>voice.replaceChildren(...Object.entries(voices[lang.value]).map(([key,name])=>new Option(name,key)));
    lang.onchange();
  }
  id("ttsBtn").disabled=false;
}).catch(()=>id("ttsMeta").textContent="Ovozlar ro‘yxati yuklanmadi.");
id("ttsBtn").onclick=()=>action("ttsBtn","ttsMeta",async()=>{
  const audio=id("ttsPlayer"), link=id("saveAudio");
  link.hidden=true;
  audio.removeAttribute("src"); audio.load();
  const data=await api("/api/tts",{text:id("ttsText").value,lang:id("ttsLang").value,voice:id("ttsVoice").value});
  audio.src=link.href=data.audio_url;
  link.hidden=false;
  id("ttsMeta").textContent=data.voice+" · MP3 tayyor";
});
id("trBtn").onclick=()=>action("trBtn","trMeta",async()=>{
  id("trOutput").value="";
  id("trSwap").disabled=true;
  try {
    const data=await api("/api/translate",{text:id("trInput").value,target:id("trTarget").value,source:id("trSource").value});
    id("trOutput").value=data.translated;
    id("trMeta").textContent="Tayyor";
  } finally { id("trSwap").disabled=false; }
});
id("trSwap").onclick=()=>{
  id("trInput").value=id("trOutput").value=id("trMeta").textContent="";
};
const video=id("player"), log=id("logs"), save=id("saveVideo");
function message(text,type) {
  const el=document.createElement("div");
  el.className="log "+type;
  el.textContent=text.replace(/<\/?b>/g,"");
  log.appendChild(el); log.scrollTop=log.scrollHeight;
}
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let hls=null, failed=false, pasteTimer,requested=0,firstPlay=false,stalls=0;
video.addEventListener("playing",()=>{
  if(firstPlay || !requested)return;
  firstPlay=true;
  const delay=((performance.now()-requested)/1000).toFixed(2);
  message("Ijro "+delay+" soniyada boshlandi.","success");
});
video.addEventListener("waiting",()=>{
  if(firstPlay && !video.seeking && !video.paused){
    stalls++;
    message("Keyingi qism tayyorlanmoqda…","warning");
  }
});
function destroy(){
  if(hls){hls.destroy();hls=null;}
}
function begin(){
  id("videoPh").style.display="none";
  video.play().catch(()=>message("Ijroni boshlash uchun ▶ ni bosing.","info"));
}
function playFile(url){
  const t=video.currentTime||0;
  destroy();
  video.src=url;
  if(t>0) video.currentTime=t;
  begin();
}
function startLive(url){
  if(window.Hls && Hls.isSupported()){
    hls=new Hls({startPosition:0,liveSyncDurationCount:100000,lowLatencyMode:false,
      maxLiveSyncPlaybackRate:1,enableWorker:false,maxBufferLength:40,backBufferLength:75});
    hls.on(Hls.Events.ERROR,(_,data)=>{
      if(!data.fatal) return;
      failed=true;
      if(!save.hidden) playFile(save.href);
      else message("Oqimda uzilish bor. To‘liq video tayyor bo‘lganda ijro davom etadi.","warning");
    });
    hls.on(Hls.Events.MANIFEST_PARSED,begin);
    hls.loadSource(url);
    hls.attachMedia(video);
    return true;
  }
  if(video.canPlayType("application/vnd.apple.mpegurl")){
    video.src=url;begin();return true;
  }
  message("Bu brauzerda to‘liq MP4 tayyor bo‘lgach ijro boshlanadi.","info");
  return false;
}
async function watch(job) {
  let offset=0, failures=0, started=false;
  id("videoStart").disabled=true;
  try {
    while(true) {
      let state,lines;
      try {
        [state,lines]=await Promise.all([api("/api/video/status/"+job),api("/api/video/logs/"+job+"?from="+offset)]);
        failures=0;
      } catch(e) {
        if (e.message.includes("topilmadi") || ++failures>6) throw e;
        await sleep(1200*failures);
        continue;
      }
      lines.logs.forEach(line=>message(line.text,line.type));
      offset=lines.next_index;
      id("stProg").textContent=state.progress+"%";
      id("stSubs").textContent=state.subs_used+"/"+state.subs_total;
      id("stChunks").textContent=state.speakers;
      id("videoPh").textContent=state.status;
      if(!started && !state.done && state.playlist){
        started=startLive(state.playlist);
      }
      if(state.done) {
        sessionStorage.removeItem("dubJob");
        if(state.result){
          save.href=state.result;
          save.hidden=false;
          id("videoPh").style.display="none";
          if(!started || failed || video.error) playFile(state.result);
        } else id("videoPh").textContent="Video tayyorlanmadi";
        break;
      }
      await sleep(started?1100:180);
    }
  } catch(e) {
    sessionStorage.removeItem("dubJob");
    message(e.message,"error");
  } finally {id("videoStart").disabled=false;}
}
async function runVoxEra(){
  id("videoStart").disabled=true;
  clearTimeout(pasteTimer); requested=performance.now(); firstPlay=false;stalls=0;failed=false; destroy();
  video.pause(); video.removeAttribute("src");video.load();
  save.hidden=true; save.removeAttribute("href");
  id("videoPh").style.display="grid";id("videoPh").textContent="Tayyorlanmoqda…";
  log.replaceChildren();
  id("stChunks").textContent="0";id("stProg").textContent="0%";id("stSubs").textContent="0/0";
  try {
    const {job_id}=await api("/api/video/start",{url:id("videoUrl").value,lang:id("videoLang").value});
    sessionStorage.setItem("dubJob",job_id);
    await watch(job_id);
  }catch(e){message(e.message,"error");id("videoPh").textContent="📺";id("videoStart").disabled=false;}
};
id("videoStart").onclick=runVoxEra;
id("videoUrl").onkeydown=e=>{if(e.key==="Enter") id("videoStart").click();};
id("videoUrl").onpaste=()=>{
  clearTimeout(pasteTimer);
  pasteTimer=setTimeout(()=>{
    try{
      const u=new URL(id("videoUrl").value.trim());
      if(["www.youtube.com","youtube.com","m.youtube.com","youtu.be"].includes(u.hostname)
          && (u.searchParams.has("v")||u.hostname==="youtu.be"||u.pathname.startsWith("/shorts/")))id("videoStart").click();
    }catch{}
  },100);
};
if(sessionStorage.getItem("dubJob")) watch(sessionStorage.getItem("dubJob"));
