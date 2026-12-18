// 유튜브 스튜디오 쇼츠 예약 업로드 도우미 (내장 브라우저 스튜디오 탭에 주입). window.okaQ=[{id,date:'2027. 1. 1.',title,desc,video}] 먼저 넣고
// okaRun1(i) → 날짜 실제 타이핑 + Enter → #datepicker-trigger 확인 → okaRun2(i) → 처리 대화상자 '닫기'. 하루 약 6~7개 한도.
window.okaSleep=ms=>new Promise(r=>setTimeout(r,ms));
window.okaWait=async(fn,t=30000)=>{const e=Date.now()+t;while(Date.now()<e){const v=fn();if(v)return v;await okaSleep(300);}return null;};
window.okaText=(el,txt)=>{el.focus();document.execCommand('selectAll',false,null);document.execCommand('insertText',false,txt);};
window.okaClose=async()=>{for(const b of document.querySelectorAll('ytcp-button,button')){const t=(b.innerText||'').trim();if(t==='닫기'&&b.offsetParent)b.click();}await okaSleep(500);};
window.okaOpen=async()=>{if(document.querySelector('input[type=file]'))return true;const b=[...document.querySelectorAll('ytcp-button, button')].find(x=>(x.innerText||'').trim()==='만들기');b?.click();await okaSleep(1000);document.querySelector('tp-yt-paper-item#text-item-0')?.click();return !!(await okaWait(()=>document.querySelector('input[type=file]'),15000));};
window.okaRun1=async(i)=>{const it=okaQ[i];await okaClose();
 const blob=await fetch(it.video).then(r=>r.blob());const f=new File([blob],it.id+'.mp4',{type:'video/mp4'});
 if(!await okaOpen())return 'no input';const inp=document.querySelector('input[type=file]');await okaSleep(1500);
 const dt=new DataTransfer();dt.items.add(f);inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));
 const tb=await okaWait(()=>document.querySelector('#title-textarea #textbox'),20000);if(!tb)return 'no title box';
 await okaSleep(1500);okaText(tb,it.title);await okaSleep(300);
 const db=document.querySelector('#description-textarea #textbox');okaText(db,it.desc);await okaSleep(300);
 document.querySelector('tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]')?.click();await okaSleep(400);
 for(let k=0;k<3;k++){document.querySelector('#next-button')?.click();await okaSleep(1500);}
 const ex=await okaWait(()=>document.querySelector('#second-container-expand-button'),8000);ex?.click();await okaSleep(1200);
 document.querySelector('#datepicker-trigger')?.click();await okaSleep(1000);
 const di=await okaWait(()=>[...document.querySelectorAll('input')].find(x=>x.offsetParent&&/^\d{4}\. /.test(x.value)),5000);
 if(!di)return 'no date input';di.focus();di.select();return 'ok '+it.date;};
window.okaRun2=async(i)=>{const ti=document.querySelector('#time-of-day-container input, #time-of-day-container tp-yt-paper-input');ti?.click();await okaSleep(800);
 const it=[...document.querySelectorAll('tp-yt-paper-item')].find(x=>x.innerText.trim()==='오후 7:00'&&x.offsetParent);if(!it)return 'no 7pm';it.click();await okaSleep(500);
 const shown=(document.querySelector('#datepicker-trigger')?.innerText||'').trim()+' '+(document.querySelector('#time-of-day-container input')?.value||'');
 document.querySelector('#done-button')?.click();await okaSleep(4000);await okaClose();await okaSleep(1000);await okaClose();return 'done '+shown;};
