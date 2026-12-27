// Keeps a copy of the website so the app opens without internet.
// Always tries the internet first, so daily edits show up straight away.
const CACHE='darse-quran-1';
const FILES=['./','index.html','teachers.csv','new-lessons.csv','manifest.webmanifest','icons/icon-192.png'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('darse-quran-')&&x!==CACHE).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url),mine=u.origin===location.origin,font=/^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if(e.request.method!=='GET'||!(mine||font))return;
  e.respondWith((async()=>{
    const c=await caches.open(CACHE);
    if(font){const hit=await c.match(e.request);if(hit)return hit}
    try{const r=await fetch(e.request);if(r.ok||r.type==='opaque')e.waitUntil(c.put(e.request,r.clone()));return r}
    catch(err){const hit=await c.match(e.request,{ignoreSearch:true})||(e.request.mode==='navigate'&&await c.match('./'));if(hit)return hit;throw err}
  })());
});
