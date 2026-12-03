import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import vm from "node:vm";

const source = await readFile(new URL("../../site/assets/site.js", import.meta.url), "utf8");

function page(userAgent = "Windows", hash = "", touch = 0) {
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
  const choice = node(), short = node(), help = node(), events = {};
  const send = node(), shared = [];
  const phone = Object.assign(node(), { hidden: true }), demo = [node(), node(), node()];
  const how = [node({ how: "desktop" }), node({ how: "android" })];
  how[1].hidden = true;
  const iosNote = Object.assign(node(), { hidden: true, querySelector: (selector) => selector === "[data-send-link]" ? send : null });
  const store = node({ platformDownload: "win" });
  const singles = { header: node(), ".tabs": node(), ".platform-choice": choice,
    "[data-download-short]": short, "[data-install-help]": help, "[data-ios-note]": iosNote };
  const groups = { ".tabs a": tabs, "[data-platform]": choices, "a[data-platform-download]": links,
    "[data-platform-download]": [...links, store], "[data-platform-requirements]": requirements,
    "[data-android-stage]": [phone], ".stage .app, .stage .anim-toggle, .stage .stage-note": demo, "[data-how]": how };
  const location = { hash, href: `https://example.org/sajt/${hash}` };
  vm.runInNewContext(source, {
    document: { documentElement: node(), addEventListener() {},
      querySelector: (selector) => singles[selector] || null,
      querySelectorAll: (selector) => groups[selector] || [], getElementById: (id) => panels[id] },
    window: {}, location, scrollY: 0,
    navigator: { userAgent, platform: userAgent, maxTouchPoints: touch, share: async (data) => { shared.push(data); } },
    matchMedia: () => ({ matches: true }),
    addEventListener: (event, callback) => { events[event] = callback; }, setTimeout() {}, clearTimeout() {},
  });
  return { choices, links, store, requirements, tabs, panels, choice, short, help, location, events, iosNote, send, shared,
    phone, demo, how };
}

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
  }
  for (const ua of ["MacIntel", "Windows", "Linux Android"]) assert.equal(page(ua).iosNote.hidden, true);
  selected(page("MacIntel"), "mac");
});

test("Android pokaže telefon i korake za telefon, a ostale platforme demo za računar", () => {
  const p = page("Linux Android");
  assert.equal(p.phone.hidden, false);
  assert.ok(p.demo.every((d) => d.hidden));
  assert.deepEqual(p.how.map((h) => h.hidden), [true, false]);
  p.choices[0].handlers.click();  // ručno Windows: nazad na demo za računar
  assert.equal(p.phone.hidden, true);
  assert.ok(p.demo.every((d) => !d.hidden));
  assert.deepEqual(p.how.map((h) => h.hidden), [false, true]);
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
