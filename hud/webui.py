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
