/* Advertising. Nothing is loaded and nothing is drawn unless sections.json
   carries ads.enabled true and a valid ca-pub- publisher ID.
   The admin panel writes that block; this file only reads it. */
(function () {
  'use strict';
  var LOADER = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js';
  var art = document.querySelector('article.art');
  if (!art || !window.fetch || !document.head) return;

  fetch('/sections.json', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (cfg) {
      var ads = (cfg && cfg.ads) || {};
      var client = String(ads.pubId || '').trim();
      if (!ads.enabled || !/^ca-pub-\d{16}$/.test(client)) return;

      /* the verification snippet already sits in the head of every page; only
         add the loader if it is somehow missing, so it never loads twice */
      var loaded = [].some.call(document.scripts, function (s) {
        return (s.src || '').indexOf('adsbygoogle.js') >= 0;
      });
      if (!loaded) {
        var loader = document.createElement('script');
        loader.async = true;
        loader.src = LOADER + '?client=' + encodeURIComponent(client);
        loader.crossOrigin = 'anonymous';
        document.head.appendChild(loader);
      }

      var slot = String(ads.slot || '').trim();
      var paras = [].filter.call(art.children, function (el) { return el.tagName === 'P'; });
      var after = [];
      if (paras.length >= 8) after = [2, Math.min(paras.length - 2, Math.max(6, Math.round(paras.length * 0.62)))];
      else if (paras.length >= 4) after = [2];
      else if (paras.length >= 2) after = [1];

      after.forEach(function (i) {
        var p = paras[i];
        if (!p) return;
        var box = document.createElement('div');
        box.className = 'adslot';
        box.style.cssText = 'margin:44px auto;max-width:530px;width:100%;text-align:center';
        var ins = document.createElement('ins');
        ins.className = 'adsbygoogle';
        ins.style.cssText = 'display:block;width:100%';
        ins.setAttribute('data-ad-client', client);
        ins.setAttribute('data-ad-format', 'auto');
        ins.setAttribute('data-full-width-responsive', 'true');
        if (slot) ins.setAttribute('data-ad-slot', slot);
        box.appendChild(ins);
        p.parentNode.insertBefore(box, p.nextSibling);
        (window.adsbygoogle = window.adsbygoogle || []).push({});
      });
    })
    .catch(function () { /* no settings, no ads, no noise */ });
})();
