"""Two simulated coding agents side by side. The animation is scripted; the
branches and the schema changes they show are real."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.ta .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
.ta .col { display:flex; flex-direction:column; gap:10px; min-width:0; }
.ta .brief { border:1px solid var(--line); border-radius:10px; padding:14px 18px; }
.ta .brief .top { display:flex; align-items:center; gap:10px; }
.ta .brief .tag { font-family:var(--mono); font-size:12.5px; color:var(--blue); }
.ta .brief .ttl { font-weight:500; font-size:16px; }
.ta .brief p { margin:6px 0 0; font-size:14.5px; color:var(--txt2); line-height:1.55; }
.ta .brief .chg { margin-top:8px; font-family:var(--mono); font-size:13px; color:var(--txt); }
.ta .term { background:#0B0B0C; border-radius:10px; height:540px; display:flex; flex-direction:column; position:relative;
  overflow:hidden; box-shadow:inset 0 0 70px rgba(0,0,0,.7); }
.ta .term::after { content:""; position:absolute; inset:0; pointer-events:none;
  background:repeating-linear-gradient(to bottom, rgba(255,255,255,.028) 0 1px, transparent 1px 3px); }
.ta .th { padding:10px 16px; font-family:var(--mono); font-size:13px; color:#6E6E73; border-bottom:1px solid rgba(255,255,255,.06);
  display:flex; justify-content:space-between; gap:8px; }
.ta .tb { flex:1; overflow-y:auto; padding:16px 18px; font-family:var(--mono); font-size:13.5px; line-height:1.75; color:#D9D6CF;
  text-shadow:0 0 6px rgba(255,255,255,.07); }
.ta .ln { white-space:pre-wrap; word-break:break-word; min-height:1.75em; }
.ta .sys { color:#76767B; }
.ta .prompt { color:#EDEAE3; padding-left:2ch; text-indent:-2ch; }
.ta .think { color:#8E8E93; font-style:italic; padding-left:2ch; }
.ta .spinl { color:#8E8E93; } .ta .spinl .g { color:#FF6B57; font-style:normal; display:inline-block; width:2ch; }
.ta .hd { color:#FF5F4A; margin-top:8px; }
.ta .step { display:flex; gap:1ch; padding-left:2ch; white-space:nowrap; }
.ta .step .bul, .ta .step .st { flex-shrink:0; } .ta .step .bul { color:#3FD1A1; } .ta .step .lbl { overflow:hidden; text-overflow:ellipsis; min-width:0; }
.ta .step .lead { flex:1 0 3ch; overflow:hidden; color:#45454A; }
.ta .step .lead::after { content:" ................................................................................................................................................"; }
.ta .step .st { color:#3FD1A1; } .ta .step .st.prog { opacity:.75; animation:ta-p 1.6s ease-in-out infinite; }
.ta .step .st.fail { color:#FF5F4A; }
@keyframes ta-p { 50% { opacity:.4; } }
.ta .out { color:#76767B; padding-left:4ch; }
.ta .sqlb { margin:6px 0 4px 2ch; border-left:2px solid #F2B84B; background:rgba(242,184,75,.06); border-radius:0 4px 4px 0;
  padding:8px 12px; position:relative; color:#F3D9A4; text-shadow:0 0 6px rgba(242,184,75,.12); }
.ta .sqlb .fl { color:#8E8E93; font-size:12.5px; margin-bottom:4px; }
.ta .sqlb pre { margin:0; font:inherit; white-space:pre; overflow-x:auto; padding-bottom:2px; }
.ta .sqlb .kw { color:#FFB454; } .ta .sqlb .fn { color:#E6C07B; } .ta .sqlb .str, .ta .sqlb .num { color:#9EE6C5; }
.ta .sqlb .op { color:#D9B97A; } .ta .sqlb .cmt { color:#7A7A7F; font-style:italic; } .ta .sqlb .param { color:#9EE6C5; }
.ta .copy { position:absolute; top:6px; right:6px; z-index:2; background:transparent; border:1px solid rgba(242,184,75,.35);
  color:#F2B84B; font-family:var(--mono); font-size:12px; border-radius:4px; padding:2px 9px; cursor:pointer; }
.ta .copy:hover { background:rgba(242,184,75,.12); }
.ta .tb, .ta .sqlb pre { scrollbar-width:thin; scrollbar-color:#3A3A3F transparent; }
.ta .okl { color:#3FD1A1; } .ta .errl { color:#FF5F4A; }
.ta .cur { display:inline-block; width:8px; height:16px; background:#EDEAE3; animation:ta-b 1s steps(1) infinite;
  vertical-align:text-bottom; margin-left:1px; }
@keyframes ta-b { 50% { opacity:0; } }
.ta .tf { padding:10px 16px; border-top:1px solid rgba(255,255,255,.06); font-family:var(--mono); font-size:13px; color:#76767B;
  min-height:40px; position:relative; z-index:1; }
.ta .tf b { color:#D9D6CF; } .ta .tf a { color:#FF9F5A; }
@media(max-width:800px){ .ta .grid{grid-template-columns:1fr;} }`;
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const rnd = (a, b) => a + Math.random() * (b - a);
const SPIN = ['·', '✢', '✳', '✶', '✻', '✽', '✻', '✶', '✳', '✢'];
function render({ model, el }) {
  const root = setup(el, 'ta'); const call = rpc(model);
  const agents = model.get('agents');
  let fast = false;
  const wait = (ms) => fast ? Promise.resolve() : sleep(ms);
  root.innerHTML = `<div class="card">${top('', `<button class="btn ghost skip" style="display:none">Skip animation</button>
    <button class="btn run">${ICONS.play}Run both agents</button>`)}<div class="grid"></div></div>`;
  const grid = root.querySelector('.grid'), btn = root.querySelector('.run'), skip = root.querySelector('.skip');
  skip.onclick = () => { fast = true; skip.style.display = 'none'; };
  const terms = agents.map(a => {
    const col = h('div', { className: 'col' }, `<div class="brief"><div class="top"><span class="tag">${esc(a.tag)}</span>
      <span class="ttl">${esc(a.title)}</span></div><p>${esc(a.brief)}</p><div class="chg">${esc(a.changes)}</div></div>
      <div class="term"><div class="th"><span>${esc(a.git_branch)}</span><span>lakebase: ${esc(a.branch)}</span></div>
      <div class="tb"></div><div class="tf">idle</div></div>`);
    grid.appendChild(col); return { a, body: col.querySelector('.tb'), foot: col.querySelector('.tf') };
  });

  // ── terminal primitives ────────────────────────────────────────────────
  function follow(body, fn) {  // keep scrolled to the bottom unless the reader scrolled up
    const stick = body.scrollHeight - body.scrollTop - body.clientHeight < 40;
    fn(); if (stick) body.scrollTop = body.scrollHeight;
  }
  function line(body, cls, html) {
    const d = h('div', { className: 'ln ' + (cls || '') }, html == null ? '' : html);
    follow(body, () => body.appendChild(d)); return d;
  }
  async function typeHuman(body, cls, prefix, text) {   // a person typing: uneven, pauses on punctuation
    const d = line(body, cls, esc(prefix)); const span = h('span'); const cur = h('span', { className: 'cur' });
    d.append(span, cur);
    for (const ch of text) {
      span.textContent += ch; follow(body, () => {});
      let ms = rnd(22, 70);
      if (ch === ' ') ms += rnd(0, 60);
      if (',.:;?'.includes(ch)) ms += rnd(120, 300);
      if (Math.random() < 0.025) ms += rnd(250, 600);  // hesitation
      await wait(ms);
    }
    await wait(rnd(300, 700)); cur.remove();
  }
  async function stream(body, cls, text) {             // model output: bursts of a few words
    const d = line(body, cls); const parts = text.split(/(\s+)/);
    for (let i = 0; i < parts.length;) {
      const n = 1 + Math.floor(Math.random() * 4);
      d.textContent += parts.slice(i, i + n).join(''); i += n; follow(body, () => {});
      const last = parts[Math.min(i, parts.length) - 1] || '';
      await wait(/[.,:;]$/.test(last) ? rnd(90, 260) : rnd(25, 85));
    }
  }
  async function thinking(body, verb, range) {
    const d = line(body, 'spinl'); const g = h('span', { className: 'g' }); const lab = h('span');
    d.append(g, lab);
    const t0 = Date.now(); let f = 0;
    const tick = () => { g.textContent = SPIN[f++ % SPIN.length]; lab.textContent = `${verb}… ${Math.floor((Date.now() - t0) / 1000)}s`; };
    tick(); const iv = setInterval(tick, 110);
    await wait(rnd(range[0], range[1])); clearInterval(iv);
    const s = Math.max(1, Math.round((Date.now() - t0) / 1000));
    g.textContent = '✻'; lab.textContent = fast ? 'Thought' : `Thought for ${s}s`;
  }
  function stepLine(body, label) {
    const d = line(body, 'step', `<span class="bul">•</span><span class="lbl">${esc(label)}</span><span class="lead"></span>
      <span class="st prog">In progress</span>`);
    return d.querySelector('.st');
  }
  async function sqlBlock(body, file, text) {
    const box = h('div', { className: 'sqlb code' }, `<div class="fl">${esc(file)}</div><pre></pre>`);
    const pre = box.querySelector('pre'); follow(body, () => body.appendChild(box));
    for (const l of text.split('\n')) {  // written by the agent: fast, a little uneven
      pre.innerHTML += highlightSql(l) + '\n'; follow(body, () => {});
      await wait(l.trim() ? rnd(35, 120) : rnd(120, 260));
    }
    const c = h('button', { className: 'copy', textContent: 'copy' });
    c.onclick = async () => {
      try { await navigator.clipboard.writeText(text); }
      catch (e) { const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
                  document.execCommand('copy'); ta.remove(); }
      c.textContent = 'copied'; setTimeout(() => c.textContent = 'copy', 1500);
    };
    box.appendChild(c);
  }

  // ── one agent ───────────────────────────────────────────────────────────
  async function play(t, real, delay) {
    t.body.innerHTML = ''; t.foot.textContent = 'working...';
    await wait(delay);
    for (const s of t.a.script) {
      if (s.t === 'sys') { line(t.body, 'sys', esc(s.text)); await wait(rnd(60, 180)); }
      else if (s.t === 'gap') line(t.body, '', '');
      else if (s.t === 'prompt') { await wait(rnd(500, 900)); await typeHuman(t.body, 'prompt', '> ', s.text); }
      else if (s.t === 'think') { await thinking(t.body, s.verb, s.ms); await stream(t.body, 'think', s.text); await wait(rnd(200, 500)); }
      else if (s.t === 'head') { await wait(rnd(150, 400)); line(t.body, 'hd', esc(s.text)); await wait(rnd(200, 450)); }
      else if (s.t === 'sql') await sqlBlock(t.body, s.file, s.text);
      else if (s.t === 'ok') { await wait(rnd(150, 350)); line(t.body, 'okl', esc(s.text)); }
      else if (s.t === 'step') {
        const st = stepLine(t.body, s.label);
        let detail = s.out || [];
        if (s.real) {
          const r = await real;
          if (r.error) { st.className = 'st fail'; st.textContent = 'FAILED'; line(t.body, 'errl', esc('  error: ' + r.error));
                         t.foot.textContent = 'failed: click Run again'; return; }
          detail = detail.map(x => x.replace('{seconds}', r.seconds));
        } else await wait(rnd(s.ms[0], s.ms[1]));
        st.className = 'st'; st.textContent = 'OK';
        for (const o of detail) { await wait(rnd(70, 200)); line(t.body, 'out', esc('⎿ ' + o)); }
        await wait(rnd(120, 380));
      }
    }
    const r = await real;
    t.foot.innerHTML = `branch <b>${esc(t.a.branch)}</b> ready &middot; <a href="${r.url}" target="_blank">open it in the Lakebase UI &rarr;</a>`;
  }
  btn.onclick = async () => {
    btn.disabled = true; fast = false; skip.style.display = '';
    const t0 = Date.now();
    const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error('no response after 5 min: re-run this cell and click again')), 300000));
    const real = Promise.race([call('run', {}), timeout]);
    const tick = setInterval(() => terms.forEach(t => { if (t.foot.textContent.startsWith('working')) t.foot.textContent = `working... ${Math.round((Date.now() - t0) / 1000)}s`; }), 1000);
    real.catch(() => {}).finally(() => clearInterval(tick));
    const per = terms.map(t => real.then(r => r[t.a.branch]).catch(e => ({ error: e.message })));
    await Promise.all(terms.map((t, i) => play(t, per[i], i === 0 ? rnd(100, 400) : rnd(900, 1800))));
    skip.style.display = 'none'; btn.disabled = false; btn.innerHTML = `${ICONS.play}Run again`;
  };
}
export default { render };
"""


STORIES = {
    "agent-restock": {
        "tag": "AGENT A",
        "brief": "Flags products that are running low and tracks restock orders until the delivery arrives.",
        "changes": "+ column inventory.reorder_point  + table restock_orders (FK to products)  + grant to shop_app",
        "ask": "OPS-212: we keep running out of best sellers. Flag products that are running low, and let the "
               "warehouse team order more from the supplier and mark the delivery as received.",
        "first_thought": "Two parts: a threshold per product, and a table for the purchase orders. I'll work on my "
                         "own git worktree and my own Lakebase branch so I don't step on anyone.",
        "inspect": "shop.inventory",
        "inspect_out": ["3 columns, primary key sku", "30 rows: a new column needs a default"],
        "plan": "reorder_point goes on inventory, NOT NULL with a default of 10 so the 30 existing rows are backfilled "
                "in one go. restock_orders references products, and its status only allows requested or received. "
                "The app runs as shop_app, which only has the rights it was given: it needs a grant on the new table.",
        "migration": "migrations/0007_restocking.sql",
        "git_branch": "feat/restocking", "pr": 412,
        "summary": "1 new column on inventory, 1 new table with a foreign key to products, 1 grant",
        "tests": ["reorder_point defaults to 10 on 30 rows", "restock rejects unknown skus",
                  "receiving a delivery adds the units to stock", "shop_app can create and receive restock orders"],
    },
    "agent-returns": {
        "tag": "AGENT B",
        "brief": "Lets a customer send an item back and get refunded, and puts the item back in stock.",
        "changes": "+ table returns (FK to order_items)  + column orders.refunded_total  + grant to shop_app",
        "ask": "OPS-218: customers can't return anything today, support does it by email. Let them return an item "
               "from an order, and keep track of how much we refunded on each order.",
        "first_thought": "A returns table and a refund total on orders. I'll branch the database first: the tests "
                         "write rows and I don't want them anywhere near production.",
        "inspect": "shop.order_items",
        "inspect_out": ["primary key (order_id, sku): a return can point at the exact order line"],
        "plan": "A return must be for something that was actually in the order, so its foreign key is the pair "
                "(order_id, sku) to order_items, not just the order. refunded_total on orders is NOT NULL DEFAULT 0, "
                "which backfills the existing orders. Last, a grant: shop_app gets nothing it isn't given.",
        "migration": "migrations/0008_returns.sql",
        "git_branch": "feat/returns", "pr": 413,
        "summary": "1 new table with a 2-column foreign key, 1 new column on orders, 1 grant",
        "tests": ["a return for an item not in the order is rejected", "refunded_total defaults to 0 on every order",
                  "a refund puts the item back in stock", "shop_app can create and refund returns"],
    },
}


def _script(branch, spec):
    st = STORIES[branch]
    ddl = "\n\n".join(d.replace(" IF NOT EXISTS", "") + ";" for d in spec["ddl"])  # as written in the migration file
    return [
        {"t": "sys", "text": "coding-agent 2.4 · repo shop-ops · main"},
        {"t": "sys", "text": "Lakebase tools connected (create_branch, psql)"},
        {"t": "gap"},
        {"t": "prompt", "text": st["ask"]},
        {"t": "gap"},
        {"t": "think", "verb": "Thinking", "ms": [1400, 3200], "text": st["first_thought"]},
        {"t": "head", "text": "*Setting up an isolated workspace..."},
        {"t": "step", "label": f"Creating git worktree {st['git_branch']}", "ms": [500, 1300]},
        {"t": "step", "label": f"Branching Lakebase production -> {branch}", "real": True,
         "out": ["copy-on-write, data included: ready in {seconds}s"]},
        {"t": "step", "label": f"Reading {st['inspect']}", "ms": [800, 1900], "out": st["inspect_out"]},
        {"t": "think", "verb": "Planning the migration", "ms": [1800, 4200], "text": st["plan"]},
        {"t": "head", "text": f"*Writing {st['migration']}"},
        {"t": "sql", "file": st["migration"], "text": ddl},
        {"t": "head", "text": f"*Validating on branch {branch}..."},
        {"t": "step", "label": "Applying the migration", "ms": [700, 1600], "out": [st["summary"]]},
        {"t": "step", "label": f"Running tests ({len(st['tests'])})", "ms": [1800, 3600], "out": [f"✓ {x}" for x in st["tests"]]},
        {"t": "step", "label": f"Opening PR #{st['pr']}", "ms": [900, 1800], "out": [f"database branch {branch} attached for review"]},
        {"t": "think", "verb": "Wrapping up", "ms": [700, 1600],
         "text": "Done on the branch, production is untouched. A human should review the schema diff and merge it."},
        {"t": "ok", "text": f"✓ Ready for review: {st['summary']}"},
    ]


class TerminalAgentsWidget(LBWidget):
    _esm = BASE_JS + _JS
    agents = traitlets.List().tag(sync=True)

    def __init__(self, **kw):
        from branching import AGENTS
        super().__init__(agents=[{"branch": b, "title": a["title"].split(": ", 1)[-1].capitalize(),
                                  "tag": STORIES[b]["tag"], "brief": STORIES[b]["brief"], "changes": STORIES[b]["changes"],
                                  "git_branch": STORIES[b]["git_branch"], "script": _script(b, a)}
                                 for b, a in AGENTS.items()], **kw)

    def on_run(self):
        from branching import AGENTS, run_agent

        def one(b):
            t = time.time()
            try:
                r = run_agent(b)
                return b, {"url": r["url"], "seconds": round(time.time() - t, 1)}
            except Exception as e:
                return b, {"error": str(e)[:300]}

        ex = ThreadPoolExecutor(2)
        futures = {b: ex.submit(one, b) for b in AGENTS}
        out = {}
        for b, f in futures.items():
            try:
                out[b] = f.result(timeout=240)[1]
            except Exception as e:  # includes the timeout
                out[b] = {"error": f"no answer from Lakebase after 4 min ({type(e).__name__}): click Run again"}
        ex.shutdown(wait=False)
        return out
