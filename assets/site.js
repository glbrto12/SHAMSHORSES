'use strict';
const data = JSON.parse(document.getElementById('shams-data').textContent);
const byId = id => document.getElementById(id);
const qs = (s,ctx=document) => ctx.querySelector(s);
const qsa = (s,ctx=document) => [...ctx.querySelectorAll(s)];
const UI = {
 en:{rides:'Our rides',about:'Our story',gallery:'Gallery',faq:'FAQs',book:'Book',book_now:'BOOK NOW',plan_your_ride:'PLAN YOUR RIDE',scroll_explore:'SCROLL TO EXPLORE ↓',signature_experience:'THE SHAMS EXPERIENCE',price_label:'PRICE',ask_price:'Ask for price',details:'VIEW DETAILS',follow_our_story:'FOLLOW OUR STORY',unforgettable:'A JOURNEY TO REMEMBER.',send_request:'Send a booking request',not_confirmed:'Our team will confirm availability, pickup and final price.',your_name:'Your name *',contact_number:'WhatsApp / phone number *',phone_prefix_hint:'Include country code (+20, +44, +7...) so we can contact you on WhatsApp.',experience:'Experience *',package:'Duration / package',preferred_date:'Preferred date *',preferred_time:'Preferred time',riders:'Riders *',riding_level:'Riding level',beginner:'Beginner',experienced:'Experienced',mixed:'Mixed group',hotel:'Hotel / pickup location',special_request:'Special requests',submit_request:'SEND BOOKING REQUEST',privacy:'This is an enquiry, not an instant booking or a payment.',choose_package:'Ask for duration / price',explore:'EXPLORE',stay_connected:'STAY CONNECTED',photo_notice:'Some photos are illustrative until official company photos are uploaded.',name_ph:'Your name',hotel_ph:'Your hotel in Sharm El Sheikh',notes_ph:'Any requests or questions?',package_for:'per person',reels:'Reels',whatsapp_booking:'BOOK VIA WHATSAPP',tap_to_watch:'Choose a reel to preview the ride.',reels_for_ride:'Reels from this ride',reel_book_hint:'Like what you see? Ask us about availability.'},
 ar:{rides:'رحلاتنا',about:'عن الشركة',gallery:'الصور',faq:'الأسئلة',book:'الحجز',book_now:'احجز الآن',plan_your_ride:'احجز رحلتك',scroll_explore:'اكتشف الرحلات ↓',signature_experience:'تجربة شمس هورسس',price_label:'السعر',ask_price:'اسأل عن السعر',details:'شوف التفاصيل',follow_our_story:'تابع رحلاتنا',unforgettable:'مغامرة صعب تنساها.',send_request:'ابعت طلب حجز',not_confirmed:'فريقنا هيأكد التوفر والانتقالات والسعر النهائي.',your_name:'اسمك *',contact_number:'رقم واتساب / تليفون *',phone_prefix_hint:'اكتب كود الدولة قبل الرقم (+20 أو +44 أو +7) عشان نوصلك على واتساب.',experience:'اختار الرحلة *',package:'مدة الرحلة / الباقة',preferred_date:'اليوم المناسب *',preferred_time:'الوقت المفضل',riders:'عدد الأشخاص *',riding_level:'مستوى ركوب الخيل',beginner:'مبتدئ',experienced:'محترف',mixed:'مجموعة مستويات مختلفة',hotel:'الفندق / مكان التجمع',special_request:'طلبات إضافية',submit_request:'إرسال طلب الحجز',privacy:'ده طلب حجز مبدئي مش تأكيد فوري أو دفع.',choose_package:'استفسر عن المدة والسعر',explore:'استكشف',stay_connected:'تابعنا',photo_notice:'بعض الصور توضيحية لحد ما نرفع صور الشركة الأصلية.',name_ph:'اكتب اسمك',hotel_ph:'اسم الفندق في شرم الشيخ',notes_ph:'أي سؤال أو طلب إضافي؟',package_for:'للفرد',reels:'الريلز',whatsapp_booking:'احجز على واتساب',tap_to_watch:'اضغط على أي ريل وشوف الرحلة بنفسك.',reels_for_ride:'فيديوهات الرحلة دي',reel_book_hint:'عجبتك المغامرة؟ اسألنا عن المواعيد المتاحة.'},
 ru:{rides:'Прогулки',about:'О нас',gallery:'Галерея',faq:'Вопросы',book:'Бронирование',book_now:'ЗАБРОНИРОВАТЬ',plan_your_ride:'ЗАПЛАНИРОВАТЬ',scroll_explore:'СМОТРЕТЬ ПРОГУЛКИ ↓',signature_experience:'SHAMS HORSES',price_label:'ЦЕНА',ask_price:'Уточнить цену',details:'ПОДРОБНЕЕ',follow_our_story:'СЛЕДИТЕ ЗА НАМИ',unforgettable:'ПУТЕШЕСТВИЕ НА ВСЮ ЖИЗНЬ.',send_request:'Отправить заявку',not_confirmed:'Наша команда подтвердит наличие мест, трансфер и цену.',your_name:'Ваше имя *',contact_number:'WhatsApp / телефон *',phone_prefix_hint:'Укажите код страны (+20, +44, +7...), чтобы мы могли написать вам в WhatsApp.',experience:'Маршрут *',package:'Продолжительность / пакет',preferred_date:'Желаемая дата *',preferred_time:'Желаемое время',riders:'Участников *',riding_level:'Опыт верховой езды',beginner:'Новичок',experienced:'Опытный',mixed:'Разный уровень',hotel:'Отель / место встречи',special_request:'Дополнительные пожелания',submit_request:'ОТПРАВИТЬ ЗАЯВКУ',privacy:'Это заявка, не мгновенное подтверждение и не оплата.',choose_package:'Уточнить длительность и цену',explore:'ПРОГУЛКИ',stay_connected:'НА СВЯЗИ',photo_notice:'Некоторые фото иллюстративные до загрузки фотографий компании.',name_ph:'Ваше имя',hotel_ph:'Отель в Шарм-эль-Шейхе',notes_ph:'Вопросы и пожелания',package_for:'за человека',reels:'Рилсы',whatsapp_booking:'ЗАПИСЬ В WHATSAPP',tap_to_watch:'Нажмите на видео, чтобы увидеть прогулку.',reels_for_ride:'Видео этой прогулки',reel_book_hint:'Понравилось? Уточните свободные даты.'}
};
let language = (()=>{try{return localStorage.getItem('shams-lang')||'en'}catch(_){return 'en'}})();
if(!UI[language]) language='en';
const loc=(row,prefix='')=>row?.[prefix+language] || row?.[prefix+'en'] || '';
const tt=(obj)=>obj?.[language]||obj?.en||'';
const getTour=id=>data.tours.find(t=>t.id===Number(id));
const reelTitle=r=>loc(r,'title_')||loc(getTour(r.tour_id),'title_')||'Shams Horses';
const waLink=title=>`https://wa.me/${data.settings.whatsapp}?text=${encodeURIComponent(`Hello Shams Horses! I would like to book: ${title}. Could you confirm availability and details?`)}`;
function setLanguage(lang){
 if(!UI[lang])return;
 language=lang; document.documentElement.lang=lang; document.documentElement.dir=lang==='ar'?'rtl':'ltr';
 // The page remains at the same section when the text direction changes.
 if(window.scrollX!==0) window.scrollTo({left:0,top:window.scrollY,behavior:'instant'});
 try{localStorage.setItem('shams-lang',lang)}catch(_){ }
 qsa('[data-ui]').forEach(el=>{const val=UI[lang][el.dataset.ui];if(val!==undefined)el.textContent=val});
 qsa('[data-copy]').forEach(el=>{let val=tt(data.texts[el.dataset.copy]);if(val)el.textContent=val});
 data.tours.forEach(t=>{
  qsa(`[data-tour-title="${t.id}"]`).forEach(el=>el.textContent=loc(t,'title_'));
  qsa(`[data-tour-desc="${t.id}"]`).forEach(el=>el.textContent=loc(t,'desc_'));
  qsa(`[data-tour-option="${t.id}"]`).forEach(el=>el.textContent=loc(t,'title_'));
 });
 data.packages.forEach(p=>qsa(`[data-package-label="${p.id}"]`).forEach(el=>el.textContent=loc(p,'label_')));
 data.faqs.forEach(f=>{
  qsa(`[data-faq-question="${f.id}"]`).forEach(el=>el.textContent=loc(f,'question_'));
  qsa(`[data-faq-answer="${f.id}"]`).forEach(el=>el.textContent=loc(f,'answer_'));
 });
 data.gallery.forEach(p=>qsa(`[data-gallery-caption="${p.id}"]`).forEach(el=>el.textContent=loc(p,'caption_')));
 data.reels.forEach(r=>{
  qsa(`[data-reel-title="${r.id}"]`).forEach(el=>el.textContent=reelTitle(r));
  qsa(`[data-reel-tour="${r.id}"]`).forEach(el=>el.textContent=loc(getTour(r.tour_id),'title_'));
 });
 qsa('[data-wa-tour]').forEach(el=>{const t=getTour(el.dataset.waTour);if(t)el.href=waLink(loc(t,'title_'))});
 const activeReel=byId('reel-dialog')?.dataset.activeReel;
 if(activeReel){const r=data.reels.find(x=>x.id===Number(activeReel));if(r)fillReelText(r)}
 qsa('[data-placeholder]').forEach(el=>{el.placeholder=UI[lang][el.dataset.placeholder]||''});
 qsa('[data-lang]').forEach(b=>{b.classList.toggle('active',b.dataset.lang===lang);b.setAttribute('aria-pressed',String(b.dataset.lang===lang))});
 if(byId('booking-lang'))byId('booking-lang').value=lang;
 refreshPackageOptions();
}
qsa('[data-lang]').forEach(btn=>btn.addEventListener('click',()=>setLanguage(btn.dataset.lang)));
const menuBtn=qs('.menu-btn'), mainNav=byId('primary-nav');
if(menuBtn){menuBtn.addEventListener('click',()=>{const open=mainNav.classList.toggle('open');menuBtn.setAttribute('aria-expanded',String(open))});qsa('a',mainNav).forEach(a=>a.addEventListener('click',()=>{mainNav.classList.remove('open');menuBtn.setAttribute('aria-expanded','false')}))}
function refreshPackageOptions(){
 const tour=byId('tour-select'), pkg=byId('package-select');if(!tour||!pkg)return;
 const old=pkg.value;pkg.replaceChildren();
 const blank=document.createElement('option');blank.value='';blank.textContent=UI[language].choose_package;pkg.append(blank);
 data.packages.filter(p=>p.tour_id===Number(tour.value)).forEach(p=>{
  const option=document.createElement('option');option.value=p.id;
  option.textContent=[loc(p,'label_'), p.price?`${p.price} ${p.currency} ${UI[language].package_for}`:UI[language].ask_price].filter(Boolean).join(' · ');
  pkg.append(option);
 });
 if([...pkg.options].some(o=>o.value===old))pkg.value=old;
}
if(byId('tour-select'))byId('tour-select').addEventListener('change',refreshPackageOptions);
qsa('[data-choose-tour]').forEach(el=>el.addEventListener('click',()=>{
 const s=byId('tour-select');if(s){s.value=el.dataset.chooseTour;refreshPackageOptions()}
}));
const rideDialog=byId('ride-dialog');
qsa('[data-open-tour]').forEach(el=>el.addEventListener('click',()=>{
 const t=data.tours.find(t=>t.id===Number(el.dataset.openTour));if(!t)return;
 byId('dialog-title').textContent=loc(t,'title_');byId('dialog-desc').textContent=loc(t,'desc_');byId('dialog-details').textContent=loc(t,'details_');
 const cover=t.cover||'https://images.unsplash.com/photo-1512073995635-c7001b907e21?auto=format&fit=crop&w=1200&q=85';
 qs('.dialog-cover',rideDialog).style.backgroundImage=`url(${JSON.stringify(cover)})`;
 const offers=byId('dialog-prices');offers.replaceChildren();
 data.packages.filter(p=>p.tour_id===t.id).forEach(p=>{
  const div=document.createElement('div');div.className='dialog-price';const label=document.createElement('span');label.textContent=loc(p,'label_');const value=document.createElement('strong');value.textContent=p.price?`${p.price} ${p.currency} ${UI[language].package_for}`:UI[language].ask_price;div.append(label,value);offers.append(div);
 });
  byId('dialog-cta').dataset.chooseTour=t.id;
  const wa=byId('dialog-whatsapp');if(wa)wa.href=waLink(loc(t,'title_'));
  const rideReels=data.reels.filter(r=>r.tour_id===t.id);
  const panel=byId('dialog-reels'),grid=byId('dialog-reel-grid');grid.replaceChildren();panel.hidden=!rideReels.length;
  rideReels.forEach(r=>{
   const elem=document.createElement(r.source_type==='instagram'?'a':'button');
   elem.className='dialog-reel-item';
   if(r.source_type==='instagram'){elem.href=r.source;elem.target='_blank';elem.rel='noopener noreferrer'}
   else{elem.type='button';elem.dataset.openReel=r.id}
   const im=document.createElement('img');im.src=r.poster||t.cover||'/assets/shams-logo.jpg';im.alt=reelTitle(r);im.loading='lazy';
   const play=document.createElement('span');play.textContent=r.source_type==='instagram'?'↗':'▶';
   elem.append(im,play);grid.append(elem);
  });
 rideDialog.showModal();document.body.classList.add('modal-open');
}));
if(byId('dialog-cta'))byId('dialog-cta').addEventListener('click',()=>{if(rideDialog.open)rideDialog.close()});
const photoDialog=byId('photo-dialog');
qsa('[data-gallery-photo]').forEach(el=>{
 const open=()=>{qs('img',photoDialog).src=el.dataset.galleryPhoto;qs('p',photoDialog).textContent=qs('figcaption',el)?.textContent||'';photoDialog.showModal();document.body.classList.add('modal-open')};
 el.addEventListener('click',open);el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}})
});
qsa('dialog').forEach(dialog=>{
 qs('.close-dialog',dialog).addEventListener('click',()=>dialog.close());
 dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
 dialog.addEventListener('close',()=>{if(!qsa('dialog').some(d=>d.open))document.body.classList.remove('modal-open')});
});
if(byId('booking-date')){
 const today=new Date();const y=today.getFullYear(),m=String(today.getMonth()+1).padStart(2,'0'),d=String(today.getDate()).padStart(2,'0');
 byId('booking-date').min=`${y}-${m}-${d}`;
}
if(byId('current-year'))byId('current-year').textContent=String(new Date().getFullYear());

// Full-screen reel player: only create video/embed when somebody taps play.
const reelDialog=byId('reel-dialog');
function fillReelText(r){
 const t=getTour(r.tour_id);
 byId('reel-modal-title').textContent=reelTitle(r);
 byId('reel-modal-tour').textContent=loc(t,'title_');
 const wa=byId('reel-modal-wa');if(wa)wa.href=waLink(loc(t,'title_'));
}
function openReel(id){
 const r=data.reels.find(x=>x.id===Number(id));if(!r||r.source_type==='instagram')return;
 if(rideDialog?.open)rideDialog.close();
 const frame=byId('reel-player-frame');frame.replaceChildren();
 const t=getTour(r.tour_id);
 if(r.source_type==='upload'){
  const video=document.createElement('video');video.controls=true;video.playsInline=true;
  video.preload='metadata';video.autoplay=true;video.src=r.source;
  if(r.poster||t?.cover)video.poster=r.poster||t.cover;
  frame.append(video);
  // Playback is user initiated; ignore autoplay blocking without breaking the dialog.
  video.play().catch(()=>{});
 }else if(r.source_type==='youtube'){
  const id=(r.source.match(/\/shorts\/([A-Za-z0-9_-]{11})/)||[])[1];
  if(!id)return;
  const iframe=document.createElement('iframe');iframe.title=reelTitle(r);iframe.loading='lazy';
  iframe.src=`https://www.youtube-nocookie.com/embed/${id}?autoplay=1&playsinline=1&rel=0`;
  iframe.allow='accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture; web-share';
  iframe.referrerPolicy='strict-origin-when-cross-origin';iframe.allowFullscreen=true;
  frame.append(iframe);
 }
 reelDialog.dataset.activeReel=r.id;
 fillReelText(r);
 byId('reel-modal-book').dataset.chooseTour=r.tour_id;
 reelDialog.showModal();document.body.classList.add('modal-open');
}
document.addEventListener('click',e=>{
 const target=e.target.closest('[data-open-reel]');if(!target)return;
 e.preventDefault();openReel(target.dataset.openReel);
});
if(reelDialog){reelDialog.addEventListener('close',()=>{
  const frame=byId('reel-player-frame');
  qsa('video',frame).forEach(v=>v.pause());
  frame.replaceChildren();delete reelDialog.dataset.activeReel;
});}
if(byId('reel-modal-book'))byId('reel-modal-book').addEventListener('click',e=>{
 const s=byId('tour-select');if(s){s.value=e.currentTarget.dataset.chooseTour;refreshPackageOptions()}
 if(reelDialog.open)reelDialog.close();
});

setLanguage(language);
