# -*- coding: utf-8 -*-
"""HTML 广播页面：先做一页朴素的，把所有遥测字段都摊开。"""

INDEX_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TELEMETRY RELAY</title>
<style>
  @font-face { font-family:"NR HUD Custom"; src:url("/font.otf") format("opentype"); font-display:swap; }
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

  /* ---------- 移动端横屏仪表盘（SVG 仪表：参考旧式 CRT 布局） ---------- */
  #dash { display:none; }
  @keyframes d-blink { 0%, 49% { opacity:1; } 50%, 100% { opacity:.18; } }
  @keyframes d-blink4 { 0%, 49% { opacity:1; } 50%, 100% { opacity:.18; } }
  @media (orientation: landscape) and (max-height: 600px) {
    html, body { width:100%; height:100%; overflow:hidden; background:#020a06; }
    header, main { display:none !important; }
    #dash {
      --db:#4dff95; --dl2:#34a965; --dl:#3cc774; --dt:#c5ffd9; --dt2:#8df2bb;
      --dmid:#58b988; --dd:#36945a; --dhatch:#2c7a4b; --dunlit:#0e2e1b;
      --dunlitspd:#123a22; --dpanel:#04140b; --dbg:#020905; --doff:#1d4f38;
      --dfont:"NR HUD Custom", "Microsoft YaHei UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      --dmono:Consolas, "Courier New", monospace;
      display:block; position:fixed; inset:0; width:100vw; height:100vh; height:100dvh;
      background:var(--dbg); overflow:hidden;
    }
    #d_svg { display:block; width:100%; height:100%; }
    #d_svg text { font-family:var(--dfont); }
    .f-bg { fill:var(--dbg); } .f-panel { fill:var(--dpanel); }
    .f-bright { fill:var(--db); } .f-lit2 { fill:var(--dl2); }
    .f-text { fill:var(--dt); } .f-text2 { fill:var(--dt2); }
    .f-dim { fill:var(--dd); } .f-mid { fill:var(--dmid); }
    .f-alert { fill:#ffb347; } .f-danger { fill:#ff5946; }
    .f-unlit { fill:var(--dunlit); } .f-unlitspd { fill:var(--dunlitspd); }
    .st-line { stroke:var(--dl); } .st-off { stroke:var(--doff); } .st-hatch { stroke:var(--dhatch); }
    .lamp-minor { stroke:#ffb347 !important; } .lamp-minor-t { fill:#ffb347 !important; }
    .lamp-major { stroke:#ff5946 !important; } .lamp-major-t { fill:#ff5946 !important; }
    .lamp-flash { animation:d-blink .72s steps(2, start) infinite; }
    .d-blink4 { animation:d-blink4 .25s steps(2, start) infinite; }
    .d-raw-inner {
      width:100%; height:100%; display:flex; flex-direction:column; box-sizing:border-box;
      background:transparent; color:var(--dt); font-family:var(--dfont);
    }
    .d-raw-title {
      flex:0 0 auto; padding:4px 8px 3px; font-size:15px; color:var(--dt);
      border-bottom:1px solid var(--dl); white-space:nowrap;
    }
    .d-raw-title small { font-size:.75em; color:var(--dd); margin-left:5px; }
    .d-raw-view { flex:1; position:relative; overflow:hidden; }
    .d-raw-track { will-change:transform; }
    .d-raw-track pre {
      margin:0; padding:4px 8px;
      font:9.5px/1.36 var(--dmono); color:var(--dt); opacity:.9;
      white-space:pre-wrap; word-break:break-all; overflow:visible;
    }
    .d-top {
      width:100%; height:100%; box-sizing:border-box; padding:20px 26px 0 58px;
      display:flex; align-items:baseline; gap:18px; white-space:nowrap;
      font-family:var(--dfont); font-size:22px; color:var(--dd);
    }
    .d-top-item { display:flex; align-items:baseline; gap:4px; min-width:0; flex:1 1 0; }
    .d-top-item:nth-child(1) { flex:1.45 1 0; }
    .d-top-item:nth-child(2) { flex:.9 1 0; }
    .d-top-item:nth-child(3) { flex:.9 1 0; }
    .d-top-item:nth-child(4) { flex:1.15 1 0; }
    .d-top-item:nth-child(5) { flex:.58 1 0; }
    .d-top-item:nth-child(6) { flex:.8 1 0; }
    .d-top-item b { flex:0 0 auto; font-weight:400; color:var(--dd); }
    .d-top-item em {
      flex:1 1 auto; min-width:0; overflow:hidden; white-space:nowrap;
      font-style:normal; font-size:21px; color:var(--dt);
    }
    .d-top-item em > span { display:inline-block; white-space:nowrap; will-change:transform; }
    .d-top-item em.mq-scroll > span {
      animation:d-marquee var(--mq-dur, 6s) ease-in-out infinite alternate;
    }
    @keyframes d-marquee {
      0%, 12% { transform:translateX(0); }
      88%, 100% { transform:translateX(var(--mq-shift, 0px)); }
    }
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
<svg id="d_svg" viewBox="0 0 1224 528" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="d_hatch" width="13" height="13" patternUnits="userSpaceOnUse" patternTransform="skewX(-32)">
      <line x1="0" y1="0" x2="0" y2="13" class="st-hatch" stroke-width="1.6"/>
    </pattern>
    <clipPath id="d_spdClip"><polygon points="67,423 295,115 948,115 948,151 335,151 110,423"/></clipPath>
    <clipPath id="d_burnClip"><polygon points="153,423 329,178 965,181 965,268 527,268 413,423"/></clipPath>
    <!-- 所有液晶块统一按竖线分割：宽 26，块宽 20，缝 6 -->
    <pattern id="d_spdOff" x="0" y="0" width="26" height="576" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="20" height="576" class="f-unlitspd"/>
    </pattern>
    <pattern id="d_spdOn" x="0" y="0" width="26" height="576" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="20" height="576" class="f-bright"/>
    </pattern>
    <pattern id="d_burnOff" x="0" y="0" width="26" height="576" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="20" height="576" class="f-unlit"/>
    </pattern>
    <pattern id="d_burnOn" x="0" y="0" width="26" height="576" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="20" height="576" class="f-lit2"/>
    </pattern>
  </defs>
  <rect x="0" y="0" width="1224" height="528" class="f-bg"/>

  <!-- 顶栏：HTML flex 自动按字体宽度排布，超长跑马灯 -->
  <foreignObject x="0" y="0" width="1224" height="74">
    <div xmlns="http://www.w3.org/1999/xhtml" class="d-top">
      <span class="d-top-item"><b>位置:</b><em id="d_loc"><span>-----</span></em></span>
      <span class="d-top-item"><b>用户:</b><em id="d_user"><span>-----</span></em></span>
      <span class="d-top-item"><b>余额:</b><em id="d_bal"><span>-----</span></em></span>
      <span class="d-top-item"><b>船型:</b><em id="d_ship"><span>-----</span></em></span>
      <span class="d-top-item"><b>ETA:</b><em id="d_eta"><span>--:--</span></em></span>
      <span class="d-top-item"><b>距离:</b><em id="d_dist"><span>-----</span></em></span>
    </div>
  </foreignObject>

  <!-- 速度 -->
  <text x="52" y="155" font-size="86" fill="var(--db)" letter-spacing="-2">速度</text>
  <text id="d_speed" x="58" y="212" font-size="44" class="f-text" font-weight="bold">--</text>
  <text id="d_speed_unit" x="58" y="240" font-size="20" class="f-dim">m/s</text>

  <!-- 左侧状态：起落架 大灯 ESP 耦合 巡航 -->
  <g id="d_statuses"></g>

  <!-- 速度条：竖向液晶格，左下锐角 -->
  <g clip-path="url(#d_spdClip)">
    <rect x="60" y="110" width="900" height="320" fill="url(#d_spdOff)"/>
    <rect id="d_spd_lit" x="60" y="110" width="0" height="320" fill="url(#d_spdOn)"/>
  </g>

  <!-- 加力条：竖列液晶格 -->
  <g clip-path="url(#d_burnClip)">
    <rect x="150" y="170" width="830" height="260" fill="url(#d_burnOff)"/>
    <rect id="d_burn_lit" x="150" y="170" width="0" height="260" fill="url(#d_burnOn)"/>
  </g>
  <polygon points="153,423 329,178 965,181 965,268 527,268 413,423" fill="none" class="st-line" stroke-width="2.6"/>

  <text id="d_burn" x="646" y="352" font-size="82" class="f-text" text-anchor="middle">--%</text>
  <text id="d_boost" x="608" y="402" font-size="36" class="f-mid" text-anchor="middle" letter-spacing="2">BOOST</text>

  <!-- 燃料条 -->
  <g>
    <rect x="790" y="283" width="42" height="122" class="f-bg st-line" stroke-width="2.4"/>
    <g id="d_fuel_h"></g>
    <rect x="925" y="283" width="42" height="122" class="f-bg st-line" stroke-width="2.4"/>
    <g id="d_fuel_q"></g>
    <g font-size="24" class="f-text2"><text x="845" y="305">&lt;氢气</text><text x="842" y="388">量子&gt;</text></g>
    <g font-size="22" class="f-mid" text-anchor="middle"><text id="d_hfp" x="811" y="427">--%</text><text id="d_qfp" x="946" y="427">--%</text></g>
  </g>

  <!-- 高度尺：像高度计一样滑动的刻度带，当前高度固定在尺的正中窗口 -->
  <clipPath id="d_altClip"><rect x="986" y="98" width="98" height="327"/></clipPath>
  <g clip-path="url(#d_altClip)">
    <line x1="1000" y1="98" x2="1000" y2="425" class="st-line" stroke-width="1.8"/>
    <g id="d_alt_tape"></g>
  </g>
  <rect x="986" y="235" width="96" height="53" class="f-bg"/>
  <line x1="986" y1="235" x2="1082" y2="235" class="st-line" stroke-width="1.6"/>
  <line x1="986" y1="288" x2="1082" y2="288" class="st-line" stroke-width="1.6"/>
  <text id="d_vsi" x="1034" y="255" font-size="12" class="f-dim" text-anchor="middle">V/S --</text>
  <text id="d_alt_val" x="1034" y="279" font-size="20" class="f-text" text-anchor="middle">--</text>

  <!-- 右列：FLARE / G / G-SAFE / CHAFF -->
  <text id="d_flare" x="1132" y="140" font-size="44" class="f-text" text-anchor="middle">--</text>
  <text x="1132" y="168" font-size="17" class="f-mid" text-anchor="middle" letter-spacing="2">FLARE</text>
  <text id="d_gval" x="1132" y="250" font-size="32" class="f-text" text-anchor="middle">--</text>
  <text id="d_gsafe" x="1132" y="278" font-size="17" class="f-dim" text-anchor="middle" letter-spacing="1">G-SAFE</text>
  <text id="d_chaff" x="1132" y="350" font-size="40" class="f-text" text-anchor="middle">--</text>
  <text x="1132" y="378" font-size="17" class="f-mid" text-anchor="middle" letter-spacing="2">CHAFF</text>

  <!-- 底部警告灯：单排 10 个，两组各 5 个，加大加宽，无标题 -->
  <rect x="28" y="476" width="164" height="32" fill="url(#d_hatch)" opacity=".85"/>
  <rect x="1032" y="476" width="164" height="32" fill="url(#d_hatch)" opacity=".85"/>
  <g id="d_lamps" stroke-width="2.4"></g>
</svg>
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
const setText = (id, val) => { const el = $(id); if (!el) return; const t = String(val); if (el.textContent !== t) el.textContent = t; };
const trunc = (s, n) => { const a = Array.from(String(s === undefined || s === null ? "" : s)); return a.length > n ? a.slice(0, n).join("") + "…" : a.join(""); };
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
const fmtMoney = v => {
  if (v === undefined || v === null || v === "") return "-----";
  const n = Number(v);
  if (!isFinite(n)) return "-----";
  const ab = Math.abs(n), sign = n < 0 ? "-" : "";
  const trim = s => s.replace(/\.?0+$/, "");
  if (ab >= 1e9) return sign + trim((ab / 1e9).toFixed(3)) + "B";
  if (ab >= 1e6) return sign + trim((ab / 1e6).toFixed(3)) + "M";
  if (ab >= 1e3) return sign + trim((ab / 1e3).toFixed(1)) + "K";
  return n.toLocaleString();
};

// ---- 顶栏：字段放不下时 左→右→左 自动滚动 ----
const TOP_IDS = ["d_loc", "d_user", "d_bal", "d_ship", "d_eta", "d_dist"];
let topDirty = false;
function setTopText(id, val) {
  const el = $(id);
  if (!el) return;
  const sp = el.firstElementChild || el;
  const t = String(val);
  if (sp.textContent !== t) { sp.textContent = t; el._txt = t; topDirty = true; }
}
function updateTopMarquees() {
  for (const id of TOP_IDS) {
    const el = $(id);
    if (!el) continue;
    const sp = el.firstElementChild;
    if (!sp) continue;
    const cw = el.clientWidth;
    if (!cw) continue;
    const ov = Math.max(0, Math.ceil(sp.scrollWidth - cw));
    if (ov > 2) {
      if (el._ov !== ov || el._txt !== sp.textContent) {
        el._ov = ov; el._txt = sp.textContent;
        const dur = Math.max(2.2, (ov + 70) / 42);
        el.style.setProperty("--mq-shift", (-ov - 2) + "px");
        el.style.setProperty("--mq-dur", dur.toFixed(1) + "s");
        el.classList.remove("mq-scroll");
        void el.offsetWidth;
        el.classList.add("mq-scroll");
      }
    } else {
      el._ov = 0;
      el.classList.remove("mq-scroll");
      sp.style.transform = "";
    }
  }
}

// ---- 横屏仪表盘主题色：从当前 HUD 颜色派生亮/中/暗几档 ----
let dashThemeCache = "";
const _toHex = (r, g, b) => "#" + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
function applyDashTheme(hex) {
  const m = /^#?([0-9a-fA-F]{6})$/.exec(String(hex || ""));
  if (!m) return;
  const c = m[1].toLowerCase();
  if (c === dashThemeCache) return;
  dashThemeCache = c;
  const r = parseInt(c.slice(0, 2), 16), g = parseInt(c.slice(2, 4), 16), b = parseInt(c.slice(4, 6), 16);
  const scale = f => _toHex(r * f, g * f, b * f);
  const toWhite = t => _toHex(r + (255 - r) * t, g + (255 - g) * t, b + (255 - b) * t);
  const cs = $("dash").style;
  cs.setProperty("--db", "#" + c);
  cs.setProperty("--dl2", scale(.64));
  cs.setProperty("--dl", scale(.78));
  cs.setProperty("--dt", toWhite(.60));
  cs.setProperty("--dt2", toWhite(.36));
  cs.setProperty("--dmid", scale(.72));
  cs.setProperty("--dd", scale(.56));
  cs.setProperty("--dhatch", scale(.48));
  cs.setProperty("--dunlit", scale(.18));
  cs.setProperty("--dunlitspd", scale(.23));
  cs.setProperty("--dpanel", scale(.08));
  cs.setProperty("--dbg", scale(.035));
  cs.setProperty("--doff", scale(.30));
}

// 速度条是折线：左下锐角 → 折点 → 右端
const SPD_DIAG = Math.sqrt((315 - 88) * (315 - 88) + (133 - 423) * (133 - 423));
const SPD_TOP = 948 - 315;
const SPD_TOTAL = SPD_DIAG + SPD_TOP;
function lcdLitWidth(xCut, startX, totalW) {
  // 只点亮完整的液晶块（块宽 20、周期 26、起点对齐全局 x=0），整段拼起来时直接全亮
  if (xCut <= 67) return 0;
  if (xCut >= 947) return totalW;
  const k = Math.floor((xCut - 20) / 26);
  const end = k * 26 + 20;
  return Math.max(0, end - startX);
}

function renderFuelSegs(id, x, frac) {
  const n = 10;
  const lit = Math.max(0, Math.min(n, Math.round(frac * n)));
  let h = "";
  for (let i = 0; i < n; i++) {
    const y = 395 - i * 11;
    h += '<rect x="' + x + '" y="' + y + '" width="34" height="8" class="' + (i < lit ? "f-bright" : "f-unlit") + '"/>';
  }
  const g = $(id);
  if (g && g._last !== h) { g.innerHTML = h; g._last = h; }
}

function renderDashLamps(ann) {
  const names = ["动力","武器","推进","护盾","冷却","量子","雷达","近距","击中","导弹"];
  const keys = ["pwr","wpn","thr","shld","cool","qdrv","radr","prox","hit","misl"];
  let h = "";
  for (let gi = 0; gi < 2; gi++) {
    const gx = 200 + gi * 424;
    for (let j = 0; j < 5; j++) {
      const idx = gi * 5 + j, x = gx + j * 81;
      const raw = ann[keys[idx]];
      const st = (typeof raw === "string") ? raw.replace("ANNUNCIATOR_STATE_", "") : "";
      let cls = "", tcls = "f-text", flash = false, show = false;
      if (st === "NOMINAL") { show = true; }
      else if (st === "MINOR_ON") { show = true; cls = "lamp-minor"; tcls = "lamp-minor-t"; }
      else if (st === "MINOR_FLASHING") { show = true; cls = "lamp-minor lamp-flash"; tcls = "lamp-minor-t lamp-flash"; }
      else if (st === "MAJOR_ON") { show = true; cls = "lamp-major"; tcls = "lamp-major-t"; }
      else if (st === "MAJOR_FLASHING") { show = true; cls = "lamp-major lamp-flash"; tcls = "lamp-major-t lamp-flash"; }
      h += '<rect x="' + x + '" y="464" width="76" height="48" class="f-panel st-line ' + cls + '"/>';
      if (show) h += '<text x="' + (x + 38) + '" y="496" font-size="22" text-anchor="middle" class="' + tcls + '">' + names[idx] + '</text>';
    }
  }
  const g = $("d_lamps");
  if (g && g._last !== h) { g.innerHTML = h; g._last = h; }
}

function avActive(v) {
  if (v && typeof v === "object") return v.active === true;
  return !!v;
}
function renderDashStatuses(veh, fl) {
  const names = ["起落架", "大灯", "ESP", "耦合", "巡航"];
  const ys = [270, 291, 312, 333, 354];
  let on = [false, false, false, false, false];
  if (veh) {
    const fs = fl.state || {};
    const st = fl.settings || {};
    const gear = String(fs.gear || "");
    on = [
      gear.endsWith("_DEPLOYED") || gear.endsWith("_DEPLOYING"),
      !!veh.lights_enabled,
      avActive(st.ifcs_esp),
      avActive(st.ifcs_coupled),
      avActive(st.ifcs_cruise_mode)
    ];
  }
  let h = "";
  for (let i = 0; i < names.length; i++) {
    h += '<text x="58" y="' + ys[i] + '" font-size="19" class="' + (on[i] ? "f-text" : "f-dim") + '">' + names[i] + '</text>';
  }
  const g = $("d_statuses");
  if (g && g._last !== h) { g.innerHTML = h; g._last = h; }
}
// 高度尺：刻度带随高度滑动，当前高度固定在尺中间窗口
function renderAltTape(alt) {
  const g = $("d_alt_tape");
  if (!g) return;
  let h = "";
  if (alt !== null && alt !== undefined && isFinite(Number(alt))) {
    const a = Number(alt);
    const cy = 261.5, yTop = 98, yBot = 425, ppm = 0.22;
    const lo = Math.floor((a - (cy - yTop) / ppm) / 100) * 100;
    const hi = a + (yBot - cy) / ppm + 100;
    for (let v = Math.max(0, lo); v <= hi; v += 100) {
      const y = cy - (v - a) * ppm;
      if (y < yTop - 2 || y > yBot + 2) continue;
      const major = (v % 500 === 0);
      const len = major ? 14 : 7;
      h += '<line x1="1000" y1="' + y.toFixed(1) + '" x2="' + (1000 + len) + '" y2="' + y.toFixed(1) + '" class="st-line" stroke-width="' + (major ? 1.8 : 1.2) + '"/>';
      if (major && (y < 222 || y > 302)) h += '<text x="1020" y="' + (y + 5).toFixed(1) + '" font-size="15" class="f-dim">' + v + '</text>';
    }
  }
  if (g._last !== h) { g.innerHTML = h; g._last = h; }
}

function setDashBoost(lost) {
  const b = $("d_boost");
  if (!b) return;
  if (lost) {
    b.textContent = "SIGNAL LOST";
    b.setAttribute("font-size", "30");
    b.setAttribute("letter-spacing", "1");
    b.setAttribute("class", "f-danger d-blink4");
  } else {
    b.textContent = "BOOST";
    b.setAttribute("font-size", "36");
    b.setAttribute("letter-spacing", "2");
    b.setAttribute("class", "f-mid");
  }
}

function renderDash(s) {
  if (!s) return;
  applyDashTheme(s.theme || "#4dff95");
  const hasData = !!s.data;
  const connected = !!(s.connected && hasData);
  if (!hasData) {
    ["d_loc","d_user","d_bal","d_ship","d_dist"].forEach(id => setTopText(id, "-----"));
    setTopText("d_eta", "--:--");
    if (topDirty) { topDirty = false; requestAnimationFrame(updateTopMarquees); }
    setText("d_speed", "--"); setText("d_burn", "--%");
    $("d_speed").setAttribute("font-size", "44");
    $("d_spd_lit").setAttribute("width", "0"); $("d_burn_lit").setAttribute("width", "0");
    setText("d_qfp", "--%"); setText("d_hfp", "--%");
    renderFuelSegs("d_fuel_h", 794, 0); renderFuelSegs("d_fuel_q", 929, 0);
    renderDashStatuses(null, null);
    setText("d_alt_val", "--"); setText("d_vsi", "V/S --"); renderAltTape(null);
    setDashBoost(false);
    setText("d_flare", "--"); setText("d_chaff", "--"); setText("d_gval", "--");
    $("d_gsafe").setAttribute("class", "f-dim");
    renderDashLamps({});
    return;
  }
  const lost = !connected;
  const d = s.data;
  const veh = E(d, "vehicle", "state") || {};
  const fl = veh.flight || {};
  const ins = fl.instruments || {};
  const set = fl.settings || {};
  const fs = fl.state || {};
  const mm = veh.master_mode || {};
  const qt = veh.quantum_travel || {};
  const ast = E(d, "actor", "state") || {};
  const loc = (ast.location || {}).hierarchy || [];
  setTopText("d_loc", loc.map(x => x.display_name).filter(Boolean).join(" › ") || "-----");
  setTopText("d_user", ast.player_name || "-----");
  setTopText("d_bal", fmtMoney(ast.uec_balance));
  setTopText("d_ship", veh.name || veh.class_name || "-----");
  setTopText("d_eta", fmtEta(qt.eta_seconds));
  setTopText("d_dist", fmtDist(qt.remaining_distance_m));
  if (topDirty) { topDirty = false; requestAnimationFrame(updateTopMarquees); }

  const spVal = ins.speed;
  const sp = (spVal === undefined || spVal === null) ? NaN : Number(spVal);
  const spTxt = isNaN(sp) ? "--" : String(Math.round(sp));
  setText("d_speed", spTxt);
  $("d_speed").setAttribute("font-size", spTxt.length >= 4 ? "34" : "44");
  const modeRaw = String(mm.mode || "");
  const nav = modeRaw.indexOf("NAVIGATION") >= 0;
  const spFull = nav ? 1500 : 500;
  const frac = isNaN(sp) ? 0 : Math.max(0, Math.min(1, sp / spFull));
  const need = frac * SPD_TOTAL;
  const xCut = frac >= 0.999 ? 948 : (frac <= 0.001 ? 67 : (need < SPD_DIAG ? 67 + need * (315 - 67) / SPD_DIAG : 315 + (need - SPD_DIAG)));
  $("d_spd_lit").setAttribute("width", frac >= 0.999 ? "900" : String(lcdLitWidth(xCut, 60, 888)));

  const bo = ins.boost || {};
  const res = (bo.reserves === undefined || bo.reserves === null) ? null : Math.max(0, Math.min(1, Number(bo.reserves)));
  setText("d_burn", res === null ? "--%" : Math.round(res * 100) + "%");
  const burnEl = $("d_burn");
  burnEl.setAttribute("class", bo.critical ? "f-danger" : (bo.engaged ? "f-alert" : "f-text"));
  const bfrac = res === null ? 0 : res;
  const burnCut = 153 + bfrac * (965 - 153);
  $("d_burn_lit").setAttribute("width", bfrac >= 0.999 ? "830" : (bfrac <= 0.001 ? "0" : String(lcdLitWidth(burnCut, 150, 815))));

  const qf = ins.quantum_fuel, hf = ins.hydrogen_fuel;
  const q = (qf === undefined || qf === null) ? 0 : Math.max(0, Math.min(1, Number(qf)));
  const h = (hf === undefined || hf === null) ? 0 : Math.max(0, Math.min(1, Number(hf)));
  renderFuelSegs("d_fuel_h", 794, h); renderFuelSegs("d_fuel_q", 929, q);
  setText("d_qfp", (qf === undefined || qf === null) ? "--%" : Math.round(q * 100) + "%");
  setText("d_hfp", (hf === undefined || hf === null) ? "--%" : Math.round(h * 100) + "%");

  renderDashStatuses(veh, fl);

  // altitude ruler + right column readouts
  let alt = null;
  if (ins.altitude !== undefined && ins.altitude !== null) alt = Number(ins.altitude);
  else if (ins.radar_altitude !== undefined && ins.radar_altitude !== null && Number(ins.radar_altitude) < 1e30) alt = Number(ins.radar_altitude);
  setText("d_alt_val", (alt === null || !isFinite(alt)) ? "--" : Math.round(alt).toLocaleString() + "m");
  const vsiVal = ins.vertical_speed_indicator;
  let vsiTxt = "V/S --";
  if (vsiVal !== undefined && vsiVal !== null && isFinite(Number(vsiVal))) {
    const vv = Number(vsiVal);
    vsiTxt = "V/S " + (vv >= 0 ? "+" : "") + vv.toFixed(1) + " m/s";
  }
  setText("d_vsi", vsiTxt);
  renderAltTape(alt);
  const wep = d.weapons || {};
  let flare = null, chaff = null;
  for (const cm of (wep.countermeasures || [])) {
    const typ = String(cm.type || "");
    const amt = Number(cm.amount || 0);
    if (typ.endsWith("DECOY")) flare = (flare === null ? 0 : flare) + amt;
    else if (typ.endsWith("NOISE")) chaff = (chaff === null ? 0 : chaff) + amt;
  }
  setText("d_flare", flare === null ? "--" : String(flare));
  setText("d_chaff", chaff === null ? "--" : String(chaff));
  const gm = ins.g_meter || {};
  setText("d_gval", (gm.current === undefined || gm.current === null) ? "--" : Number(gm.current).toFixed(1) + "G");
  $("d_gsafe").setAttribute("class", avActive(set.ifcs_g_safe) ? "f-text" : "f-dim");

  renderDashLamps(veh.annunciators || {});
  setDashBoost(lost);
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
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => {
    topDirty = true;
    if (lastSnap) render(lastSnap);
    requestAnimationFrame(updateTopMarquees);
  }).catch(() => {});
}
window.addEventListener("resize", () => { topDirty = true; requestAnimationFrame(updateTopMarquees); });
</script>
</body>
</html>
"""
