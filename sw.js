/* 网页版的离线缓存:页面本体和图片先用缓存(后台更新),数据快照优先取最新、断网时用上一次的 */
const V="shouxi-pwa-2.1.0-202612121106";
self.addEventListener("message",e=>{if(e.data?.type==="SHOUXI_CACHE_VERSION"&&e.ports[0])e.ports[0].postMessage(V)});
self.addEventListener("install",e=>{e.waitUntil((async()=>{
  const c=await caches.open(V);
  // Activate only after the complete application shell (including 2.0 resources) is available.
  await c.addAll(["./","./index.html","./pwa.js","./ui.js","./ui.css","./logo.png","./manifest.webmanifest"].map(url=>new Request(new URL(url,self.location.href),{cache:"reload"})));
  await self.skipWaiting();
})())});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith("shouxi-pwa-")&&k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{
  const r=e.request; if(r.method!=="GET"||!r.url.startsWith(self.location.origin)) return;
  const isData=/\/data\/|\/profiles\.json/.test(r.url);
  e.respondWith((async()=>{
    const c=await caches.open(V);
    if(isData){
      try{const n=await fetch(r,{cache:"no-cache"}); if(n.ok) c.put(r,n.clone()); return n}catch(err){const h=await c.match(r); if(h) return h; throw err}
    }
    const h=await c.match(r,{ignoreSearch:true});
    const net=fetch(r).then(n=>{if(n.ok) c.put(r,n.clone()); return n}).catch(()=>h);
    return h||net;
  })());
});
