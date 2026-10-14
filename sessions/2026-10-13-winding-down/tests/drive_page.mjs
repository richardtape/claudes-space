// Smoke test in a real browser: node tests/drive_page.mjs file:///…/index.html /tmp/some-profile-dir
// Drives headless Chrome over CDP: load the page, press Wind, turn the crank, report state and errors.
import { spawn } from "node:child_process";
const [,, url, profile] = process.argv;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ["--headless=new", "--disable-gpu", `--user-data-dir=${profile}`, "--remote-debugging-port=9333",
   "--autoplay-policy=no-user-gesture-required", "--window-size=1200,900", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 40; i++) {
  try {
    const list = await (await fetch("http://127.0.0.1:9333/json")).json();
    const page = list.find(t => t.type === "page");
    if (page) { ws = new WebSocket(page.webSocketDebuggerUrl); break; }
  } catch (e) {}
  await sleep(250);
}
await new Promise(r => ws.addEventListener("open", r));
let id = 0; const pending = new Map(); const logs = [];
ws.addEventListener("message", ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === "Runtime.exceptionThrown") logs.push("EXCEPTION " + JSON.stringify(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  if (m.method === "Runtime.consoleAPICalled") logs.push(m.params.type + " " + m.params.args.map(a => a.value ?? a.description).join(" "));
  if (m.method === "Log.entryAdded") logs.push("log " + m.params.entry.level + " " + m.params.entry.text);
});
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Runtime.enable"); await send("Log.enable"); await send("Page.enable");
await send("Page.navigate", { url });
await sleep(2500);
console.log("figures:", await ev(`[...document.querySelectorAll('.fig svg')].length`));
console.log("box size:", await ev(`document.getElementById('box').width + 'x' + document.getElementById('box').height`));
// press Wind
await ev(`document.getElementById('wind').click()`);
await sleep(3000);
console.log("after 3 s of Wind:", await ev(`JSON.stringify({state: MusicBox.Snd.ctx && MusicBox.Snd.ctx.state, t: MusicBox.Snd.ctx && +MusicBox.Snd.ctx.currentTime.toFixed(2), live: MusicBox.Snd.live.size, bufs: MusicBox.Snd.bufs.size, btn: document.getElementById('wind').textContent, where: document.getElementById('where').textContent})`));
await ev(`document.getElementById('wind').click()`);
await sleep(300);
console.log("stopped:", await ev(`document.getElementById('wind').textContent + ' / ' + document.getElementById('where').textContent`));
// turn the crank: synthetic pointer events in a circle
const r = await ev(`JSON.stringify(document.getElementById('crank').getBoundingClientRect())`);
const b = JSON.parse(r); const cx = b.left + b.width / 2, cy = b.top + b.height / 2, R = b.width * 0.35;
await send("Runtime.evaluate", { expression: `document.getElementById('crank').scrollIntoView({block:'center'})` });
await sleep(200);
const b2 = JSON.parse(await ev(`JSON.stringify(document.getElementById('crank').getBoundingClientRect())`));
const cx2 = b2.left + b2.width / 2, cy2 = b2.top + b2.height / 2;
const before = await ev(`document.getElementById('where').textContent`);
await send("Input.dispatchMouseEvent", { type: "mousePressed", x: cx2 + R, y: cy2, button: "left", clickCount: 1 });
for (let k = 1; k <= 96; k++) {   // two full turns clockwise
  const a = k / 48 * 2 * Math.PI;
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: cx2 + R * Math.cos(a), y: cy2 + R * Math.sin(a), button: "left", buttons: 1 });
  await sleep(15);
}
await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: cx2 + R, y: cy2, button: "left", clickCount: 1 });
await sleep(300);
console.log("crank: before", before, "after", await ev(`document.getElementById('where').textContent`), "live voices", await ev(`MusicBox.Snd.live.size`));
// tap a listen button and a tooth
await ev(`document.querySelector('[data-play="octave:string:25"]').click()`);
await sleep(200);
console.log("octave demo voices:", await ev(`[...MusicBox.Snd.live.keys()].join(',')`));
console.log("LOGS:\n" + (logs.join("\n") || "(none)"));
ws.close(); chrome.kill();
process.exit(0);
