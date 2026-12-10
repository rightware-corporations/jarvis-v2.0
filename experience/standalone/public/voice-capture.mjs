/* Local microphone meter: no recording, playback, transcription, network or storage. */
export function rms(samples){
 if(!samples.length)return 0;
 let sum=0;for(const v of samples){if(!Number.isFinite(v))return 0;sum+=v*v}
 return Math.min(1,Math.sqrt(sum/samples.length));
}
export function createCapture({request,context,visible=()=>true,onState=()=>{},onLevel=()=>{},schedule,cancel}){
 let generation=0,disposed=false,active=null,pending=null,frame=null,state='idle';
 const emit=(s,detail='')=>{state=s;onState(s,detail)};
 const releaseStream=s=>{if(s)for(const t of s.getTracks())t.stop()};
 const releaseContext=c=>{if(c)try{Promise.resolve(c.close()).catch(()=>{})}catch{}};
 function release(r){
  if(!r)return;
  for(const t of r.stream?.getTracks()||[])t.removeEventListener?.('ended',r.ended);
  try{r.source?.disconnect()}catch{}
  releaseStream(r.stream);releaseContext(r.ctx);
 }
 function stop(reason='idle'){
  generation++;if(frame!==null){cancel(frame);frame=null}
  const a=active;active=null;release(a);
  const p=pending;pending=null;if(p)releaseContext(p.ctx);
  onLevel(0);if(!disposed)emit(reason)
 }
 async function start(){
  if(disposed||pending||active||!visible())return false;
  const id=++generation;const r={ctx:null,stream:null,source:null,ended:null};
  pending=r;emit('requesting');
  try{
   // Create/resume in explicit user gesture, before awaiting permission.
   r.ctx=context();const resume=Promise.resolve(r.ctx.resume());
   resume.catch(()=>{});
   r.stream=await request();
   if(disposed||id!==generation||!visible()){release(r);if(id===generation&&!disposed)stop();return false}
   await resume;
   if(disposed||id!==generation||!visible()){release(r);if(id===generation&&!disposed)stop();return false}
   const tracks=r.stream.getAudioTracks();
   if(!tracks.length||tracks.every(t=>t.readyState==='ended'))throw new Error('NO_AUDIO_TRACK');
   const analyser=r.ctx.createAnalyser();analyser.fftSize=512;
   r.source=r.ctx.createMediaStreamSource(r.stream);r.source.connect(analyser);
   const samples=new Float32Array(analyser.fftSize);
   r.ended=()=>{if(active===r)stop('ended')};
   for(const t of tracks)t.addEventListener?.('ended',r.ended);
   pending=null;active=r;emit('active');
   function tick(){
    frame=null;if(active!==r||disposed)return;
    if(!visible()){stop();return}
    try{analyser.getFloatTimeDomainData(samples);onLevel(rms(samples));frame=schedule(tick)}
    catch{stop('error')}
   }
   frame=schedule(tick);return true
  }catch(e){
   release(r);
   if(id!==generation||disposed)return false;
   pending=null;active=null;onLevel(0);
   emit(e?.name==='NotAllowedError'||e?.name==='SecurityError'?'denied':e?.name==='NotFoundError'?'unavailable':'error');
   return false
  }
 }
 return Object.freeze({start,stop,state:()=>state,destroy(){stop();disposed=true}})
}
