/* 432 ecosystem: consent-gated, production-only analytics. No form values or identifiers. */
(() => {
  'use strict';
  const self = document.currentScript;
  const host = self && self.dataset.host;
  if (!host || location.protocol !== 'https:' || location.hostname !== host) return;
  const canonical = document.querySelector('link[rel="canonical"]');
  const robots = document.querySelector('meta[name="robots"]');
  if (!canonical || /noindex/i.test(robots?.content || '')) return;
  const url = new URL(canonical.href);
  if (url.origin !== location.origin || url.search || url.hash) return;
  const path = decodeURIComponent(url.pathname).toLowerCase();
  if (/(?:^|\/)(?:admin|wp-admin|wp-login|api|api-os|os|login|account|my-account|past-purchases|checkout|cart|survey|anketa|anketa-sravnenie|music-comparison-survey|анкета)(?:\/|$)/i.test(path)) return;
  if (/survey|анкета|anketa/i.test(path) || location.hash) return;
  const utmKeys = new Set(['utm_source','utm_medium','utm_campaign','utm_content','utm_term','utm_id']);
  const attribution = new URLSearchParams(location.search);
  for (const [k,v] of attribution) {
    if (!utmKeys.has(k) || !/^[A-Za-z0-9._~-]{1,80}$/.test(v)) return;
  }
  url.search = attribution.toString();
  const preference = '432-analytics-consent-v1';
  const read = () => { try { return localStorage.getItem(preference); } catch { return null; } };
  const write = value => { try { localStorage.setItem(preference, value); } catch {} };
  const defaults = {analytics_storage:'denied',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'};
  const allowed = new Set(['contact_click','ticket_link_click','recording_link_click','survey_link_click','publication_download_click','audio_start','donation_link_click','social_link_click']);
  let active = false;
  let cfg;
  let bar;
  const bg = document.documentElement.lang.toLowerCase().startsWith('bg');
  const labels = bg ? {title:'Статистика на посещенията',text:'Разрешавате ли измерване на използването на сайта чрез Google Analytics? Рекламното проследяване е изключено. Можете да промените избора си по всяко време.',yes:'Разрешавам статистиката',no:'Отказвам',settings:'Настройки за статистика'} : {title:'Website statistics',text:'Allow Google Analytics to measure website usage? Advertising tracking is disabled. You can change your choice at any time.',yes:'Allow analytics',no:'Decline',settings:'Analytics settings'};
  // No Google resources are requested until an affirmative consent choice.
  const gtag = function(){ window.dataLayer.push(arguments); };
  function loadTag() {
    if (active) return;
    if (window.gtag || window.dataLayer) return; // Avoid double measurement or an unreviewed existing tag.
    window.dataLayer = [];
    window.gtag = gtag;
    gtag('consent','default',defaults);
    gtag('consent','update',{...defaults,analytics_storage:'granted'});
    let ref = '';
    try { ref = document.referrer ? new URL(document.referrer).origin + '/' : ''; } catch {}
    const safeContext = {page_location:url.href,page_referrer:ref,site_host:host};
    const tag = document.createElement('script');
    tag.async = true;
    tag.referrerPolicy = 'no-referrer';
    if (cfg.mode === 'ga4') {
      gtag('set',{send_page_view:false});
      gtag('js',new Date());
      gtag('config',cfg.measurementId,{...safeContext,send_page_view:false,allow_google_signals:false,allow_ad_personalization_signals:false,cookie_flags:'SameSite=Lax;Secure'});
      gtag('event','page_view',{...safeContext,send_to:cfg.measurementId});
      tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(cfg.measurementId);
    } else {
      window.dataLayer.push({...safeContext,'gtm.start':Date.now(),event:'gtm.js'});
      tag.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(cfg.containerId);
    }
    active = true;
    document.head.appendChild(tag);
  }
  function record(name) {
    if (!active || !allowed.has(name)) return;
    if (cfg.mode === 'ga4') gtag('event',name,{send_to:cfg.measurementId,page_location:url.href,site_host:host});
    else window.dataLayer.push({event:name,page_location:url.href,site_host:host});
  }
  function choose(yes) {
    write(yes ? 'yes' : 'no');
    if (bar) { bar.remove(); bar = null; }
    if (yes) loadTag();
    else if (active) {
      if (cfg.measurementId) window['ga-disable-'+cfg.measurementId] = true;
      active = false;
      gtag('consent','update',defaults);
      location.reload(); // Unload the tag and any listeners installed by it.
    }
  }
  function show() {
    if (bar) { bar.focus(); return; }
    bar = document.createElement('section');
    bar.setAttribute('role','region');
    bar.setAttribute('aria-label',labels.title);
    bar.tabIndex = -1;
    Object.assign(bar.style,{position:'fixed',bottom:'1rem',left:'1rem',right:'1rem',maxWidth:'44rem',margin:'0 auto',padding:'1rem',background:'#fff',color:'#222',border:'1px solid #888',borderRadius:'8px',boxShadow:'0 2px 15px #0003',zIndex:'10000',font:'16px/1.45 system-ui'});
    const title=document.createElement('strong'); title.textContent=labels.title;
    const desc=document.createElement('p'); desc.textContent=labels.text;
    const actions=document.createElement('div');Object.assign(actions.style,{display:'flex',gap:'.6rem',flexWrap:'wrap'});
    for (const [value,label] of [[true,labels.yes],[false,labels.no]]) {
      const button=document.createElement('button');button.type='button';button.textContent=label;
      Object.assign(button.style,{background:'#fff',color:'#222',border:'1px solid #555',padding:'.5rem .75rem',borderRadius:'4px',font:'inherit',cursor:'pointer'});
      button.addEventListener('click',()=>choose(value));actions.appendChild(button);
    }
    bar.append(title,desc,actions);document.body.appendChild(bar);
  }
  function init() {
    const settings=document.createElement('button');settings.type='button';settings.textContent=labels.settings;
    Object.assign(settings.style,{font:'inherit',background:'transparent',color:'inherit',border:'0',textDecoration:'underline',cursor:'pointer',padding:'.5rem'});
    settings.addEventListener('click',show);
    (document.querySelector('footer') || document.body).appendChild(settings);
    if (read()==='yes') loadTag(); else if (read()!=='no') show();
    document.addEventListener('click',e=>{
      const a=e.target instanceof Element && e.target.closest('a[href]');
      if (!a) return;
      let target; try { target=new URL(a.href,location.href); } catch { return; }
      const p=decodeURIComponent(target.pathname).toLowerCase();
      const domain=target.hostname.toLowerCase();
      if (target.protocol==='mailto:' || target.protocol==='tel:' || /(?:^|\/)(?:contact|contacts|контакти|kontakt)(?:\/|$)/i.test(p)) record('contact_click');
      else if (/survey|anketa|анкета/.test(p)) record('survey_link_click');
      else if (/ticket|bilet|билет/.test(p)) record('ticket_link_click');
      else if (/donat|support|дарени|dareni/.test(p)) record('donation_link_click');
      else if (domain==='bandcamp.com'||domain.endsWith('.bandcamp.com')) record('recording_link_click');
      else if (/\.pdf$/i.test(p)) record('publication_download_click');
      else if (['www.facebook.com','facebook.com','www.instagram.com','instagram.com','www.youtube.com','youtube.com','youtu.be'].includes(domain)) record('social_link_click');
    });
    document.addEventListener('play',e=>{if(e.target instanceof HTMLAudioElement)record('audio_start');},true);
  }
  fetch('/metrics-config.json',{credentials:'omit',cache:'no-store',redirect:'error'})
    .then(r=>{if(!r.ok)throw Error('config unavailable');return r.json();})
    .then(c=>{
      if (c.host!==host || c.enabled!==true || c.googleSettingsReviewed!==true) return;
      if (c.mode==='ga4' ? !/^G-[A-Z0-9]{6,15}$/.test(c.measurementId||'') :
          c.mode==='gtm' ? !/^GTM-[A-Z0-9]{4,15}$/.test(c.containerId||'') : true) return;
      cfg=c;init();
    }).catch(()=>{});
})();
