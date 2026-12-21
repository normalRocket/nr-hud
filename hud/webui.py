# -*- coding: utf-8 -*-
"""HTML 广播页面：先做一页朴素的，把所有遥测字段都摊开。"""

INDEX_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TELEMETRY RELAY</title>
<style>
  :root { --bg:#06090d; --panel:#0c1318; --line:#173428; --fg:#cfe9db; --dim:#6f9483; --hi:#4dff95; --amber:#ffb000; --red:#ff5a5a; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--fg); font: 14px/1.5 Consolas, "Microsoft YaHei UI", "PingFang SC", monospace; }
  header { display:flex; flex-wrap:wrap; gap:8px 18px; align-items:baseline; padding:14px 18px; border-bottom:1px solid var(--line); position:sticky; top:0; background:rgba(6,9,13,.94); backdrop-filter: blur(4px); z-index:5; }
  header h1 { margin:0; font-size:18px; letter-spacing:2px; color:var(--hi); font-weight:700; }
  .pill { padding:1px 9px; border:1px solid var(--line); border-radius:999px; color:var(--dim); white-space:nowrap; }
  .pill.ok { color:var(--hi); border-color:#1f6b46; }
  .pill.bad { color:var(--red); border-color:#6b2020; }
  main { padding:14px; display:grid; gap:14px; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); align-items:start; }
  section { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:12px 14px; overflow:hidden; }
  section.wide { grid-column: 1 / -1; }
  h2 { margin:0 0 8px; font-size:13px; letter-spacing:1.5px; color:var(--hi); font-weight:700; text-transform:uppercase; }
  h3 { margin:10px 0 4px; font-size:12px; color:var(--dim); font-weight:600; letter-spacing:1px; }
  .kv { display:grid; grid-template-columns: 132px 1fr; gap:1px 10px; }
  .kv > div { padding:1px 0; border-bottom:1px dotted rgba(23,52,40,.55); word-break:break-word; }
  .kv > div:nth-child(odd) { color:var(--dim); }
  .big { color:var(--hi); font-size:16px; }
  .warn { color:var(--amber); }
  .bad { color:var(--red); }
  .muted { color:var(--dim); }
  .badges { display:flex; flex-wrap:wrap; gap:4px; }
  .b { padding:0 6px; border:1px solid var(--line); border-radius:4px; font-size:12px; color:var(--dim); }
  .b.on { color:var(--hi); border-color:#1f6b46; }
  .b.off { opacity:.55; }
  .b.amber { color:var(--amber); border-color:#6b4a00; }
  .b.red { color:var(--red); border-color:#6b2020; }
  ul { margin:2px 0; padding-left:18px; }
  pre { margin:6px 0 0; white-space:pre-wrap; word-break:break-word; font-size:12px; color:#9cc7b0; }
  details summary { cursor:pointer; color:var(--dim); }

  /* ---------- 移动端横屏仪表盘（参考老式 CRT 战舰仪表） ---------- */
  #dash { display:none; }
  @media (orientation: landscape) and (max-height: 600px) {
    html, body { width:100%; height:100%; overflow:hidden; }
    header, main { display:none !important; }
    :root {
      --d-bg:#010a09; --d-line:#37d7c8; --d-cyan:#7ff8ea; --d-bright:#d8fffa;
      --d-dim:#2d9d95; --d-amber:#ffb347; --d-red:#ff5946; --d-panel:#031a18;
    }
    #dash {
      display:grid; grid-template-rows:auto minmax(0,1fr) auto;
      gap:.9vh; width:100vw; height:100vh; height:100dvh;
      padding: max(1.1vh, env(safe-area-inset-top)) max(1.5vw, env(safe-area-inset-right))
               max(1.1vh, env(safe-area-inset-bottom)) max(1.5vw, env(safe-area-inset-left));
      color:var(--d-cyan); font-family:Consolas, "Microsoft YaHei UI", "PingFang SC", monospace;
      background:
        radial-gradient(ellipse at 32% 42%, rgba(22,140,132,.30), transparent 55%),
        radial-gradient(ellipse at 85% 20%, rgba(15,90,96,.22), transparent 50%),
        var(--d-bg);
      text-shadow:0 0 7px rgba(80,255,235,.35);
      position:relative; overflow:hidden;
    }
    #dash::before {
      content:""; position:absolute; inset:0; pointer-events:none; z-index:9;
      background:repeating-linear-gradient(0deg, rgba(0,0,0,.20) 0 1px, transparent 1px 3px);
      mix-blend-mode:multiply;
    }
    .d-top { display:flex; justify-content:space-between; gap:1.2vw; min-width:0;
             font-size:clamp(10px, 1.95vh, 15px); white-space:nowrap; letter-spacing:.02em;
             border-bottom:1px solid rgba(55,215,200,.35); padding-bottom:.5vh; }
    .d-top-group { display:flex; gap:1.6vw; min-width:0; }
    .d-item { display:flex; align-items:baseline; gap:.35em; min-width:0; }
    .d-item b { color:var(--d-dim); font-weight:400; }
    .d-item em { font-style:normal; color:var(--d-bright); overflow:hidden; text-overflow:ellipsis; max-width:17vw; }
    .d-top-group:last-child .d-item em { color:var(--d-cyan); }
    .d-main { display:grid; grid-template-columns:minmax(0,1fr) 17vw; gap:1.2vw; min-height:0; }
    .d-left { display:grid; grid-template-rows:minmax(0,1.55fr) minmax(0,1fr); gap:.9vh; min-width:0; min-height:0; }
    .d-speed { display:flex; align-items:stretch; gap:1vw; min-height:0; }
    .d-speed-label { flex:0 0 16%; display:flex; flex-direction:column; justify-content:center;
                     align-items:flex-start; line-height:1; min-width:0; }
    .d-big-title { font-size:clamp(28px, 9.6vh, 74px); font-weight:400; color:var(--d-cyan);
                   letter-spacing:-.04em; line-height:.92; text-shadow:0 0 12px rgba(85,255,238,.55); font-family:"Microsoft YaHei UI","PingFang SC",sans-serif; }
    .d-unit { margin-top:.7vh; font-size:clamp(11px, 2.2vh, 18px); color:var(--d-dim); letter-spacing:.12em; }
    .d-mode { margin-top:.9vh; font-size:clamp(10px, 1.8vh, 15px); color:var(--d-bg);
              background:var(--d-cyan); padding:.15em .55em; letter-spacing:.12em; border-radius:1px;
              text-shadow:none; font-weight:700; }
    .d-gauge { flex:1; min-width:0; min-height:0; padding:2px;
               background:linear-gradient(160deg, #9ffff4 0%, #2bc3b6 45%, #0e5c58 100%);
               clip-path:polygon(11% 0, 100% 0, 100% 100%, 0 100%, 0 43%);
               filter:drop-shadow(0 0 7px rgba(80,255,238,.34)); }
    .d-gauge-in { width:100%; height:100%; display:flex; flex-direction:column; justify-content:space-between;
                  padding:1.4vh 2vw 1.1vh 22%;
                  background:
                    linear-gradient(180deg, rgba(7,50,48,.92), rgba(2,18,17,.96) 55%, rgba(4,35,33,.96));
                  clip-path:polygon(11% 0, 100% 0, 100% 100%, 0 100%, 0 43%);
                  position:relative; overflow:hidden; }
    .d-gauge-in::after { content:""; position:absolute; inset:0; pointer-events:none;
                         background:repeating-linear-gradient(90deg, rgba(127,248,234,.045) 0 1px, transparent 1px 14px); }
    .d-seg { height:2.3vh; min-height:8px; position:relative; overflow:hidden;
             background:repeating-linear-gradient(90deg, rgba(35,120,112,.55) 0 calc(8% - 3px), transparent calc(8% - 3px) 8%);
             border-top:1px solid rgba(127,248,234,.35); border-bottom:1px solid rgba(127,248,234,.35); }
    .d-seg i { position:absolute; left:0; top:0; bottom:0; width:0%;
               background:linear-gradient(90deg, #1a8f83, #55eadb 55%, #e6ffff);
               box-shadow:0 0 12px rgba(100,255,240,.65);
               -webkit-mask-image:repeating-linear-gradient(90deg, #000 0 calc(8% - 3px), transparent calc(8% - 3px) 8%);
               mask-image:repeating-linear-gradient(90deg, #000 0 calc(8% - 3px), transparent calc(8% - 3px) 8%);
               transition:width .12s linear; }
    .d-readout { flex:1; display:flex; align-items:flex-end; justify-content:flex-end; min-height:0; }
    #d_speed { font-size:clamp(44px, 13.5vh, 112px); line-height:.88; font-weight:700; color:var(--d-bright);
               letter-spacing:.015em; font-family:Consolas, "Courier New", monospace;
               text-shadow:0 0 10px rgba(110,255,240,.75), 0 0 28px rgba(45,215,200,.35); }
    .d-gauge-foot { display:flex; justify-content:flex-end; font-size:clamp(8px, 1.4vh, 12px);
                    color:var(--d-dim); letter-spacing:.18em; }
    .d-lower { display:flex; align-items:stretch; gap:2vw; min-height:0; }
    .d-burn { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center;
              min-width:0; border-left:1px solid rgba(55,215,200,.28); border-right:1px solid rgba(55,215,200,.28);
              padding:0 1vw; position:relative; }
    #d_burn { font-size:clamp(26px, 8.2vh, 66px); line-height:.95; font-weight:700; color:var(--d-bright);
              text-shadow:0 0 11px rgba(110,255,240,.7); letter-spacing:.01em; }
    .d-burn-lbl { font-size:clamp(10px, 2vh, 16px); letter-spacing:.28em; color:var(--d-cyan); margin-top:.3vh; }
    .d-burn-sub { font-size:clamp(8px, 1.35vh, 12px); color:var(--d-dim); letter-spacing:.08em; margin-top:.45vh;
                  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%; }
    .d-burn.warn #d_burn { color:var(--d-amber); text-shadow:0 0 12px rgba(255,160,60,.65); }
    .d-burn.danger #d_burn { color:var(--d-red); text-shadow:0 0 12px rgba(255,80,60,.7); }
    .d-fuels { flex:1.1; display:flex; justify-content:space-around; align-items:stretch; gap:1.2vw; min-width:0; }
    .d-fuel { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:.35vh; min-width:0; }
    .d-fuel-name { font-size:clamp(10px, 1.9vh, 15px); color:var(--d-cyan); letter-spacing:.12em; line-height:1; }
    .d-fuel-bar { position:relative; width:clamp(14px, 2.5vw, 28px); flex:1; min-height:3vh; max-height:9.5vh;
                  border:1px solid var(--d-line); background:
                    repeating-linear-gradient(0deg, rgba(55,215,200,.12) 0 2px, transparent 2px 5px), rgba(2,20,18,.9);
                  box-shadow:0 0 8px rgba(80,255,238,.2) inset; overflow:hidden; }
    .d-fuel-bar i { position:absolute; left:1px; right:1px; bottom:1px; height:0%;
                    background:linear-gradient(0deg, #126b63, #43d9ca 60%, #bffff7);
                    box-shadow:0 0 10px rgba(90,255,240,.55); transition:height .15s linear; }
    .d-fuel-pct { font-size:clamp(9px, 1.55vh, 13px); color:var(--d-bright); line-height:1; }
    .d-raw { display:flex; flex-direction:column; min-height:0; min-width:0;
             background:rgba(3,24,22,.8); border:1px solid rgba(55,215,200,.75);
             box-shadow:0 0 10px rgba(60,235,220,.14), inset 0 0 14px rgba(60,235,220,.08);
             clip-path:polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%); }
    .d-raw-title { padding:.6vh .7vw .3vh; font-size:clamp(10px, 1.8vh, 14px); color:var(--d-cyan);
                   border-bottom:1px solid rgba(55,215,200,.3); letter-spacing:.06em; white-space:nowrap; }
    .d-raw-title small { display:block; font-size:.78em; color:var(--d-dim); letter-spacing:.1em; }
    #d_raw { flex:1; margin:0; padding:.4vh .6vw; overflow-y:auto; overflow-x:hidden;
             font:clamp(7px, 1.18vh, 10px)/1.35 Consolas, monospace; color:#a9eee3;
             white-space:pre-wrap; word-break:break-all; text-shadow:none;
             overscroll-behavior:contain; -webkit-overflow-scrolling:touch; }
    #d_raw::-webkit-scrollbar { width:4px; }
    #d_raw::-webkit-scrollbar-thumb { background:rgba(80,240,225,.5); }
    .d-lamps { display:flex; align-items:center; gap:1vw; min-width:0; height:5.2vh; min-height:26px; }
    .d-hatch { flex:1; height:2.6vh; min-width:4vw; opacity:.55;
               background:repeating-linear-gradient(108deg, transparent 0 5px, var(--d-line) 5px 6.5px);
               -webkit-mask-image:linear-gradient(90deg, transparent, #000 25%, #000 75%, transparent);
               mask-image:linear-gradient(90deg, transparent, #000 25%, #000 75%, transparent); }
    .d-lamp-block { display:flex; align-items:center; gap:1vw; flex:0 0 auto; }
    .d-lamp-title { font-size:clamp(10px, 1.85vh, 15px); color:var(--d-cyan); letter-spacing:.1em; white-space:nowrap; }
    .d-lamp-groups { display:flex; align-items:center; gap:1.5vw; }
    .d-lamp-group { display:flex; gap:.42vw; }
    .d-lamp { display:inline-block; min-width:4.3em; text-align:center; padding:.38vh .55vw;
              font-size:clamp(9px, 1.65vh, 14px); line-height:1.15; letter-spacing:.04em;
              border:1px solid currentColor; transform:skewX(-9deg); white-space:nowrap;
              background:rgba(4,35,33,.7); color:var(--d-dim); }
    .d-lamp.l-on { color:var(--d-bright); border-color:var(--d-cyan); background:rgba(24,135,126,.55);
                   box-shadow:0 0 9px rgba(80,255,238,.35); text-shadow:0 0 8px rgba(100,255,240,.55); }
    .d-lamp.l-amber { color:var(--d-amber); border-color:var(--d-amber); background:rgba(110,65,8,.45); }
    .d-lamp.l-red { color:var(--d-red); border-color:var(--d-red); background:rgba(105,22,14,.5); }
    .d-lamp.l-flash { animation:d-blink .72s steps(2, start) infinite; }
    @keyframes d-blink { 0%, 49% { opacity:1; } 50%, 100% { opacity:.18; } }
  }
</style>
</head>
<body>
<header>
  <h1>TELEMETRY RELAY</h1>
  <span id="st_conn" class="pill bad">等待连接…</span>
  <span id="st_meta" class="pill">--</span>
  <span id="st_url" class="pill"></span>
</header>
<main>
  <section id="sec_flight"></section>
  <section id="sec_ship"></section>
  <section id="sec_power"></section>
  <section id="sec_weapons"></section>
  <section id="sec_actor"></section>
  <section id="sec_game"></section>
  <section class="wide"><details open><summary>原始数据（全部字段）</summary><pre id="raw">等待数据…</pre></details></section>
</main>
<div id="dash" aria-hidden="true">
  <div class="d-top">
    <div class="d-top-group">
      <span class="d-item"><b>位置:</b><em id="d_loc">-----</em></span>
      <span class="d-item"><b>用户:</b><em id="d_user">-----</em></span>
      <span class="d-item"><b>余额:</b><em id="d_bal">-----</em></span>
    </div>
    <div class="d-top-group">
      <span class="d-item"><b>船型:</b><em id="d_ship">-----</em></span>
      <span class="d-item"><b>ETA:</b><em id="d_eta">--:--</em></span>
      <span class="d-item"><b>距离:</b><em id="d_dist">-----</em></span>
    </div>
  </div>
  <div class="d-main">
    <div class="d-left">
      <div class="d-speed">
        <div class="d-speed-label">
          <span class="d-big-title">速度</span>
          <span class="d-unit">m/s</span>
          <span class="d-mode" id="d_mode">SCM</span>
        </div>
        <div class="d-gauge">
          <div class="d-gauge-in">
            <div class="d-seg"><i id="d_seg_fill"></i></div>
            <div class="d-readout"><span id="d_speed">--</span></div>
            <div class="d-gauge-foot">VELOCITY · <span id="d_speed2">--</span> M/S</div>
          </div>
        </div>
      </div>
      <div class="d-lower">
        <div class="d-burn" id="d_burn_box">
          <span id="d_burn">--%</span>
          <span class="d-burn-lbl">AFTERBURN</span>
          <span class="d-burn-sub" id="d_burn_sub">--</span>
        </div>
        <div class="d-fuels">
          <div class="d-fuel">
            <div class="d-fuel-name">量子</div>
            <div class="d-fuel-bar"><i id="d_qf"></i></div>
            <div class="d-fuel-pct" id="d_qfp">--%</div>
          </div>
          <div class="d-fuel">
            <div class="d-fuel-name">氢气</div>
            <div class="d-fuel-bar"><i id="d_hf"></i></div>
            <div class="d-fuel-pct" id="d_hfp">--%</div>
          </div>
        </div>
      </div>
    </div>
    <div class="d-raw">
      <div class="d-raw-title">原始数据串<small>滚动显示</small></div>
      <pre id="d_raw">等待数据…</pre>
    </div>
  </div>
  <div class="d-lamps">
    <div class="d-hatch"></div>
    <div class="d-lamp-block">
      <span class="d-lamp-title">警告灯</span>
      <div class="d-lamp-groups">
        <div class="d-lamp-group" id="d_lamp_a"></div>
        <div class="d-lamp-group" id="d_lamp_b"></div>
      </div>
    </div>
    <div class="d-hatch"></div>
  </div>
</div>
<script>
const $ = id => document.getElementById(id);
const esc = s => String(s === undefined || s === null ? "" : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const E = (o, ...ks) => { let x = o; for (const k of ks) { if (x === undefined || x === null) return undefined; x = x[k]; } return x; };
const fixed = (x, n) => (x === undefined || x === null || x === "") ? "--" : Number(x).toFixed(n);
const pct = x => (x === undefined || x === null) ? "--" : (Number(x) * 100).toFixed(0) + "%";
const norm = s => String(s === undefined || s === null ? "" : s).replace(/^[A-Z0-9]+_/, "").replace(/_/g, " ");
const tail = (s, pre) => String(s === undefined || s === null ? "--" : s).replace(pre || "", "").replace(/_/g, " ");
const setHTML = (id, html) => { const el = $(id); if (el._last !== html) { el.innerHTML = html; el._last = html; } };
const kv = rows => '<div class="kv">' + rows.map(r => '<div>' + r[0] + '</div><div>' + r[1] + '</div>').join('') + '</div>';
const badge = (name, on, cls) => '<span class="b ' + (cls || (on ? 'on' : 'off')) + '">' + esc(name) + '</span>';
const setText = (id, val) => { const el = $(id); const t = String(val); if (el && el.textContent !== t) el.textContent = t; };
const fmtEta = s => {
  if (s === undefined || s === null || s === "" || isNaN(Number(s))) return "--:--";
  let n = Math.max(0, Math.round(Number(s)));
  return Math.floor(n / 60) + ":" + String(n % 60).padStart(2, "0");
};
const fmtDist = m => {
  if (m === undefined || m === null || m === "" || isNaN(Number(m))) return "-----";
  const v = Number(m);
  return v >= 1000 ? (v / 1000).toFixed(2) + " km" : v.toFixed(0) + " m";
};

let lastDashRaw = -1e9;
function renderDash(s) {
  const connected = !!(s && s.connected && s.data);
  const d = connected ? s.data : null;
  if (!d) {
    ["d_loc","d_user","d_bal","d_ship","d_dist"].forEach(id => setText(id, "-----"));
    setText("d_eta", "--:--"); setText("d_speed", "--"); setText("d_speed2", "--");
    setText("d_burn", "--%"); setText("d_burn_sub", "--");
    setText("d_qfp", "--%"); setText("d_hfp", "--%");
    $("d_seg_fill").style.width = "0%"; $("d_qf").style.height = "0%"; $("d_hf").style.height = "0%";
    const now = performance.now();
    if (now - lastDashRaw > 400) { setText("d_raw", connected ? "等待数据…" : "等待遥测…"); lastDashRaw = now; }
    return;
  }
  const veh = E(d, "vehicle", "state") || {};
  const fl = veh.flight || {};
  const ins = fl.instruments || {};
  const mm = veh.master_mode || {};
  const qt = veh.quantum_travel || {};
  const ast = E(d, "actor", "state") || {};
  const loc = (ast.location || {}).hierarchy || [];
  setText("d_loc", loc.map(x => x.display_name).filter(Boolean).join(" › ") || "-----");
  setText("d_user", ast.player_name || "-----");
  setText("d_bal", ast.uec_balance !== undefined && ast.uec_balance !== null ? Number(ast.uec_balance).toLocaleString() : "-----");
  setText("d_ship", veh.name || veh.class_name || "-----");
  setText("d_eta", fmtEta(qt.eta_seconds));
  setText("d_dist", fmtDist(qt.remaining_distance_m));

  const sp = ins.speed;
  setText("d_speed", (sp === undefined || sp === null) ? "--" : String(Math.round(Number(sp))));
  setText("d_speed2", (sp === undefined || sp === null) ? "--" : Number(sp).toFixed(1));
  const modeRaw = String(mm.mode || "");
  const mode = modeRaw.indexOf("NAVIGATION") >= 0 ? "NAV" : (modeRaw.indexOf("STEALTH") >= 0 ? "STEALTH" : "SCM");
  setText("d_mode", mode);
  const spFull = mode === "NAV" ? 1500 : 500;
  const frac = Math.max(0, Math.min(1, (Number(sp) || 0) / spFull));
  $("d_seg_fill").style.width = (frac * 100).toFixed(1) + "%";

  const bo = ins.boost || {};
  const res = (bo.reserves === undefined || bo.reserves === null) ? null : Number(bo.reserves);
  setText("d_burn", res === null ? "--%" : Math.round(res * 100) + "%");
  const eng = !!bo.engaged;
  setText("d_burn_sub", (eng ? "输出 " : "待命 ") + pct(bo.output) + (bo.critical ? " · 临界" : ""));
  const bb = $("d_burn_box");
  bb.classList.toggle("danger", !!bo.critical);
  bb.classList.toggle("warn", eng && !bo.critical);

  const qf = ins.quantum_fuel;
  const hf = ins.hydrogen_fuel;
  const qFrac = (qf === undefined || qf === null) ? 0 : Math.max(0, Math.min(1, Number(qf)));
  const hFrac = (hf === undefined || hf === null) ? 0 : Math.max(0, Math.min(1, Number(hf)));
  $("d_qf").style.height = (qFrac * 100).toFixed(1) + "%";
  $("d_hf").style.height = (hFrac * 100).toFixed(1) + "%";
  setText("d_qfp", (qf === undefined || qf === null) ? "--%" : Math.round(qFrac * 100) + "%");
  setText("d_hfp", (hf === undefined || hf === null) ? "--%" : Math.round(hFrac * 100) + "%");

  const ann = veh.annunciators || {};
  const lampNames = ["动力","武器","推进","护盾","冷却","量子","雷达","近距","击中","导弹"];
  const lampKeys = ["pwr","wpn","thr","shld","cool","qdrv","radr","prox","hit","misl"];
  let la = "", lb = "";
  for (let i = 0; i < 10; i++) {
    const st = tail(ann[lampKeys[i]], "ANNUNCIATOR_STATE_");
    let cls = "l-off";
    if (st === "NOMINAL") cls = "l-on";
    else if (st === "MINOR_ON") cls = "l-amber";
    else if (st === "MINOR_FLASHING") cls = "l-amber l-flash";
    else if (st === "MAJOR_ON") cls = "l-red";
    else if (st === "MAJOR_FLASHING") cls = "l-red l-flash";
    const cell = '<span class="d-lamp ' + cls + '">' + lampNames[i] + '</span>';
    if (i < 5) la += cell; else lb += cell;
  }
  setHTML("d_lamp_a", la); setHTML("d_lamp_b", lb);

  const now = performance.now();
  if (now - lastDashRaw > 260) {
    const rawEl = $("d_raw");
    const st = rawEl.scrollTop;
    rawEl.textContent = JSON.stringify(d);
    rawEl.scrollTop = st;
    lastDashRaw = now;
  }
}

function flag(name, av) {
  if (!av) return badge(name, false, 'off');
  const enabled = av.enabled !== false || av.active === true;
  const active = av.active === true;
  if (active) return badge(name, true, 'on');
  if (av.enabled === false && av.active !== true) return badge(name, false, 'off');
  return badge(name + ' (未生效)', true, 'amber');
}

let lastData = null, lastSnap = null;
function render(s) {
  lastSnap = s; lastData = s.data;
  const connected = !!s.connected;
  const el = $('st_conn'); el.textContent = connected ? '● 遥测在线' : ('○ ' + (s.error || (s.connecting ? '连接中…' : '未连接')));
  el.className = 'pill ' + (connected ? 'ok' : 'bad');
  $('st_meta').textContent = connected ? ('帧 ' + s.seq + ' · ' + (s.rate ? s.rate.toFixed(1) : '--') + ' Hz · ' + new Date(s.received_at * 1000).toLocaleTimeString()) : '--';
  $('st_url').textContent = location.origin;
  renderDash(s);
  if (!connected || !s.data) { return; }
  const d = s.data;
  const veh = E(d, 'vehicle', 'state') || {};
  const fl = veh.flight || {};
  const ins = fl.instruments || {};
  const set = fl.settings || {};
  const fs = fl.state || {};
  const sh = veh.shields || {};
  const qt = veh.quantum_travel || {};
  const mm = veh.master_mode || {};
  const wep = d.weapons || {};
  const act = d.actor || {};
  const vit = act.vitals || {};
  const ast = act.state || {};
  const env = act.environment || {};
  const game = d.game || {};
  const dbg = game.debug || {};
  const loc = ast.location || {};
  const con = ast.tracked_contract || {};
  const cd = con.details || {};
  const dst = qt.destination || {};

  // ---- flight / instruments ----
  let h = '<h2>飞行仪表 · FLIGHT INSTRUMENTS</h2>';
  if (!d.vehicle) {
    h += '<p class="muted">当前不在载具操控位（vehicle 块未下发）。</p>';
  } else {
    const gm = ins.g_meter || {}, bo = ins.boost || {};
    const rows = [
      ['载具', esc(veh.name || veh.class_name || '--') + ' <span class="muted">[' + esc(veh.class_name || '') + ']</span>'],
      ['主控模式', '<span class="big">' + tail(mm.mode, 'VEHICLE_MASTER_MODE_') + '</span> · ' + (mm.spooled ? '已就绪' : '切换中')],
      ['速度', '<span class="big">' + fixed(ins.speed, 1) + ' m/s</span>'],
      ['航向', ins.heading !== undefined ? fixed(ins.heading, 1) + '°' : '--'],
      ['海平面高度', ins.altitude !== undefined ? fixed(ins.altitude, 0) + ' m' : '--'],
      ['雷达高度', (ins.radar_altitude !== undefined && Number(ins.radar_altitude) < 1e30) ? fixed(ins.radar_altitude, 0) + ' m' : '--'],
      ['垂直速度', ins.vertical_speed_indicator !== undefined ? (Number(ins.vertical_speed_indicator) >= 0 ? '+' : '') + fixed(ins.vertical_speed_indicator, 1) + ' m/s' : '--'],
      ['大气密度', ins.atmospheric_density !== undefined ? Number(ins.atmospheric_density).toPrecision(4) + ' kg/m³' : '--'],
      ['氢燃料', ins.hydrogen_fuel !== undefined ? pct(ins.hydrogen_fuel) : '--'],
      ['量子燃料', ins.quantum_fuel !== undefined ? pct(ins.quantum_fuel) : '--'],
      ['G 值', (gm.current !== undefined ? fixed(gm.current, 2) : '--') + ' / 峰值 ' + (gm.max !== undefined ? fixed(gm.max, 2) : '--')],
      ['加力', (bo.engaged ? '<span class="warn">工作中</span>' : '未开') + ' · 输出 ' + pct(bo.output) + ' · 储量 ' + pct(bo.reserves) + (bo.critical ? ' · <span class="bad">临界</span>' : '')],
      ['起落架', tail(E(fs, 'gear') || '--', 'VEHICLE_COMPONENT_DEPLOYMENT_STATE_')],
      ['VTOL', fs.vtol !== undefined ? tail(fs.vtol, 'VEHICLE_COMPONENT_DEPLOYMENT_STATE_') : '--'],
      ['变形', fs.transformation !== undefined ? tail(fs.transformation, 'VEHICLE_COMPONENT_DEPLOYMENT_STATE_') : '--'],
      ['已着陆', fs.is_landed ? '是' : '否'],
      ['外部灯', veh.lights_enabled ? '开' : '关'],
    ];
    h += kv(rows);
    h += '<h3>量子驱动 · QUANTUM DRIVE</h3>';
    h += kv([
      ['状态', tail(qt.state, 'QUANTUM_TRAVEL_STATE_')],
      ['充能 / 校准', pct(qt.spool_ratio) + ' / ' + pct(qt.calibration_ratio)],
      ['目的地', dst.display_name || dst.id || '--'],
      ['ETA', qt.eta_seconds !== undefined ? fixed(qt.eta_seconds, 1) + ' s' : '--'],
      ['剩余距离', qt.remaining_distance_m !== undefined ? (Number(qt.remaining_distance_m) / 1000).toLocaleString(undefined, {maximumFractionDigits: 0}) + ' km (' + Number(qt.remaining_distance_m).toFixed(0) + ' m)' : '--'],
    ]);
    h += '<h3>飞控开关 · IFCS SETTINGS</h3><div class="badges">';
    for (const k of Object.keys(set)) {
      const v = set[k];
      if (v && typeof v === 'object') h += flag(k, v);
      else h += badge(k, !!v, v ? 'on' : 'off');
    }
    h += '</div>';
  }
  setHTML('sec_flight', h);

  // ---- ship state / shields / annunciators ----
  let hs = '<h2>船体 · SHIP STATUS</h2>';
  if (d.vehicle) {
    hs += kv([
      ['类型', tail(veh.type, 'VEHICLE_TYPE_')],
      ['厂商', esc(veh.manufacturer || '--')],
      ['船体耐久', ins.speed !== undefined ? pct(veh.health) : '--'],
      ['护盾总值', pct(sh.level)],
      ['护盾各面', (sh.faces || []).map(f => pct(f)).join(' / ') || '--'],
      ['舱门', tail(E(veh, 'doors', 'open_state'), 'DOOR_OPEN_STATE_') + ' / ' + tail(E(veh, 'doors', 'lock_state'), 'DOOR_LOCK_STATE_')],
    ]);
    hs += '<h3>警告灯 · ANNUNCIATORS</h3><div class="badges">';
    const ann = veh.annunciators || {};
    const annNames = {pwr:'动力', wpn:'武器', thr:'推进', shld:'护盾', cool:'冷却', qdrv:'量子', radr:'雷达', prox:'近距', hit:'击中', misl:'导弹'};
    for (const k of Object.keys(annNames)) {
      const st = tail(ann[k], 'ANNUNCIATOR_STATE_');
      let cls = 'on';
      if (st === 'OFF' || st === 'UNSPECIFIED') cls = 'off';
      else if (st.indexOf('MINOR') === 0) cls = 'amber';
      else if (st.indexOf('MAJOR') === 0) cls = 'red';
      hs += '<span class="b ' + cls + '">' + annNames[k] + ' · ' + esc(st || '--') + '</span>';
    }
    hs += '</div>';
  } else { hs += '<p class="muted">无载具数据。</p>'; }
  setHTML('sec_ship', hs);

  // ---- power ----
  let hp = '<h2>电源 · POWER</h2>';
  if (d.vehicle && veh.power) {
    hp += '<div class="badges">';
    const pn = {powerplants:'反应堆', engines:'主引擎', weapons:'武器', coolers:'冷却', life_support:'生保', gravity_generators:'重力', sensors:'传感器', shield_generators:'护盾发生器', shield_emitters:'护盾发射器'};
    for (const k of Object.keys(veh.power)) hp += badge((pn[k] || k), !!veh.power[k], veh.power[k] ? 'on' : 'red');
    hp += '</div>';
  } else hp += '<p class="muted">无数据。</p>';
  setHTML('sec_power', hp);

  // ---- weapons ----
  let hw = '<h2>武器 · WEAPONS</h2>';
  if (d.weapons) {
    hw += kv([
      ['当前武器组', esc(wep.preset_name || '--') + ' <span class="muted">(index ' + (wep.preset_index !== undefined ? wep.preset_index : '--') + ')</span>'],
      ['武器数量', (wep.weapons || []).length + ' 门'],
    ]);
    hw += '<ul>' + (wep.weapons || []).map(w => '<li>' + esc(w.name) + ' <span class="muted">·</span> ' +
      (w.is_powered ? '<span class="b on">通电</span>' : '<span class="b off">断电</span>') + ' ' +
      (w.ready_to_fire ? '<span class="b on">可开火</span>' : '<span class="b red">不可开火</span>') + ' ' +
      (w.contained_in_preset ? '<span class="b on">当前组</span>' : '<span class="b off">不在当前组</span>') + '</li>').join('') + '</ul>';
    hw += '<h3>反制措施 · COUNTERMEASURES</h3><div class="badges">' +
      (wep.countermeasures || []).map(c => '<span class="b on">' + tail(c.type, 'COUNTERMEASURE_TYPE_') + ' × ' + c.amount + '</span>').join('') + '</div>';
    const ws = wep.settings || {};
    hw += '<h3>武器设置</h3><div class="badges">' + Object.keys(ws).map(k => badge(k, !!ws[k], ws[k] ? 'on' : 'off')).join('') + '</div>';
  } else hw += '<p class="muted">无武器控制。</p>';
  if (d.turret) hw += '<p class="muted">炮塔夜视：' + (d.turret.light_amplification ? '开' : '关') + '</p>';
  setHTML('sec_weapons', hw);

  // ---- actor ----
  let ha = '<h2>角色 · ACTOR</h2>';
  if (d.actor) {
    const g = x => x ? (fixed(x.current, 1) + ' / ' + fixed(x.max, 0)) : '--';
    ha += kv([
      ['玩家', esc(ast.player_name || '--')],
      ['移动状态', tail(ast.locomotion, 'ACTOR_LOCOMOTION_STATE_')],
      ['职务 / 座位', tail(ast.crew_role, 'ACTOR_CREW_ROLE_') + ' / ' + esc(ast.seat_name || '--')],
      ['操作模式', tail(ast.operator_mode, 'ACTOR_OPERATOR_MODE_')],
      ['UEC 余额', ast.uec_balance !== undefined ? Number(ast.uec_balance).toLocaleString() : '--'],
      ['犯罪等级', ast.crime_stat !== undefined ? ast.crime_stat : '--'],
      ['位置', (loc.hierarchy || []).map(x => x.display_name).join(' → ') || '--'],
      ['管辖区', E(loc, 'jurisdiction', 'display_name') || '--'],
      ['停火区', loc.armistice_zone ? '是' : '否'],
      ['血量', g(vit.health)], ['血氧', g(vit.oxygen)], ['饥饿', g(vit.hunger)], ['口渴', g(vit.thirst)],
      ['体温', g(vit.body_temperature)], ['心率', fixed(vit.heart_rate, 0) + ' bpm'],
      ['重力 / 气压', fixed(vit.gravity, 3) + ' G / ' + fixed(vit.pressure, 3) + ' atm'],
      ['醉酒/药物', vit.intoxication_level !== undefined ? vit.intoxication_level : 0],
      ['外部温度', env.external_temperature !== undefined ? fixed(env.external_temperature, 1) + ' °C' : '--'],
      ['环境可呼吸', env.breathable_atmosphere ? '是' : '否'],
      ['环境辐射', env.ambient_radiation_rate !== undefined ? env.ambient_radiation_rate : '--'],
    ]);
    if (con.revision !== undefined) {
      ha += '<h3>追踪任务 · CONTRACT</h3>' + kv([
        ['revision', con.revision],
        ['标题', esc(cd.title || '--')],
        ['委托人', esc(cd.giver_name || '--')],
        ['contract_id', esc(cd.contract_id || '--')],
        ['当前目标', esc(E(cd, 'current_objective', 'text') || '--')],
        ['进度', (cd.objectives_completed !== undefined ? cd.objectives_completed : '--') + ' / ' + (cd.objectives_total !== undefined ? cd.objectives_total : '--')],
        ['截止', cd.ends_at_unix_ms !== undefined ? new Date(Number(cd.ends_at_unix_ms)).toLocaleString() : '--'],
      ]);
    }
  } else ha += '<p class="muted">没有本地角色。</p>';
  setHTML('sec_actor', ha);

  // ---- game / debug / events ----
  let hg = '<h2>游戏 · GAME & DEBUG</h2>';
  const gd = game.debug || {};
  hg += kv([
    ['会话状态', tail(game.state, 'GAME_STATE_')],
    ['暂停菜单', game.menu_open ? '打开' : '关闭'],
    ['游戏模式', esc(game.game_mode || '--')],
    ['帧序号 / 游戏时间', (E(d, 'header', 'sequence') || '--') + ' / ' + (E(d, 'header', 'game_time_unix_ms') || '--')],
  ]);
  if (game.debug) {
    hg += '<h3>DEBUG</h3>' + kv([
      ['FPS / 帧时间', fixed(gd.fps, 1) + ' / ' + fixed(gd.frame_time_ms, 2) + ' ms'],
      ['主线程 / 渲染 / GPU', fixed(gd.main_thread_ms, 2) + ' / ' + fixed(gd.render_thread_ms, 2) + ' / ' + fixed(gd.gpu_ms, 2) + ' ms'],
      ['显存', E(gd, 'vram', 'used_mb') + ' / ' + E(gd, 'vram', 'budget_mb') + ' MiB'],
      ['网络', 'ping ' + fixed(E(gd, 'network', 'ping_ms'), 1) + ' ms · 丢包 ' + fixed(E(gd, 'network', 'packet_loss_percent'), 2) + '% · ↓' + E(gd, 'network', 'bits_per_second_in') + ' ↑' + E(gd, 'network', 'bits_per_second_out') + ' bps'],
      ['服务器', fixed(E(gd, 'server', 'fps'), 1) + ' fps · 帧时 ' + fixed(E(gd, 'server', 'min_frame_time_ms'), 2) + '–' + fixed(E(gd, 'server', 'max_frame_time_ms'), 2) + ' ms · hitch ' + E(gd, 'server', 'hitch_count')],
      ['宇宙时间', gd.universe_time_unix_ms || '--'],
      ['分片', esc((gd.shard_id || '--') + ' / ' + (gd.shard_name || '--'))],
    ]);
  }
  const evs = E(d, 'events', 'events') || [];
  hg += '<h3>事件 · EVENTS</h3>' + (evs.length ? '<div class="badges">' + evs.map(e => '<span class="b amber">' + tail(e.type, 'GAME_EVENT_TYPE_') + '</span>').join('') + '</div>' : '<span class="muted">无</span>');
  setHTML('sec_game', hg);

  $('raw').textContent = JSON.stringify(d, null, 1);
}

function connect() {
  const es = new EventSource('/events');
  es.onmessage = ev => { try { render(JSON.parse(ev.data)); } catch (e) { console.error(e); } };
  es.onerror = () => { $('st_conn').textContent = '○ SSE 重连中…'; $('st_conn').className = 'pill bad'; };
}
fetch('/api/state').then(r => r.json()).then(render).catch(() => {});
connect();
</script>
</body>
</html>
"""
