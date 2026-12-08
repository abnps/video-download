import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import vm from "node:vm";

const source = await readFile(new URL("../../site/assets/site.js", import.meta.url), "utf8");

function page(userAgent = "Windows", hash = "", touch = 0, { reduce = true, images = [] } = {}) {
  const node = (dataset = {}, attributes = {}) => ({
    dataset, attributes, hidden: false, handlers: {}, textContent: "Download", href: "",
    classList: { add() {}, remove() {}, toggle() {} },
    setAttribute(key, value) { this.attributes[key] = String(value); },
    getAttribute(key) { return this.attributes[key]; },
    addEventListener(key, handler) { this.handlers[key] = handler; },
    focus() { this.focused = true; },
  });
  const names = ["win", "mac", "android", "linux"];
  const choices = names.map((platform) => node({ platform }));
  const links = names.map((platformDownload) => Object.assign(node({ platformDownload }), {
    href: `https://example.org/${platformDownload}`, textContent: `Download ${platformDownload}`,
  }));
  const requirements = names.map((platformRequirements) => node({ platformRequirements }));
  const tabs = names.map((name) => node({}, { href: `#panel-${name}`, "aria-controls": `panel-${name}` }));
  const panels = Object.fromEntries(names.map((name) => [`panel-${name}`, node()]));
  const choice = node(), short = node(), help = node(), events = {}, timers = [];
  const send = node(), shared = [];
  // Vrh stranice: četiri snimka istim redom kao dugmad; bilježi se svako klizanje (WAAPI).
  const shots = names.map((shot, i) => Object.assign(node({ shot }), {
    hidden: i > 0, animations: [], querySelectorAll: () => [],
    animate(keyframes, timing) {
      const a = { keyframes, timing, cancel() { if (this.oncancel) this.oncancel(); },
        finish() { if (this.onfinish) this.onfinish(); } };
      this.animations.push(a);
      return a;
    },
  }));
  const vars = {};
  const shotBox = Object.assign(node(), { clientWidth: 500, querySelectorAll: (selector) => (selector === "[data-shot]" ? shots : []),
    style: { setProperty(key, value) { vars[key] = value; }, removeProperty(key) { delete vars[key]; } } });
  // Strelice lijevo i desno od snimka (skrivene dok skripta ne krene).
  const arrows = [-1, 1].map((shotStep) => Object.assign(node({ shotStep: String(shotStep) }), { hidden: true }));
  // Desna kolona vrha (400×500 od tačke 100,0): ovdje miš naginje snimak.
  const heroShots = Object.assign(node(), { getBoundingClientRect: () => ({ left: 100, top: 0, width: 400, height: 500 }) });
  // Lijevi dio vrha: s dva dugmeta (Store i .exe, samo Windows) viši je nego s jednim.
  const store = node({ platformDownload: "win" });
  const copy = { style: {}, getBoundingClientRect: () => ({ height: store.hidden ? 400 : 464.4 }) };
  const more = { style: {}, getBoundingClientRect: () => ({ height: requirements[0].hidden ? 180 : 199.6 }) };
  const how = [node({ how: "desktop" }), node({ how: "android" }), node({ how: "desktop" })];  // koraci, Android, demo
  how[1].hidden = true;
  const iosNote = Object.assign(node(), { hidden: true, querySelector: (selector) => selector === "[data-send-link]" ? send : null });
  const cta = node();
  const singles = { header: node(), ".tabs": node(), ".platform-choice": choice, "[data-shots]": shotBox, ".hero-shots": heroShots,
    "[data-download-short]": short, "[data-install-help]": help, "[data-ios-note]": iosNote, "[data-hero-cta]": cta };
  const groups = { ".tabs a": tabs, "[data-platform]": choices, "a[data-platform-download]": links,
    "[data-platform-download]": [...links, store], "[data-platform-requirements]": requirements,
    "[data-how]": how, ".hero-copy, .hero-more": [copy, more], "[data-shot-step]": arrows, "[data-shot-nav]": arrows,
    ".screen img": images };
  const location = { hash, href: `https://example.org/sajt/${hash}` };
  vm.runInNewContext(source, {
    document: { documentElement: node(), addEventListener() {},
      querySelector: (selector) => singles[selector] || null,
      querySelectorAll: (selector) => groups[selector] || [], getElementById: (id) => panels[id] },
    window: {}, location, scrollY: 0,
    navigator: { userAgent, platform: userAgent, maxTouchPoints: touch, share: async (data) => { shared.push(data); } },
    matchMedia: (query) => ({ matches: query.includes("reduce") ? reduce : true }),
    addEventListener: (event, callback) => { events[event] = callback; }, setTimeout: (fn, ms) => { timers.push({ fn, ms }); },
    clearTimeout() {},
  });
  return { choices, links, store, requirements, tabs, panels, choice, short, help, location, events, iosNote, send, shared,
    shots, how, copy, more, heroShots, vars, arrows, shotBox, timers, cta };
}

// Snimak u okviru: <div class="screen"><picture><source srcset> <img></picture> … žive trake</div>.
function shotImage({ complete = false, naturalWidth = 0, currentSrc = "" } = {}) {
  const classes = new Set();
  const screen = { classes, classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) } };
  const source = { srcset: "assets/platform-linux-dark-en.webp" };
  const img = { complete, naturalWidth, currentSrc, src: "", handlers: {},
    getAttribute: (key) => (key === "src" ? "assets/platform-linux-light-en.webp" : undefined),
    addEventListener(key, handler) { this.handlers[key] = handler; },
    closest: (selector) => (selector === ".screen" ? screen : null),
    parentElement: { querySelectorAll: (selector) => (selector === "source" ? [source] : []) } };
  return { img, screen, source };
}

const visible = (p) => p.shots.filter((s) => !s.hidden).map((s) => s.dataset.shot);
const moves = (a) => Array.from(a.keyframes, (k) => k.transform);  // niz iz ovog konteksta, ne iz vm-a

function selected(p, name) {
  assert.equal(p.choice.hidden, false);
  assert.equal(p.links.find((a) => !a.hidden).dataset.platformDownload, name);
  assert.equal(p.links.filter((a) => !a.hidden).length, 1);
  assert.equal(p.requirements.find((a) => !a.hidden).dataset.platformRequirements, name);
  assert.equal(p.choices.find((a) => a.attributes["aria-pressed"] === "true").dataset.platform, name);
  assert.equal(p.short.href, `https://example.org/${name}`);
  assert.equal(p.short.attributes["aria-label"], `Download ${name}`);
  assert.equal(p.help.href, `#panel-${name}`);
  assert.equal(p.panels[`panel-${name}`].hidden, false);
  assert.equal(p.store.hidden, name !== "win");
}

test("glavno i malo dugme nude paket za posjetiočev sistem", () => {
  for (const [ua, name] of [["Windows", "win"], ["MacIntel", "mac"], ["Linux Android", "android"], ["Linux x86_64", "linux"]]) {
    selected(page(ua), name);
  }
});

test("iPhone i iPad dobiju poruku i „Pošalji link\", a Mac i Windows ne", async () => {
  for (const [ua, touch] of [["iPhone", 5], ["MacIntel", 5]]) {  // iPadOS se predstavlja kao Mac s dodirom
    const p = page(ua, "", touch);
    assert.equal(p.iosNote.hidden, false);
    assert.notEqual(p.choices.find((a) => a.attributes["aria-pressed"] === "true").dataset.platform, "mac");
    await p.send.handlers.click();
    assert.equal(p.shared[0].url, "https://example.org/sajt/");
    assert.equal(p.cta.hidden, true);  // glavna akcija je „Pošalji link"
    p.choices[0].handlers.click();  // ručni izbor sistema pokaže dugmad
    assert.equal(p.cta.hidden, false);
  }
  for (const ua of ["MacIntel", "Windows", "Linux Android"]) {
    const q = page(ua);
    assert.equal(q.iosNote.hidden, true);
    assert.equal(q.cta.hidden, false);
  }
  selected(page("MacIntel"), "mac");
});

test("na vrhu je snimak izabrane platforme; Android ima korake za telefon, ostali korake i demo za računar", () => {
  const p = page("Linux Android");
  assert.deepEqual(visible(p), ["android"]);
  assert.deepEqual(p.how.map((h) => h.hidden), [true, false, true]);
  p.choices[0].handlers.click();  // ručno Windows: snimak Windowsa, koraci i demo za računar
  assert.deepEqual(visible(p), ["win"]);
  assert.deepEqual(p.how.map((h) => h.hidden), [false, true, false]);
  for (const [ua, name] of [["MacIntel", "mac"], ["Linux x86_64", "linux"], ["Windows", "win"]]) {
    assert.deepEqual(visible(page(ua)), [name]);
  }
});

test("ručni izbor klizi po redoslijedu dugmadi: udesno stari ide lijevo, ulijevo obrnuto", () => {
  const p = page("Windows", "", 0, { reduce: false });
  const [win, mac, android, linux] = p.shots;
  assert.ok(p.shots.every((s) => !s.animations.length));  // prvi prikaz bez animacije
  p.choices[1].handlers.click();  // Windows → macOS (udesno)
  assert.deepEqual(moves(win.animations[0]), ["none", "translateX(-110px)"]);
  assert.deepEqual(moves(mac.animations[0]), ["translateX(110px)", "none"]);
  assert.ok(win.animations[0].timing.duration >= 250 && win.animations[0].timing.duration <= 300);
  assert.deepEqual(visible(p), ["win", "mac"]);  // za vrijeme klizanja oba
  win.animations[0].finish();
  assert.deepEqual(visible(p), ["mac"]);
  p.choices[3].handlers.click();  // macOS → Linux (udesno, preko Androida)
  assert.deepEqual(moves(mac.animations[1]), ["none", "translateX(-110px)"]);
  mac.animations[1].finish();
  p.choices[2].handlers.click();  // Linux → Android (ulijevo)
  assert.deepEqual(moves(linux.animations.at(-1)), ["none", "translateX(110px)"]);
  assert.deepEqual(moves(android.animations[0]), ["translateX(-110px)", "none"]);
  linux.animations.at(-1).finish();
  assert.deepEqual(visible(p), ["android"]);
});

test("strelice idu ukrug i snimak klizi u smjeru strelice; izbor prati i dugmad za preuzimanje", () => {
  const p = page("Windows", "", 0, { reduce: false });
  const [left, right] = p.arrows;
  assert.ok(p.arrows.every((a) => !a.hidden));  // skripta ih pokaže
  const [win, mac, , linux] = p.shots;
  left.handlers.click();  // Windows ← : ukrug na Linux, a stari snimak ide udesno (kao da se lista nazad)
  selected(p, "linux");
  assert.deepEqual(moves(win.animations[0]), ["none", "translateX(110px)"]);
  assert.deepEqual(moves(linux.animations[0]), ["translateX(-110px)", "none"]);
  linux.animations[0].finish();
  right.handlers.click();  // Linux → : ukrug na Windows, stari ide ulijevo iako je Windows prvi po redu
  selected(p, "win");
  assert.deepEqual(moves(linux.animations[1]), ["none", "translateX(-110px)"]);
  linux.animations[1].finish();
  right.handlers.click();
  selected(p, "mac");
  assert.deepEqual(moves(mac.animations[0]), ["translateX(110px)", "none"]);
});

test("prevlačenje prstom po snimku lista platforme, a mišem ne", () => {
  const p = page("Windows", "", 0, { reduce: false });
  p.shotBox.handlers.pointerdown({ pointerType: "touch", clientX: 300 });
  p.shotBox.handlers.pointerup({ clientX: 220 });  // prst ulijevo: sljedeća
  selected(p, "mac");
  p.shotBox.handlers.pointerdown({ pointerType: "touch", clientX: 200 });
  p.shotBox.handlers.pointerup({ clientX: 290 });  // udesno: nazad
  selected(p, "win");
  p.shotBox.handlers.pointerdown({ pointerType: "touch", clientX: 200 });
  p.shotBox.handlers.pointerup({ clientX: 225 });  // premalo: ništa
  selected(p, "win");
  p.shotBox.handlers.pointerdown({ pointerType: "mouse", clientX: 300 });
  p.shotBox.handlers.pointerup({ clientX: 100 });
  selected(p, "win");
});

test("brzi klikovi prekinu prethodno klizanje, a ostaje samo posljednji izbor", () => {
  const p = page("Windows", "", 0, { reduce: false });
  p.choices[1].handlers.click();
  p.choices[2].handlers.click();  // dok macOS još ulazi
  assert.deepEqual(visible(p), ["mac", "android"]);
  p.choices[3].handlers.click();
  assert.deepEqual(visible(p), ["android", "linux"]);
  p.shots[2].animations.at(-1).finish();
  assert.deepEqual(visible(p), ["linux"]);
});

test("uz smanjeno kretanje i pri otvaranju adrese #panel-… snimak se samo zamijeni", () => {
  const calm = page("Windows");  // reduce: true
  calm.choices[2].handlers.click();
  assert.deepEqual(visible(calm), ["android"]);
  assert.ok(calm.shots.every((s) => !s.animations.length));
  const linked = page("Windows", "#panel-linux", 0, { reduce: false });
  assert.deepEqual(visible(linked), ["linux"]);
  assert.ok(linked.shots.every((s) => !s.animations.length));
});

test("lijevi dio vrha drži visinu najduže varijante, pa izbor ne pomjera stranicu", () => {
  const p = page("MacIntel");
  assert.equal(p.copy.style.minHeight, "465px");  // Windows sa dva dugmeta, iako je izabran macOS
  assert.equal(p.more.style.minHeight, "200px");
  selected(p, "mac");  // mjerenje ne mijenja izbor
});

test("ručni izbor platforme usklađuje paket i upute bez skrola", () => {
  const p = page("Android");
  p.choices[1].handlers.click();
  selected(p, "mac");
  assert.equal(p.location.hash, "");
  p.tabs[0].handlers.click();
  selected(p, "win");
  let prevented = false;
  p.tabs[0].handlers.keydown({ key: "ArrowRight", preventDefault() { prevented = true; } });
  selected(p, "mac");
  assert.equal(prevented, true);
  assert.equal(p.tabs[1].focused, true);
});

test("direktan link na Android upute ima prednost nad automatskim izborom", () => {
  const p = page("Windows", "#panel-android");
  selected(p, "android");
  p.location.hash = "#panel-mac";
  p.events.hashchange();
  selected(p, "mac");
});

test("snimak na vrhu se naginje prema mišu, a kad miš ode vraća se; uz smanjen pokret ne prati miša", () => {
  const p = page("Windows", "", 0, { reduce: false });
  p.heroShots.handlers.pointermove({ clientX: 500, clientY: 0 });  // gornji desni ugao kolone
  assert.deepEqual({ ...p.vars }, { "--ry": "6deg", "--rx": "5deg" });
  p.heroShots.handlers.pointermove({ clientX: 100, clientY: 500 });  // donji lijevi
  assert.deepEqual({ ...p.vars }, { "--ry": "-6deg", "--rx": "-5deg" });
  p.heroShots.handlers.pointerleave();
  assert.deepEqual({ ...p.vars }, {});
  assert.equal(page("Windows").heroShots.handlers.pointermove, undefined);  // reduce: true
});

test("snimak koji se ne učita: do 3 nova pokušaja s novom adresom; trake čekaju dok slika ne stigne", () => {
  const loaded = shotImage({ complete: true, naturalWidth: 1720, currentSrc: "https://example.org/a.webp" });
  const pending = shotImage();  // lijeno učitavanje, još nije krenulo
  const failed = shotImage({ complete: true, currentSrc: "https://example.org/assets/platform-linux-dark-en.webp" });
  const p = page("Windows", "", 0, { images: [loaded, pending, failed].map((x) => x.img) });
  assert.equal(loaded.screen.classes.has("waiting"), false);
  assert.equal(pending.screen.classes.has("waiting"), true);
  assert.equal(failed.screen.classes.has("waiting"), true);
  const retries = () => p.timers.filter((t) => [1500, 3000, 4500].includes(t.ms));
  assert.equal(retries().length, 1);  // pao prije skripte: novi pokušaj odmah zakazan
  retries()[0].fn();
  assert.equal(failed.source.srcset, "assets/platform-linux-dark-en.webp?r=1");
  assert.equal(failed.img.src, "assets/platform-linux-light-en.webp?r=1");
  p.timers.length = 0;
  for (const [n, ms] of [[1, 1500], [2, 3000], [3, 4500]]) {
    pending.img.handlers.error();
    assert.deepEqual(p.timers.map((t) => t.ms), [ms]);
    p.timers.pop().fn();
    assert.equal(pending.source.srcset, `assets/platform-linux-dark-en.webp?r=${n}`);
    assert.equal(pending.img.src, `assets/platform-linux-light-en.webp?r=${n}`);
    assert.equal(pending.screen.classes.has("waiting"), true);
  }
  pending.img.handlers.error();
  assert.equal(p.timers.length, 0);  // poslije trećeg ponovnog pokušaja odustaje
  pending.img.handlers.load();
  assert.equal(pending.screen.classes.has("waiting"), false);
});
