// Video Download — animacije i živi demo (bez biblioteka, bez praćenja). Ako korisnik ne želi pokret, sve je statično.
(() => {
  "use strict";
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const T = window.VD_TEXT || {};
  const num = (x) => x.toFixed(1).replace(".", T.decimal || ".");  // 8,4 MB/s na jezicima sa zarezom

  // Zaglavlje: staklo poslije prvog skrola, malo dugme za preuzimanje kad hero nestane.
  const header = $("header"), hero = $(".hero");
  const onScroll = () => {
    header.classList.toggle("scrolled", scrollY > 8);
    header.classList.toggle("past-hero", hero && scrollY > hero.offsetHeight - 80);
  };
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // „Na vrh": vidljivo tek poslije dva ekrana (PatternFly/Red Hat); vraća na vrh bez #top u adresi.
  const toTop = $(".to-top");
  if (toTop) {
    const showTop = () => toTop.classList.toggle("show", scrollY > innerHeight * 2);
    addEventListener("scroll", showTop, { passive: true });
    showTop();
    toTop.addEventListener("click", (e) => {
      e.preventDefault();
      scrollTo({ top: 0, behavior: calm ? "instant" : "smooth" });
      $(".brand")?.focus({ preventScroll: true });  // tastatura nastavlja od vrha, ne od dna stranice
    });
  }

  // Meni na telefonu (☰): otvara iste linkove; zatvara se na link, Esc ili kad se prozor raširi.
  const menuBtn = $(".menu-btn"), menu = $("#mobile-nav");
  if (menuBtn && menu) {
    const setMenu = (open) => { menu.hidden = !open; menuBtn.setAttribute("aria-expanded", open); };
    menuBtn.addEventListener("click", () => setMenu(menu.hidden));
    menu.addEventListener("click", (e) => e.target.closest("a") && setMenu(false));
    addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !menu.hidden) { setMenu(false); menuBtn.focus(); }
    });
    matchMedia("(min-width: 1041px)").addEventListener("change", (e) => e.matches && setMenu(false));
  }

  // Pauza animacije (demo, pozadina, sjaj). Sajt ništa ne pamti u pregledniku, pa važi dok je stranica otvorena.
  const toggle = $(".anim-toggle");
  let paused = false;
  const setPaused = (on) => {
    paused = on;
    document.documentElement.classList.toggle("paused", on);
    if (!toggle) return;
    toggle.setAttribute("aria-pressed", on);
    $("span", toggle).textContent = on ? toggle.dataset.play : toggle.dataset.pause;
  };
  if (toggle && calm) toggle.hidden = true;  // ko ne želi pokret, ionako ništa ne teče samo

  // Pojavljivanje pri skrolu (i „crtanje" linije koraka). Ako posmatranje ne proradi (stari
  // preglednik, pozadinska kartica), sve postaje vidljivo najkasnije poslije 2,5 s.
  const showAll = () => $$("[data-reveal], .steps").forEach((el) => el.classList.add("in"));
  const canObserve = "IntersectionObserver" in window;
  if (!canObserve) showAll();
  if (canObserve) {
  setTimeout(() => { const first = $(".hero [data-reveal]"); if (first && !first.classList.contains("in")) showAll(); }, 2500);
  const seen = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); seen.unobserve(e.target); }
  }, { threshold: 0.15, rootMargin: "0px 0px -40px 0px" });
  $$("[data-reveal], .steps").forEach((el) => (calm ? el.classList.add("in") : seen.observe(el)));

  // Brojevi koji odbroje do vrijednosti kad se pojave.
  const count = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      count.unobserve(e.target);
      const el = e.target, end = Number(el.dataset.count), suffix = el.dataset.suffix || "", t0 = performance.now();
      const fmt = (n) => n.toLocaleString(document.documentElement.lang) + suffix;
      if (calm) { el.textContent = fmt(end); continue; }
      const tick = (t) => {
        const k = Math.min(1, (t - t0) / 1200), eased = 1 - Math.pow(1 - k, 3);
        el.textContent = fmt(Math.round(end * eased));
        if (k < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  }, { threshold: 0.6 });
  $$("[data-count]").forEach((el) => count.observe(el));
  }

  // Svjetlo na pločicama prati miša.
  $$(".tile").forEach((tile) => tile.addEventListener("pointermove", (e) => {
    const r = tile.getBoundingClientRect();
    tile.style.setProperty("--x", `${e.clientX - r.left}px`);
    tile.style.setProperty("--y", `${e.clientY - r.top}px`);
  }));

  // Prozor programa se lagano naginje prema mišu: demo u „Kako radi" i snimak na vrhu (Ahmed 6.12.2026: kao demo
  // dok je bio na vrhu). Nagib se postavlja na .app odnosno .shots, a vidljivi okvir ga nasljeđuje (site.css).
  const app = $(".app");
  const tilts = [[$(".stage"), app], [$(".hero-shots"), $("[data-shots]")]].filter(([area, el]) => area && el);
  const untilt = (el) => { el.style.removeProperty("--ry"); el.style.removeProperty("--rx"); };
  if (!calm && matchMedia("(pointer: fine)").matches) for (const [area, el] of tilts) {
    area.addEventListener("pointermove", (e) => {
      if (paused) return;
      const r = area.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      el.style.setProperty("--ry", `${x * 12}deg`);
      el.style.setProperty("--rx", `${-y * 10}deg`);
    });
    area.addEventListener("pointerleave", () => untilt(el));
  }

  // Živi demo: „Zalijepi" doda red koji se preuzme kao u pravom programu.
  const rows = $(".rows"), paste = $(".paste"), announce = $("[data-announce]");
  const demoGo = $(".app-tools .go");
  const demos = T.demos || [];
  const filters = $$(".demo-filter"), summary = $("[data-summary]");
  const updateCounts = () => {
    if (!rows) return;
    const all = $$(".row", rows), done = $$(".done-row", rows).length;
    for (const filter of filters) {
      const count = { all: all.length, active: all.length - done, waiting: 0, done, failed: 0 }[filter.dataset.filter];
      filter.textContent = filter.dataset.template.replace("{count}", count);
    }
    if (summary) summary.textContent = (T.summary_done || "").replace("{count}", done);
  };
  // Čitaču ekrana javljamo samo ono što je posjetilac sam pokrenuo (bez procenata i bez samostalnih redova).
  const say = (text, title) => { if (announce && text) announce.textContent = text.replace("{t}", title); };
  let next = 0, busy = false, idle, progressFrame = 0, resumeProgress = null;
  const svgFolder = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h6l2 2h10v11H3z"/></svg>';
  const rowMarkup = (d, finished) => `<div class="thumb" style="--t1:${d.c1};--t2:${d.c2}"><i>${d.len}</i></div>
      <div class="row-main"><div class="t"></div><div class="row-detail"><span class="format-pill"></span><span class="s${finished ? " done" : ""}"></span></div>
      <div class="bar-p"${finished ? " hidden" : ""}><b class="${d.audio ? "audio" : ""}"></b></div></div>
      <div class="row-actions"><span class="row-play">▶</span><span class="ico" aria-hidden="true">${finished ? svgFolder : "■"}</span><span class="row-convert">MP3</span><span class="row-remove">×</span></div>`;
  const addRow = (byUser = false) => {
    if (!rows || busy || !demos.length) return;
    busy = true; paste.classList.remove("pulse");
    if (app) app.classList.add("downloading");
    if (demoGo) demoGo.textContent = demoGo.dataset.stop;
    const d = demos[next++ % demos.length];
    const row = document.createElement("div");
    row.className = `row${d.audio ? " audio-row" : ""}`;
    row.innerHTML = rowMarkup(d, false);
    row.querySelector(".t").textContent = d.title;
    row.querySelector(".format-pill").textContent = d.fmt;
    rows.prepend(row);
    if (byUser) say(T.added, d.title);
    while (rows.children.length > 4) rows.lastElementChild.remove();
    updateCounts();
    const s = row.querySelector(".s"), bar = row.querySelector(".bar-p b"), ico = row.querySelector(".ico");
    const total = d.mb, speed = d.speed;
    let done = 0, last = performance.now();
    const step = (t) => {
      if (paused || document.hidden) return;
      const dt = Math.max(0, Math.min(0.1, (t - last) / 1000)); last = t;  // prvi okvir zna doći „prije" sata
      done = Math.min(total, done + speed * dt * (0.8 + Math.random() * 0.4));
      const pct = Math.round((done / total) * 100), left = Math.max(0, Math.round((total - done) / speed));
      bar.style.width = `${pct}%`;
      s.textContent = T.progress.replace("{p}", pct).replace("{v}", num(speed)).replace("{s}", left);
      if (done < total) { progressFrame = requestAnimationFrame(step); return; }
      row.classList.add("done-row");
      row.querySelector(".bar-p").hidden = true;
      s.textContent = T.done.replace("{m}", num(total));
      s.classList.add("done");
      ico.classList.add("ok"); ico.innerHTML = svgFolder;
      if (byUser) say(T.ended, d.title);
      busy = false; resumeProgress = null; progressFrame = 0;
      if (app) app.classList.remove("downloading");
      if (demoGo) demoGo.textContent = demoGo.dataset.download;
      updateCounts();
      scheduleIdle();
    };
    resumeProgress = () => { last = performance.now(); progressFrame = requestAnimationFrame(step); };
    if (calm) done = total;
    if (!paused && !document.hidden) resumeProgress();
  };
  const scheduleIdle = () => {
    clearTimeout(idle);
    if (!calm) idle = setTimeout(() => { if (!document.hidden && !paused) addRow(); scheduleIdle(); }, 6500);
  };
  // Na početku dva već gotova preuzimanja, da prozor izgleda kao pravi program.
  if (rows && demos.length) rows.replaceChildren();
  for (const d of (T.finished || [])) {
    const row = document.createElement("div");
    row.className = `row done-row${d.audio ? " audio-row" : ""}`;
    row.style.animation = "none";
    row.innerHTML = rowMarkup(d, true);
    row.querySelector(".t").textContent = d.title;
    row.querySelector(".format-pill").textContent = d.fmt;
    row.querySelector(".s").textContent = T.done.replace("{m}", num(d.mb));
    row.querySelector(".ico").classList.add("ok");
    rows && rows.append(row);
  }
  updateCounts();
  if (paste) {
    paste.addEventListener("click", () => { clearTimeout(idle); addRow(true); });
    // Demo je u „Kako radi" (od 6.12.2026): prvi red i puls tek kad posjetilac dođe do njega.
    const startDemo = () => {
      setTimeout(() => (calm || !paused) && addRow(), calm ? 0 : 900);
      setTimeout(() => !busy && paste.classList.add("pulse"), 5000);
    };
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([e], o) => { if (e.isIntersecting) { o.disconnect(); startDemo(); } }, { threshold: 0.3 })
        .observe(app || paste);
    } else startDemo();
  }
  if (toggle) {
    toggle.addEventListener("click", () => {
      setPaused(!paused);
      if (paused) tilts.forEach(([, el]) => untilt(el));
      if (paused) { cancelAnimationFrame(progressFrame); clearTimeout(idle); }
      else { if (resumeProgress) resumeProgress(); scheduleIdle(); }
    });
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { cancelAnimationFrame(progressFrame); clearTimeout(idle); }
    else if (!paused) { if (resumeProgress) resumeProgress(); scheduleIdle(); }
  });

  // Dodatak: popup se otvori kad sekcija dođe na ekran (i na klik ikone).
  const browser = $(".browser");
  if (browser) {
    if (canObserve) new IntersectionObserver(([e], o) => {
      if (e.isIntersecting) { setTimeout(() => browser.classList.add("open"), calm ? 0 : 500); o.disconnect(); }
    }, { threshold: 0.5 }).observe(browser);
    else browser.classList.add("open");
    $(".ext", browser).addEventListener("click", () => browser.classList.toggle("open"));
  }

  // „Podijeli": prozor kao u aplikacijama (mreže, kopiranje adrese, „Više…" = dijeljenje sistema).
  $$(".share").forEach((box) => {
    const button = $(".share-btn", box), sheet = $(".share-sheet", box);
    const copy = $("[data-copy]", box), input = $(".sheet-copy input", box), more = $(".sheet-more", box);
    const url = box.dataset.url, title = box.dataset.title;
    if (!sheet || typeof sheet.showModal !== "function") {  // vrlo stari preglednik: bar sistemsko dijeljenje ili adresa
      button.addEventListener("click", () => (navigator.share ? navigator.share({ title, url }).catch(() => {}) : prompt("", url)));
      return;
    }
    button.addEventListener("click", () => sheet.showModal());
    $(".sheet-close", box).addEventListener("click", () => sheet.close());
    // Klik na zamućenu pozadinu (van samog prozora) zatvara; Esc zatvara sam <dialog>.
    sheet.addEventListener("click", (e) => {
      const r = sheet.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) sheet.close();
    });
    if (navigator.share) {
      more.hidden = false;
      more.addEventListener("click", () => navigator.share({ title, url }).catch(() => {}));
    }
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(url);
      } catch (e) {
        input.focus();
        input.select();
        // Ako ni rezervni način ne uspije, adresa ostaje izabrana za ručno kopiranje.
        try { if (!document.execCommand("copy")) return; } catch { return; }
      }
      copy.textContent = `${box.dataset.copied} ✓`;
      copy.classList.add("done");
      setTimeout(() => { copy.textContent = copy.dataset.label; copy.classList.remove("done"); }, 2200);
    });
    input.addEventListener("focus", () => input.select());
  });

  // Vodič „Provjera fajla": „Kopiraj SHA-256" i početak naredbe (ABNP 6.12.2026). „Kopirano ✓" tek kad upis
  // uspije; ako ne uspije ni rezervni način, tekst pored dugmeta ostaje označen za ručno kopiranje (Ctrl+C).
  $$("button[data-copy-text]").forEach((button) => {
    const label = button.textContent;
    let timer;
    button.addEventListener("click", async () => {
      const text = button.dataset.copyText;
      try {
        await navigator.clipboard.writeText(text);
      } catch (e) {
        const area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.append(area);
        area.select();
        let copied = false;
        try { copied = document.execCommand("copy"); } catch { copied = false; }
        area.remove();
        if (!copied) {
          const code = button.parentElement && button.parentElement.querySelector("code");
          if (code) getSelection().selectAllChildren(code);
          return;
        }
      }
      button.textContent = button.dataset.copied;
      button.classList.add("done");
      clearTimeout(timer);
      timer = setTimeout(() => { button.textContent = label; button.classList.remove("done"); }, 2200);
    });
  });

  // Vrh stranice (Ahmed 6.12.2026): pravi snimak programa za izabranu platformu. Kad posjetilac sam promijeni izbor,
  // stari snimak klizne prema strani na koju se ide po redoslijedu dugmadi (Windows, macOS, Android, Linux), a novi uđe
  // s druge strane; bez toga (prvi prikaz, adresa #panel-…, prefers-reduced-motion) snimak se samo zamijeni.
  const shots = $("[data-shots]");
  const shotList = shots ? $$("[data-shot]", shots) : [];
  const shotOrder = shotList.map((s) => s.dataset.shot);
  let shown = shotList.find((s) => !s.hidden), sliding = [];
  const loadShot = (shot) => $$("img", shot).forEach((img) => { img.loading = "eager"; });
  // dir: smjer koji je posjetilac izabrao strelicom (1 desno, -1 lijevo); bez njega smjer daje redoslijed dugmadi.
  const showShot = (name, animate, dir = 0) => {
    const next = shotList.find((s) => s.dataset.shot === name);
    if (!next || next === shown) return;  // npr. klik na karticu uputstva pa #panel-… za istu platformu: klizanje teče dalje
    sliding.forEach((a) => a.cancel());  // brzi klikovi: prethodno klizanje odmah završi
    sliding = [];
    shotList.forEach((s) => { if (s !== shown) s.hidden = true; });
    const prev = shown;
    shown = next;
    loadShot(next);
    next.hidden = false;
    if (!animate || calm || !prev || typeof next.animate !== "function") { if (prev) prev.hidden = true; return; }
    const side = dir || Math.sign(shotOrder.indexOf(name) - shotOrder.indexOf(prev.dataset.shot));
    const shift = Math.round(shots.clientWidth * 0.22) * side;
    const timing = { duration: 280, easing: "cubic-bezier(.2, .7, .2, 1)" };
    const out = prev.animate([{ transform: "none", opacity: 1 }, { transform: `translateX(${-shift}px)`, opacity: 0 }], timing);
    const into = next.animate([{ transform: `translateX(${shift}px)`, opacity: 0 }, { transform: "none", opacity: 1 }], timing);
    sliding = [out, into];
    const done = () => { if (prev !== shown) prev.hidden = true; };
    out.onfinish = done;
    out.oncancel = done;
  };
  // Snimak koji se ne učita (prekid mreže, CDN odmah poslije objave) pokuša se ponovo do 3 puta, svaki put s novom
  // adresom da browser ne vrati isti neuspjeh. Dok slike nema, .waiting skriva žive trake (Ahmed 6.12.2026: snimak
  // Linuxa mu se jednom nije učitao, ostao je opis slike s trakama preko njega).
  $$(".screen img").forEach((img) => {
    const screen = img.closest(".screen");
    let tries = 0;
    const fresh = (url) => `${url.split("?")[0]}?r=${tries}`;
    const retry = () => {
      if (++tries > 3) return;
      setTimeout(() => {
        img.parentElement.querySelectorAll("source").forEach((s) => { s.srcset = fresh(s.srcset); });
        img.src = fresh(img.getAttribute("src"));
      }, 1500 * tries);
    };
    img.addEventListener("load", () => screen.classList.remove("waiting"));
    img.addEventListener("error", retry);
    if (img.complete && img.naturalWidth) return;
    screen.classList.add("waiting");
    if (img.complete && img.currentSrc) retry();  // pao je i prije nego što je skripta krenula
  });
  // Ostali snimci se učitaju tek kad je stranica gotova, da prvi prikaz ne bude teži.
  if (shotList.length) {
    const later = () => setTimeout(() => shotList.forEach(loadShot), 1200);
    if (document.readyState === "complete") later(); else addEventListener("load", later);
  }

  // Bez skripte su sve platforme vidljive; kartice i skrivanje uključujemo tek kad su spremne.
  const tabs = $$(".tabs a");
  const platforms = $$("[data-platform]");
  const downloads = $$("a[data-platform-download]");
  const showFor = (name) => {
    $$("[data-platform-download]").forEach((a) => { a.hidden = a.dataset.platformDownload !== name; });
    $$("[data-platform-requirements]").forEach((s) => { s.hidden = s.dataset.platformRequirements !== name; });
  };
  const choosePlatform = (name, animate = false, dir = 0) => {
    if (!platforms.some((p) => p.dataset.platform === name)) return;
    platforms.forEach((p) => p.setAttribute("aria-pressed", p.dataset.platform === name));
    showFor(name);
    const chosen = downloads.find((a) => a.dataset.platformDownload === name);
    const short = $("[data-download-short]"), help = $("[data-install-help]");
    if (short && chosen) {
      short.href = chosen.href;
      short.setAttribute("aria-label", chosen.textContent.trim());
    }
    if (help) help.href = `#panel-${name}`;
    showShot(name, animate, dir);
    // Android: u „Kako radi" koraci za telefon umjesto koraka i demoa za računar.
    const android = name === "android";
    $$("[data-how]").forEach((s) => { s.hidden = (s.dataset.how === "android") !== android; });
  };
  const select = (tab, animate = false, dir = 0) => {
    tabs.forEach((t) => {
      const on = t === tab;
      t.setAttribute("aria-selected", on);
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    choosePlatform(tab.getAttribute("aria-controls").replace("panel-", ""), animate, dir);
  };
  const tabFor = (name) => tabs.find((t) => t.getAttribute("aria-controls") === `panel-${name}`);
  // Dugmad iznad snimka i tačkice ispod njega (isti data-platform).
  platforms.forEach((p) => p.addEventListener("click", () => {
    const tab = tabFor(p.dataset.platform);
    if (tab) select(tab, true);
  }));
  // Strelice pored snimka i prevlačenje prstom po njemu: sljedeća ili prethodna platforma, ukrug (poslije Linuxa
  // Windows); snimak uvijek klizi u smjeru strelice.
  const step = (dir) => {
    const at = shotOrder.indexOf(shown ? shown.dataset.shot : shotOrder[0]);
    const tab = tabFor(shotOrder[(at + dir + shotOrder.length) % shotOrder.length]);
    if (tab) select(tab, true, dir);
  };
  $$("[data-shot-step]").forEach((b) => b.addEventListener("click", () => step(Number(b.dataset.shotStep))));
  if (shots) {
    let touchX = null;
    shots.addEventListener("pointerdown", (e) => { touchX = e.pointerType === "mouse" ? null : e.clientX; });
    shots.addEventListener("pointerup", (e) => {
      if (touchX === null) return;
      const dx = e.clientX - touchX;
      touchX = null;
      if (Math.abs(dx) > 40) step(dx < 0 ? 1 : -1);  // prst ulijevo = sljedeća, kao listanje
    });
    shots.addEventListener("pointercancel", () => { touchX = null; });
  }
  tabs.forEach((tab, i) => {
    tab.setAttribute("role", "tab");
    tab.addEventListener("click", () => select(tab, true));
    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      const to = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
      select(to, true); to.focus();
    });
  });
  if (tabs.length) { $(".tabs").setAttribute("role", "tablist"); select(tabs[0]); }
  // Dugme „Mac" u vrhu stranice otvara Mac karticu uputstva.
  $$("[data-mac]").forEach((a) => a.addEventListener("click", () => tabs[1] && select(tabs[1])));
  $$("[data-android]").forEach((a) => a.addEventListener("click", () => tabs[2] && select(tabs[2])));
  $$("[data-linux]").forEach((a) => a.addEventListener("click", () => tabs[3] && select(tabs[3])));
  // iPhone i iPad (iPadOS se predstavlja kao Mac s ekranom na dodir): aplikacije za njih nema.
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent || "") ||
    (/Mac/.test(navigator.platform || "") && navigator.maxTouchPoints > 1);
  // Mac posjetilac odmah vidi Mac uputstvo.
  if (/Mac/.test(navigator.platform || navigator.userAgent) && !ios && tabs[1]) select(tabs[1]);
  // Linux računar (ne Android, i on se predstavlja kao Linux) odmah vidi Linux uputstvo.
  if (/Linux/.test(navigator.platform || navigator.userAgent) && !/Android/.test(navigator.userAgent) && tabs[3]) {
    select(tabs[3]);
  }
  // Posjetilac s Android telefona odmah vidi Android uputstvo.
  if (/Android/.test(navigator.userAgent) && tabs[2]) select(tabs[2]);
  const selectHash = () => {
    const tab = tabs.find((t) => t.getAttribute("href") === location.hash);
    if (tab) select(tab);
  };
  selectHash();
  // Na iPhoneu i iPadu poruka i „Pošalji link" (na računar ili Android telefon) umjesto tihe ponude paketa.
  const iosNote = $("[data-ios-note]");
  if (ios && iosNote) {
    iosNote.hidden = false;
    // Glavna akcija je „Pošalji link"; paketi za računar se pokažu tek kad posjetilac sam izabere sistem
    // (Codexov pregled 6.12.2026).
    const cta = $("[data-hero-cta]");
    if (cta) {
      cta.hidden = true;
      platforms.forEach((p) => p.addEventListener("click", () => { cta.hidden = false; }));
    }
    const send = $("[data-send-link]", iosNote), url = location.href.split("#")[0];
    if (send) send.addEventListener("click", () => {
      if (navigator.share) { navigator.share({ title: document.title, url }).catch(() => {}); return; }
      const share = $(".share-btn");
      if (share) share.click(); else prompt("", url);
    });
  }
  const choice = $(".platform-choice");
  if (choice && tabs.length && downloads.length) {
    choice.hidden = false;
    $$("[data-shot-nav]").forEach((n) => { n.hidden = false; });  // strelice i tačkice uz snimak
  }
  // Stalan prostor (Ahmed 6.12.2026): tekst na vrhu dobije visinu svoje najduže varijante (Windows ima dva dugmeta,
  // zahtjevi su različite dužine), pa izbor platforme ne pomjera ništa ispod. Mjeri se ponovo kad se promijeni širina.
  const holds = $$(".hero-copy, .hero-more");
  if (holds.length && choice && !choice.hidden) {
    const reserve = () => {
      const current = platforms.find((p) => p.getAttribute("aria-pressed") === "true");
      holds.forEach((el) => { el.style.minHeight = ""; });
      const tallest = holds.map(() => 0);
      for (const p of platforms) {
        showFor(p.dataset.platform);
        holds.forEach((el, i) => { tallest[i] = Math.max(tallest[i], Math.ceil(el.getBoundingClientRect().height)); });
      }
      if (current) showFor(current.dataset.platform);
      holds.forEach((el, i) => { el.style.minHeight = `${tallest[i]}px`; });
    };
    let frame = 0;
    reserve();
    addEventListener("resize", () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(reserve); }, { passive: true });
    addEventListener("load", reserve);
    if (document.fonts) document.fonts.ready.then(reserve);
  }
  addEventListener("hashchange", selectHash);
  // Platforme u Funkcijama (Ahmed 22.11.2026): pri skrolu se smjenjuju u okviru koji stoji, dugmad biraju odmah.
  const plat = $("[data-platforms]");
  if (plat) {
    const pTabs = $$("[data-platform-tab]", plat), pDevices = $$("[data-device]", plat);
    const pSteps = $$("[data-platform-step]", plat), glow = $(".platform-tab-glow", plat);
    let current = "", quietUntil = 0;
    const moveGlow = () => {
      const tab = pTabs.find((t) => t.dataset.platformTab === current);
      if (tab && glow) { glow.style.width = tab.offsetWidth + "px"; glow.style.transform = `translateX(${tab.offsetLeft}px)`; }
    };
    const show = (name) => {
      if (!name || name === current) return;
      current = name;
      plat.dataset.current = name;
      pTabs.forEach((t) => t.setAttribute("aria-pressed", t.dataset.platformTab === name));
      pDevices.forEach((d) => d.classList.toggle("is-active", d.dataset.device === name));
      pSteps.forEach((s) => s.classList.toggle("is-current", s.dataset.platformStep === name));
      moveGlow();
    };
    show(pTabs[0] && pTabs[0].dataset.platformTab);
    addEventListener("resize", moveGlow, { passive: true });
    pTabs.forEach((tab, i) => {
      tab.addEventListener("click", () => {
        const name = tab.dataset.platformTab, step = pSteps.find((s) => s.dataset.platformStep === name);
        show(name);
        quietUntil = performance.now() + (calm ? 100 : 1100);  // dok klizi do teksta, izbor se ne mijenja usput
        const wide = matchMedia("(min-width: 900px)").matches;
        if (step) step.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: wide ? "center" : "start" });
      });
      tab.addEventListener("keydown", (e) => {
        const move = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!move) return;
        e.preventDefault();
        const next = pTabs[(i + move + pTabs.length) % pTabs.length];
        next.focus();
        next.click();
      });
    });
    if ("IntersectionObserver" in window) {
      const watch = new IntersectionObserver((entries) => {
        if (performance.now() < quietUntil) return;
        for (const e of entries) if (e.isIntersecting) show(e.target.dataset.platformStep);
      }, { rootMargin: "-45% 0px -45% 0px" });
      pSteps.forEach((s) => watch.observe(s));
    }
  }
})();
