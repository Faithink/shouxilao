/* Shared presentation and accessibility. No financial/storage calculations. */
(() => {
  'use strict';
  const paths = {
    search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
    x: '<path d="m6 6 12 12M18 6 6 18"/>',
    chevron: '<path d="m8 10 4 4 4-4"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
    panel: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16m7-11-3 3 3 3"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    alert: '<path d="m10.3 4.5-8 14A1.5 1.5 0 0 0 3.6 21h16.8a1.5 1.5 0 0 0 1.3-2.5l-8-14a2 2 0 0 0-3.4 0Z"/><path d="M12 9v5m0 3h.01"/>'
  };
  const icon = key => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[key] || paths.info}</svg>`;
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const segments = new WeakMap();
  const segmentStates = new Set();
  const segmentQueue = new Set();
  const lastGeoById = new Map();
  let segmentFrame = 0;
  const flushSegments = () => {
    segmentFrame = 0;
    const updates = [...segmentQueue].filter(s => s.group.isConnected).map(s => [s,s.measure()]);
    segmentQueue.clear();
    updates.forEach(([s,layout]) => s.paint(layout));
  };
  const animations = new WeakMap();
  const hintedStrips = new Set();
  function hintStrip(group, key) {
    if (!group.matches('.chips,#indstrip') || reduced.matches || hintedStrips.has(key)) return;
    setTimeout(() => {
      if (!group.isConnected || group.scrollWidth <= group.clientWidth + 20 || hintedStrips.has(key)) return;
      hintedStrips.add(key);
      const origin = group.scrollLeft, distance = Math.min(64, group.scrollWidth - group.clientWidth - origin);
      if (distance < 20) return;
      let cancelled = false, started;
      const events = ['pointerdown','wheel','keydown','focusin'];
      const cancel = () => { cancelled = true; cleanup(); };
      const cleanup = () => events.forEach(event => group.removeEventListener(event, cancel));
      events.forEach(event => group.addEventListener(event, cancel, {passive:true}));
      const tick = time => {
        if (cancelled || !group.isConnected || reduced.matches) { cleanup(); return; }
        started ??= time;
        const progress = Math.min(1, (time - started) / 1100);
        group.scrollLeft = origin + distance * Math.sin(progress * Math.PI) ** 2;
        if (progress < 1) requestAnimationFrame(tick); else { group.scrollLeft = origin; cleanup(); }
      };
      requestAnimationFrame(tick);
    }, 550);
  }
  let modalId = 0;
  const modalStates = new Map();
  const inertStates = new Map();
  const focusable = el => [...el.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')].filter(n => !n.disabled && n.tabIndex >= 0 && !n.closest('[inert]') && n.getClientRects().length);

  function segment(group) {
    if (segments.has(group)) { segments.get(group)(); return; }
    group.classList.add('sx-segment');
    const indicator = document.createElement('span');
    indicator.className = 'sx-indicator'; indicator.setAttribute('aria-hidden','true');
    group.append(indicator);
    let buttons = [], last = null;
    const saved = {group};
    const schedule = () => {
      segmentQueue.add(saved);
      if (!segmentFrame) segmentFrame = requestAnimationFrame(flushSegments);
    };
    const resize = new ResizeObserver(() => {
      if (!segmentFrame) segmentFrame = requestAnimationFrame(flushSegments);
      segmentQueue.add(saved);
    });
    const syncButtons = () => {
      const next = [...group.children].filter(n => n.tagName === 'BUTTON');
      buttons.filter(b => !next.includes(b)).forEach(b => resize.unobserve(b));
      next.filter(b => !buttons.includes(b)).forEach(b => resize.observe(b));
      buttons = next;
    };
    saved.measure = () => {
      syncButtons();
      const selected = buttons.find(b => b.classList.contains('on'));
      const visible = !!(selected && selected.offsetWidth > 0 && selected.offsetHeight > 0);
      return {
        selected,
        buttons: [...buttons],
        visible,
        x: visible ? selected.offsetLeft : 0,
        y: visible ? selected.offsetTop : 0,
        width: visible ? selected.offsetWidth : 0,
        height: visible ? selected.offsetHeight : 0,
        gw: group.clientWidth,
        gh: group.clientHeight,
        breakpoint: innerWidth < 621 ? 'phone' : innerWidth < 1050 ? 'tablet' : 'desktop',
        left: group.scrollLeft > 2,
        right: group.scrollWidth - group.clientWidth - group.scrollLeft > 2
      };
    };
    saved.paint = p => {
      if (!group.contains(indicator)) group.append(indicator);
      p.buttons.forEach(b => {
        if (b.dataset.tab) { if (b===p.selected) b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current'); }
        else b.setAttribute('aria-pressed',String(b===p.selected));
      });
      const sameContext = !!(last && last.gw === p.gw && last.gh === p.gh && last.breakpoint === p.breakpoint);
      const shouldAnimate = !reduced.matches && sameContext;
      group.dataset.motionReady = String(shouldAnimate);
      indicator.hidden = !p.visible;
      if (!last || ['x','y','width','height'].some(k => Math.abs(p[k]-last[k])>.1)) {
        indicator.style.width = p.width+'px'; indicator.style.height = p.height+'px';
        indicator.style.transform = `translate3d(${p.x}px,${p.y}px,0)`;
      }
      group.dataset.overflowLeft=String(p.left);group.dataset.overflowRight=String(p.right);
      if (group.id && p.visible) {
        lastGeoById.set(group.id, { x: p.x, y: p.y, width: p.width, height: p.height, gw: p.gw, gh: p.gh, breakpoint: p.breakpoint });
      }
      last=p;
    };
    const observer = new MutationObserver(schedule);
    observer.observe(group,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['class']});
    resize.observe(group);
    group.addEventListener('scroll',schedule,{passive:true});
    Object.assign(saved,{observer,resize});
    segments.set(group,schedule);segmentStates.add(saved);
    // Initial mount: if this keyed segment (e.g. #mkseg) was just re-rendered on selection change,
    // glide smoothly from its previous pill position instead of snapping.
    const first = saved.measure();
    const prev = group.id ? lastGeoById.get(group.id) : null;
    if (prev && first.visible && !reduced.matches && prev.breakpoint === first.breakpoint && Math.abs(prev.gw - first.gw) < 40 && Math.abs(prev.x - first.x) > 1) {
      group.dataset.motionReady = 'false';
      indicator.hidden = false;
      indicator.style.width = prev.width + 'px';
      indicator.style.height = prev.height + 'px';
      indicator.style.transform = `translate3d(${prev.x}px,${prev.y}px,0)`;
      last = { ...first, x: prev.x, y: prev.y, width: prev.width, height: prev.height };
      requestAnimationFrame(() => {
        if (!group.isConnected) return;
        saved.paint(saved.measure());
      });
    } else {
      saved.paint(first);
    }
    hintStrip(group,group.id||'pool-scopes');
  }

  function syncModals() {
    const masks = [...document.querySelectorAll('.mask,.a2mask')];
    let restoreFocus = null;
    masks.forEach((mask, index) => mask.inert = index < masks.length - 1);
    for (const [mask, saved] of modalStates) {
      if (mask.isConnected) continue;
      modalStates.delete(mask);
      if (saved.focus?.isConnected) restoreFocus = saved.focus;
    }
    for (const mask of masks) {
      if (modalStates.has(mask)) continue;
      const box = mask.querySelector('.dlg,.a2box,[role=dialog]');
      if (!box) continue;
      box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true');
      const heading = box.querySelector('h2,h3');
      if (heading && !box.hasAttribute('aria-label')) {
        heading.id ||= 'sx-dialog-' + ++modalId;
        box.setAttribute('aria-labelledby', heading.id);
      }
      modalStates.set(mask, {focus: window.ShouxiUI.lastFocus || document.activeElement});
      requestAnimationFrame(() => { if (mask.isConnected && !mask.inert && !mask.contains(document.activeElement)) focusable(mask)[0]?.focus({preventScroll:true}); });
    }
    if (masks.length) {
      document.body.classList.add('sx-modal-open');
      for (const el of document.body.children) {
        if (el.matches('.mask,.a2mask') || ['SCRIPT','STYLE'].includes(el.tagName)) continue;
        if (!inertStates.has(el)) inertStates.set(el, el.inert);
        el.inert = true;
      }
    } else {
      document.body.classList.remove('sx-modal-open');
      for (const [el, previous] of inertStates) el.inert = previous;
      inertStates.clear();
    }
    if (restoreFocus && !restoreFocus.closest('[inert]')) restoreFocus.focus({preventScroll:true});
  }

  const busyControls = new Map();
  const busySelector = '#main button:not(#privbtn):not([data-th]),#main select,#entry input,#divrec input,#allocation-targets input,#ov,#autoref';
  function syncSaving() {
    const busy = document.body.dataset.storageSaving === 'true';
    for (const [el, disabled] of busyControls) {
      if (!el.isConnected || !busy) { if (el.isConnected) el.disabled = disabled; busyControls.delete(el); }
    }
    const selector = document.body.dataset.storageRestoring === 'true' ? busySelector + ',#main input,#main textarea' : busySelector;
    if (busy) document.querySelectorAll(selector).forEach(el => {
      if (!busyControls.has(el)) busyControls.set(el, el.disabled);
      el.disabled = true;
    });
    document.querySelector('#entry')?.setAttribute('aria-busy', String(busy));
  }

  let marqueeFrame = 0;
  function syncMarquees() {
    if (marqueeFrame) cancelAnimationFrame(marqueeFrame);
    marqueeFrame = requestAnimationFrame(() => {
      marqueeFrame = 0;
      const items = [];
      document.querySelectorAll('.sx-hn-name, table.pool .sx-name').forEach(box => {
        const inner = box.querySelector('.sx-marquee-inner');
        if (!inner) return;
        if (box.classList.contains('is-marquee')) {
          box.classList.remove('is-marquee');
          box.style.removeProperty('--sx-marquee-dist');
          box.style.removeProperty('--sx-marquee-dur');
        }
        items.push([box, inner]);
      });
      if (!items.length) return;
      // 批量读：只触发一次 layout，避免 200+ 行交替读写导致的强制重排
      const toEnable = [];
      for (const [box, inner] of items) {
        const cw = box.clientWidth;
        const overflow = inner.scrollWidth - cw;
        if (overflow > 2 && cw > 0) toEnable.push([box, overflow]);
      }
      // 批量写
      for (const [box, overflow] of toEnable) {
        const dist = overflow + 6;
        const dur = Math.max(5.5, Math.min(13, dist / 18 + 3.5));
        box.style.setProperty('--sx-marquee-dist', `-${dist}px`);
        box.style.setProperty('--sx-marquee-dur', `${dur.toFixed(1)}s`);
        box.classList.add('is-marquee');
      }
    });
  }

  function syncScrollFades() {
    document.querySelectorAll('.sx-hscroll-wrap').forEach(wrap => {
      const scroller = wrap.querySelector('.sx-hscroll');
      if (!scroller) return;
      const update = () => {
        const w = scroller.clientWidth;
        const overflow = scroller.scrollWidth - w;
        const remain = overflow - scroller.scrollLeft;
        wrap.classList.toggle('has-right-fade', remain > 4);
        wrap.classList.toggle('has-left-scroll', scroller.scrollLeft > 2);
        wrap.classList.toggle('is-draggable', overflow > 2);
        if (w > 0) scroller.style.setProperty('--sx-hscroll-w', `${w}px`);
      };
      if (!scroller.dataset.fadeBound) {
        scroller.dataset.fadeBound = '1';
        scroller.addEventListener('scroll', update, { passive: true });
        // Prevent mobile/desktop browsers from horizontally jumping when focusing/toggling a wide <summary>
        let savedScrollLeft = 0;
        scroller.addEventListener('pointerdown', e => {
          if (e.target.closest('summary.hsum')) savedScrollLeft = scroller.scrollLeft;
        }, { passive: true });
        scroller.addEventListener('toggle', e => {
          if (e.target.matches('details.hrow')) {
            const targetLeft = savedScrollLeft;
            scroller.scrollLeft = targetLeft;
            requestAnimationFrame(() => { scroller.scrollLeft = targetLeft; update(); });
          }
        }, true);
        // Desktop mouse drag-to-scroll (ignores interactive buttons/inputs & expanded .hbody)
        let dragging = false, moved = false, startX = 0, startLeft = 0;
        scroller.addEventListener('pointerdown', e => {
          if (e.pointerType !== 'mouse' || e.button !== 0) return;
          if (e.target.closest('button,a,input,select,.hbody')) return;
          if (scroller.scrollWidth <= scroller.clientWidth + 2) return;
          dragging = true; moved = false; startX = e.clientX; startLeft = scroller.scrollLeft;
          scroller.classList.add('is-dragging');
        });
        window.addEventListener('pointermove', e => {
          if (!dragging) return;
          const dx = e.clientX - startX;
          if (Math.abs(dx) > 4) moved = true;
          if (moved) { scroller.scrollLeft = startLeft - dx; }
        });
        window.addEventListener('pointerup', () => {
          if (!dragging) return;
          dragging = false;
          scroller.classList.remove('is-dragging');
          if (moved) {
            const suppress = ev => { ev.preventDefault(); ev.stopPropagation(); };
            scroller.addEventListener('click', suppress, { capture: true, once: true });
            setTimeout(() => scroller.removeEventListener('click', suppress, { capture: true }), 0);
          }
        });
      }
      update();
    });
  }

  function enhance() {
    for (const saved of segmentStates) if (!saved.group.isConnected) { saved.observer.disconnect(); saved.resize.disconnect(); segmentStates.delete(saved); }
    document.querySelectorAll('header nav,.tabbar,.seg,.sx-filter-card>.chips,#indstrip').forEach(segment);
    document.querySelectorAll('th[data-k]').forEach(th => {
      th.tabIndex = 0; th.setAttribute('role', 'columnheader');
      th.setAttribute('aria-label', th.textContent.trim() + '，点击切换排序');
    });
    // SVG coordinates scale with the card; keep chart text at least 11 CSS px.
    document.querySelectorAll('.sx-chart-shell svg.chart').forEach(svg => {
      const ratio=svg.getBoundingClientRect().width/svg.viewBox.baseVal.width;if(!(ratio>0))return;
      svg.querySelectorAll('text').forEach(text=>{const base=+text.getAttribute('font-size')||11,size=Math.max(base,11/ratio).toFixed(2)+'px';if(text.style.fontSize!==size)text.style.fontSize=size});
    });
    syncModals(); syncSaving(); syncMarquees(); syncScrollFades();
  }

  function feedback(el, frames, duration = 220) {
    if (!el || reduced.matches) return;
    animations.get(el)?.cancel();
    const animation = el.animate(frames, {duration,easing:'cubic-bezier(.22,1,.36,1)'});
    animations.set(el, animation);
  }

  function start() {
    const headerNav = document.querySelector('header nav');
    const mobile = document.querySelector('.tabbar');
    if (headerNav && mobile) [...headerNav.querySelectorAll('button[data-tab]')].forEach(b => {
      const source = mobile.querySelector(`[data-tab="${b.dataset.tab}"] svg`);
      if (source) b.prepend(source.cloneNode(true));
      const text = [...b.childNodes].find(n => n.nodeType === Node.TEXT_NODE);
      if (text) { const span = document.createElement('span'); span.textContent = text.textContent; text.replaceWith(span); }
    });
    const bell = document.querySelector('header .bell');
    if (bell && !bell.querySelector('.sx-rail-label')) {
      const label = document.createElement('span');
      label.className = 'sx-rail-label';
      label.textContent = '价格提醒';
      bell.append(label);
    }
    const rail = document.createElement('button'); rail.className = 'sx-rail-toggle'; rail.type = 'button';
    rail.innerHTML = icon('panel') + '<span class="sx-rail-label">收起侧栏</span>';
    rail.setAttribute('aria-label','收起侧栏'); rail.setAttribute('aria-expanded','true');
    const themeBtn = document.createElement('button'); themeBtn.className = 'sx-theme-quick'; themeBtn.type = 'button';
    const isDarkNow = () => {
      const t = document.documentElement.dataset.theme;
      if (t === 'dark') return true;
      if (t === 'light') return false;
      return matchMedia('(prefers-color-scheme: dark)').matches;
    };
    const syncThemeBtn = () => {
      const dark = isDarkNow();
      const text = dark ? '切换浅色' : '切换深色';
      themeBtn.setAttribute('aria-label', text);
      themeBtn.title = text;
      themeBtn.innerHTML = (dark
        ? '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>'
        : '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>')
        + `<span class="sx-rail-label">${text}</span>`;
    };
    themeBtn.onclick = () => {
      const next = isDarkNow() ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem('theme', next); } catch (_) {}
      document.querySelectorAll('#themeseg button').forEach(x => x.classList.toggle('on', x.dataset.th === next));
      syncThemeBtn();
      enhance();
    };
    new MutationObserver(syncThemeBtn).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    syncThemeBtn();
    try { if (localStorage.getItem('shouxi-rail') === 'collapsed') document.body.classList.add('sx-rail-collapsed'); } catch (_) {}
    const syncRail = () => {
      const collapsed = document.body.classList.contains('sx-rail-collapsed');
      rail.setAttribute('aria-expanded', String(!collapsed)); rail.setAttribute('aria-label', collapsed ? '展开侧栏' : '收起侧栏');
      document.querySelectorAll('header nav button[data-tab]').forEach(b => { b.title = b.textContent.trim(); b.setAttribute('aria-label', b.title); });
      enhance();
    };
    let railMotionTimer;
    rail.onclick = () => { document.body.classList.add('sx-rail-motion'); document.body.classList.toggle('sx-rail-collapsed'); clearTimeout(railMotionTimer); railMotionTimer = setTimeout(() => document.body.classList.remove('sx-rail-motion'),360); try { localStorage.setItem('shouxi-rail',document.body.classList.contains('sx-rail-collapsed')?'collapsed':'expanded'); } catch (_) {} syncRail(); };
    document.querySelector('header')?.append(themeBtn, rail); syncRail();
    // Resize events precede animation frames; avoid painting stale rail/market geometry
    // while ResizeObserver waits for its delivery later in the same frame.
    window.addEventListener('resize', () => {
      document.body.classList.remove('sx-rail-motion');
      for (const saved of segmentStates) if (saved.group.isConnected) segmentQueue.add(saved);
      if(segmentFrame)cancelAnimationFrame(segmentFrame);flushSegments();requestAnimationFrame(enhance);
    });
    document.addEventListener('toggle',()=>requestAnimationFrame(enhance),true);
    document.addEventListener('shouxi:saving', syncSaving);
    document.addEventListener('click', e => {
      if (document.body.dataset.storageSaving === 'true' && e.target.closest(busySelector)) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    new MutationObserver(mutations => {
      syncSaving();
      if (mutations.some(m => [...m.addedNodes,...m.removedNodes].some(n => n.nodeType === 1 && !n.classList.contains('sx-indicator')))) {
        requestAnimationFrame(enhance);
      }
    }).observe(document.body, {childList:true,subtree:true});
    document.addEventListener('focusin', e => { if (e.target !== document.body && !e.target.closest('.mask,.a2mask')) window.ShouxiUI.lastFocus = e.target; }, true);
    document.addEventListener('pointerdown', e => { window.ShouxiUI.lastFocus = e.target.closest('button,a,input,select,summary,[tabindex]') || document.activeElement; }, true);
    document.addEventListener('keydown', e => {
      const masks = [...document.querySelectorAll('.mask,.a2mask')], top = masks.at(-1);
      if (top?.matches('.a2mask') && e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); top.remove(); enhance(); return; }
      if (top && e.key === 'Tab') {
        const items = focusable(top), first = items[0], last = items.at(-1);
        if (!first) { e.preventDefault(); return; }
        if (e.shiftKey && (document.activeElement === first || !top.contains(document.activeElement))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && (document.activeElement === last || !top.contains(document.activeElement))) { e.preventDefault(); first.focus(); }
      }
      const th = e.target.closest('th[data-k]');
      if (th && ['Enter',' '].includes(e.key)) { e.preventDefault(); th.click(); }
    }, true);
    document.addEventListener('click', e => {
      const navBtn = e.target.closest('.tabbar button[data-tab], header nav button[data-tab]');
      if (navBtn && !navBtn.classList.contains('on')) {
        const tab = navBtn.dataset.tab;
        document.querySelectorAll('.tabbar button[data-tab], header nav button[data-tab]').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
        for (const saved of segmentStates) {
          if (saved.group.matches('.tabbar, header nav') && saved.group.isConnected) {
            saved.paint(saved.measure());
          }
        }
      }
      const fav = e.target.closest('button.fav');
      if (fav) requestAnimationFrame(() => feedback(document.querySelector(`button.fav[data-fav="${fav.dataset.fav}"]`),[{transform:'scale(.8)'},{transform:'scale(1.2)'},{transform:'scale(1)'}],280));
      if (e.target.closest('[data-st],[data-ind],[data-mk],th[data-k]')) requestAnimationFrame(() => feedback(document.querySelector('#tb'),[{opacity:.6},{opacity:1}]));
    });
    document.addEventListener('shouxi:route', () => {
      // 保持页面切换轻快无卡顿，仅做极轻微透明度衔接，动效聚焦在导航滑块的丝滑流动上
      const main = document.querySelector('#main');
      if (main && !reduced.matches) {
        feedback(main, [{ opacity: 0.86 }, { opacity: 1 }], 150);
      }
    });
    if (document.fonts) document.fonts.ready.then(enhance);
    enhance();
  }
  const back = () => {
    if (document.querySelector('.mask,.a2mask')) { document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); return true; }
    const close = document.querySelector('#main[data-search-open="true"] .sx-search-close');
    if (close && close.getClientRects().length) { close.click(); return true; }
    return false;
  };
  window.ShouxiUI = {icon, escape, enhance, feedback, back, lastFocus:null};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',start,{once:true}); else start();
})();
