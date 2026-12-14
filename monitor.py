#!/usr/bin/env python3
"""
AliceLabs System Monitor — Hacker Edition
Panel de monitoreo de recursos PC con estética terminal.
Marca: AliceLabs LLC · eddyflores

Uso:
  pip install psutil
  python monitor.py
  → abre http://localhost:7777 en tu navegador
"""
import psutil, json, time, os, platform, socket
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

PORT = 7777

def get_stats():
    """Collect all system metrics."""
    cpu_percent = psutil.cpu_percent(interval=0.5, percpu=True)
    cpu_freq = psutil.cpu_freq()
    ram = psutil.virtual_memory()
    swap = psutil.swap_memory()
    disks = []
    for part in psutil.disk_partitions(all=False):
        if os.name == 'nt' and ('cdrom' in part.opts or part.fstype == ''):
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
            disks.append({
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
            })
        except: pass
    net = psutil.net_io_counters()
    net_speed = getattr(get_stats, '_last_net', None)
    if net_speed:
        sent_speed = (net.bytes_sent - net_speed.bytes_sent) / max(1, time.time() - get_stats._last_time)
        recv_speed = (net.bytes_recv - net_speed.bytes_recv) / max(1, time.time() - get_stats._last_time)
    else:
        sent_speed = recv_speed = 0
    get_stats._last_net = net
    get_stats._last_time = time.time()
    
    temps = []
    try:
        for name, entries in psutil.sensors_temperatures().items():
            for entry in entries:
                temps.append({"label": entry.label or name, "current": entry.current, "high": entry.high})
    except: pass
    
    battery = None
    try:
        bat = psutil.sensors_battery()
        if bat:
            battery = {"percent": bat.percent, "plugged": bat.power_plugged, "secsleft": bat.secsleft}
    except: pass
    
    boot_time = datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S")
    uptime_secs = int(time.time() - psutil.boot_time())
    uptime_h = uptime_secs // 3600
    uptime_m = (uptime_secs % 3600) // 60
    uptime_s = uptime_secs % 60
    
    # Top processes
    procs = []
    for p in sorted(psutil.process_iter(['pid','name','cpu_percent','memory_percent','memory_info']), 
                     key=lambda x: x.info.get('cpu_percent',0) or 0, reverse=True)[:12]:
        try:
            mi = p.info.get('memory_info')
            procs.append({
                "pid": p.info['pid'],
                "name": p.info['name'][:25],
                "cpu": round(p.info.get('cpu_percent',0) or 0, 1),
                "mem": round(p.info.get('memory_percent',0) or 0, 1),
                "rss": mi.rss if mi else 0,
            })
        except: pass
    
    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": platform.python_version(),
        "cpu": {
            "cores": psutil.cpu_count(logical=False) or psutil.cpu_count(),
            "threads": psutil.cpu_count(),
            "percent_per_core": cpu_percent,
            "percent_total": sum(cpu_percent) / len(cpu_percent) if cpu_percent else 0,
            "freq_mhz": cpu_freq.current if cpu_freq else 0,
            "freq_max": cpu_freq.max if cpu_freq else 0,
        },
        "ram": {
            "total": ram.total,
            "used": ram.used,
            "available": ram.available,
            "percent": ram.percent,
            "cached": getattr(ram, 'cached', 0),
        },
        "swap": {"total": swap.total, "used": swap.used, "percent": swap.percent},
        "disks": disks,
        "network": {
            "sent": net.bytes_sent,
            "recv": net.bytes_recv,
            "sent_speed": sent_speed,
            "recv_speed": recv_speed,
        },
        "temps": temps,
        "battery": battery,
        "boot_time": boot_time,
        "uptime": f"{uptime_h:02d}:{uptime_m:02d}:{uptime_s:02d}",
        "processes": procs,
        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
    }

HTML = '''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AliceLabs Monitor — eddyflores</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700;800&family=Share+Tech+Mono&display=swap');

* { margin:0; padding:0; box-sizing:border-box; }
body {
  background: #000;
  color: #0f0;
  font-family: 'JetBrains Mono', 'Share Tech Mono', monospace;
  overflow-x: hidden;
  min-height: 100vh;
  cursor: default;
}
/* Scanline overlay */
body::before {
  content: '';
  position: fixed; inset: 0;
  background: repeating-linear-gradient(0deg, rgba(0,255,0,0.03) 0px, rgba(0,255,0,0.03) 1px, transparent 1px, transparent 3px);
  pointer-events: none; z-index: 9999;
}
/* CRT glow */
body::after {
  content: '';
  position: fixed; inset: 0;
  background: radial-gradient(circle at center, transparent 50%, rgba(0,0,0,0.4) 100%);
  pointer-events: none; z-index: 9998;
}

.header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 12px 24px;
  border-bottom: 1px solid #0f02;
  background: rgba(0,20,0,0.5);
}
.header h1 {
  font-size: 20px; font-weight: 800; letter-spacing: 2px;
  color: #0f0; text-shadow: 0 0 10px #0f0, 0 0 20px #0f08;
}
.header .brand {
  font-size: 11px; color: #0f08; letter-spacing: 1px;
}
.header .brand span { color: #0ff; text-shadow: 0 0 5px #0ff; }

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
  gap: 12px; padding: 16px;
}
.panel {
  background: rgba(0,15,0,0.6);
  border: 1px solid rgba(0,255,0,0.15);
  border-radius: 4px;
  padding: 14px;
  position: relative;
}
.panel::before {
  content: attr(data-title);
  position: absolute; top: -8px; left: 12px;
  background: #000; padding: 0 6px;
  font-size: 10px; color: #0f08; letter-spacing: 1px;
}
.metric-row {
  display: flex; justify-content: space-between; align-items: center;
  margin: 6px 0; font-size: 12px;
}
.metric-label { color: #0f08; }
.metric-value { color: #0f0; font-weight: 700; text-shadow: 0 0 5px #0f06; }
.metric-value.warn { color: #ff0; text-shadow: 0 0 5px #ff06; }
.metric-value.crit { color: #f00; text-shadow: 0 0 5px #f06; }

.bar {
  height: 14px; background: rgba(0,255,0,0.05); border: 1px solid rgba(0,255,0,0.1);
  border-radius: 2px; overflow: hidden; margin: 4px 0;
}
.bar-fill {
  height: 100%; background: linear-gradient(90deg, #0f0, #0f08);
  transition: width 0.3s ease; box-shadow: 0 0 8px #0f04;
}
.bar-fill.warn { background: linear-gradient(90deg, #ff0, #ff04); box-shadow: 0 0 8px #ff04; }
.bar-fill.crit { background: linear-gradient(90deg, #f00, #f04); box-shadow: 0 0 8px #f04; }

.core-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(40px, 1fr)); gap: 3px; margin: 6px 0;
}
.core {
  font-size: 9px; text-align: center; padding: 2px;
  background: rgba(0,255,0,0.05); border-radius: 2px;
}
.proc-table {
  width: 100%; font-size: 11px; border-collapse: collapse;
}
.proc-table th {
  text-align: left; color: #0f08; padding: 3px 6px; border-bottom: 1px solid rgba(0,255,0,0.1);
  font-size: 10px;
}
.proc-table td {
  padding: 3px 6px; border-bottom: 1px solid rgba(0,255,0,0.03);
}
.proc-table tr:hover td { background: rgba(0,255,0,0.05); }

.footer {
  text-align: center; padding: 12px; font-size: 10px; color: #0f04;
  border-top: 1px solid rgba(0,255,0,0.05);
}
.footer .sig { color: #0ff4; }

#clock { color: #0ff; font-weight: 700; text-shadow: 0 0 8px #0ff; }
</style>
</head>
<body>

<div class="header">
  <div>
    <h1>⟨ ALICELABS // SYSTEM_MONITOR ⟩</h1>
    <div class="brand">operator: <span>eddyflores</span> · host: <span id="hostname">...</span> · uptime: <span id="uptime">...</span></div>
  </div>
  <div id="clock">--:--:--</div>
</div>

<div class="grid">
  <!-- CPU -->
  <div class="panel" data-title="// CPU">
    <div class="metric-row"><span class="metric-label">TOTAL</span><span class="metric-value" id="cpu-total">0%</span></div>
    <div class="bar"><div class="bar-fill" id="cpu-bar" style="width:0%"></div></div>
    <div class="metric-row"><span class="metric-label">FREQ</span><span class="metric-value" id="cpu-freq">0 MHz</span></div>
    <div class="metric-row"><span class="metric-label">CORES/THREADS</span><span class="metric-value" id="cpu-cores">0/0</span></div>
    <div class="core-grid" id="cpu-cores-grid"></div>
  </div>

  <!-- RAM -->
  <div class="panel" data-title="// MEMORY">
    <div class="metric-row"><span class="metric-label">RAM</span><span class="metric-value" id="ram-percent">0%</span></div>
    <div class="bar"><div class="bar-fill" id="ram-bar" style="width:0%"></div></div>
    <div class="metric-row"><span class="metric-label">USED</span><span class="metric-value" id="ram-used">0 GB</span></div>
    <div class="metric-row"><span class="metric-label">TOTAL</span><span class="metric-value" id="ram-total">0 GB</span></div>
    <div class="metric-row"><span class="metric-label">AVAILABLE</span><span class="metric-value" id="ram-avail">0 GB</span></div>
    <div style="margin-top:8px"></div>
    <div class="metric-row"><span class="metric-label">SWAP</span><span class="metric-value" id="swap-percent">0%</span></div>
    <div class="bar"><div class="bar-fill" id="swap-bar" style="width:0%"></div></div>
  </div>

  <!-- NETWORK -->
  <div class="panel" data-title="// NETWORK">
    <div class="metric-row"><span class="metric-label">↑ UPLOAD</span><span class="metric-value" id="net-up">0 B/s</span></div>
    <div class="metric-row"><span class="metric-label">↓ DOWNLOAD</span><span class="metric-value" id="net-down">0 B/s</span></div>
    <div class="metric-row"><span class="metric-label">TOTAL SENT</span><span class="metric-value" id="net-total-sent">0 MB</span></div>
    <div class="metric-row"><span class="metric-label">TOTAL RECV</span><span class="metric-value" id="net-total-recv">0 MB</span></div>
  </div>

  <!-- DISKS -->
  <div class="panel" data-title="// STORAGE">
    <div id="disks"></div>
  </div>

  <!-- SYSTEM INFO -->
  <div class="panel" data-title="// SYSTEM">
    <div class="metric-row"><span class="metric-label">OS</span><span class="metric-value" id="sys-os">...</span></div>
    <div class="metric-row"><span class="metric-label">ARCH</span><span class="metric-value" id="sys-arch">...</span></div>
    <div class="metric-row"><span class="metric-label">HOSTNAME</span><span class="metric-value" id="sys-host">...</span></div>
    <div class="metric-row"><span class="metric-label">BOOT</span><span class="metric-value" id="sys-boot">...</span></div>
    <div class="metric-row"><span class="metric-label">PYTHON</span><span class="metric-value" id="sys-python">...</span></div>
    <div id="battery-div" style="display:none">
      <div class="metric-row"><span class="metric-label">BATTERY</span><span class="metric-value" id="bat">...</span></div>
    </div>
    <div id="temps-div" style="display:none;margin-top:6px">
      <div class="metric-label" style="margin-bottom:3px">TEMPERATURES</div>
      <div id="temps"></div>
    </div>
  </div>

  <!-- PROCESSES -->
  <div class="panel" data-title="// PROCESSES (top 12)" style="grid-column: span 2">
    <table class="proc-table">
      <thead><tr><th>PID</th><th>NAME</th><th>CPU%</th><th>MEM%</th><th>RSS</th></tr></thead>
      <tbody id="proc-body"></tbody>
    </table>
  </div>
</div>

<div class="footer">
  ALICELABS LLC · SYSTEM MONITOR v1.0 · <span class="sig">eddyflores</span> · {timestamp}
</div>

<script>
function fmt_bytes(b) {
  if (b < 1024) return b.toFixed(0) + ' B';
  if (b < 1048576) return (b/1024).toFixed(1) + ' KB';
  if (b < 1073741824) return (b/1048576).toFixed(1) + ' MB';
  return (b/1073741824).toFixed(2) + ' GB';
}
function fmt_speed(b) {
  if (b < 1024) return b.toFixed(0) + ' B/s';
  if (b < 1048576) return (b/1024).toFixed(1) + ' KB/s';
  return (b/1048576).toFixed(1) + ' MB/s';
}
function set_bar(id, percent) {
  const bar = document.getElementById(id);
  bar.style.width = percent + '%';
  bar.className = 'bar-fill' + (percent > 90 ? ' crit' : percent > 70 ? ' warn' : '');
}
function set_val(id, val, warn=70, crit=90) {
  const el = document.getElementById(id);
  el.textContent = val;
  el.className = 'metric-value';
}

async function update() {
  try {
    const r = await fetch('/api');
    const d = await r.json();
    
    // CPU
    set_val('cpu-total', d.cpu.percent_total.toFixed(1) + '%');
    set_bar('cpu-bar', d.cpu.percent_total);
    document.getElementById('cpu-freq').textContent = d.cpu.freq_mhz + ' MHz';
    document.getElementById('cpu-cores').textContent = d.cpu.cores + '/' + d.cpu.threads;
    const grid = document.getElementById('cpu-cores-grid');
    grid.innerHTML = d.cpu.percent_per_core.map((p,i) => 
      `<div class="core" style="color:${p>80?'#f00':p>60?'#ff0':'#0f0'}">${p.toFixed(0)}</div>`
    ).join('');
    
    // RAM
    set_val('ram-percent', d.ram.percent.toFixed(1) + '%');
    set_bar('ram-bar', d.ram.percent);
    document.getElementById('ram-used').textContent = fmt_bytes(d.ram.used);
    document.getElementById('ram-total').textContent = fmt_bytes(d.ram.total);
    document.getElementById('ram-avail').textContent = fmt_bytes(d.ram.available);
    set_val('swap-percent', d.swap.percent.toFixed(1) + '%');
    set_bar('swap-bar', d.swap.percent);
    
    // Network
    document.getElementById('net-up').textContent = fmt_speed(d.network.sent_speed);
    document.getElementById('net-down').textContent = fmt_speed(d.network.recv_speed);
    document.getElementById('net-total-sent').textContent = fmt_bytes(d.network.sent);
    document.getElementById('net-total-recv').textContent = fmt_bytes(d.network.recv);
    
    // Disks
    document.getElementById('disks').innerHTML = d.disks.map(dk => `
      <div class="metric-row"><span class="metric-label">${dk.mountpoint}</span><span class="metric-value">${dk.percent.toFixed(0)}%</span></div>
      <div class="bar"><div class="bar-fill ${dk.percent>90?'crit':dk.percent>70?'warn':''}" style="width:${dk.percent}%"></div></div>
      <div class="metric-row" style="font-size:10px;color:#0f04"><span>${fmt_bytes(dk.used)} / ${fmt_bytes(dk.total)}</span></div>
    `).join('');
    
    // System
    document.getElementById('sys-os').textContent = d.os;
    document.getElementById('sys-arch').textContent = d.arch;
    document.getElementById('sys-host').textContent = d.hostname;
    document.getElementById('sys-boot').textContent = d.boot_time;
    document.getElementById('sys-python').textContent = d.python;
    document.getElementById('hostname').textContent = d.hostname;
    document.getElementById('uptime').textContent = d.uptime;
    
    if (d.battery) {
      document.getElementById('battery-div').style.display = 'block';
      document.getElementById('bat').textContent = d.battery.percent.toFixed(0) + '% ' + (d.battery.plugged ? '⚡' : '🔋');
    }
    if (d.temps && d.temps.length) {
      document.getElementById('temps-div').style.display = 'block';
      document.getElementById('temps').innerHTML = d.temps.map(t => 
        `<div class="metric-row"><span class="metric-label">${t.label}</span><span class="metric-value">${t.current.toFixed(0)}°C</span></div>`
      ).join('');
    }
    
    // Processes
    document.getElementById('proc-body').innerHTML = d.processes.map(p => 
      `<tr><td>${p.pid}</td><td>${p.name}</td><td style="color:${p.cpu>50?'#f00':p.cpu>20?'#ff0':'#0f0'}">${p.cpu}</td><td>${p.mem}</td><td style="font-size:10px">${fmt_bytes(p.rss)}</td></tr>`
    ).join('');
    
    // Clock
    document.getElementById('clock').textContent = d.timestamp;
  } catch(e) { console.error(e); }
}
setInterval(update, 1000);
update();
</script>
</body>
</html>'''

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/api':
            data = json.dumps(get_stats()).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(data)
        elif self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML.encode())
        else:
            self.send_response(404)
            self.end_headers()
    def log_message(self, format, *args): pass

if __name__ == '__main__':
    print("""
╔══════════════════════════════════════════════╗
║   ALICELABS SYSTEM MONITOR — Hacker Edition  ║
║   operator: eddyflores                       ║
╚══════════════════════════════════════════════╝
""")
    print(f"→ http://localhost:{PORT}")
    print("→ Ctrl+C para detener\n")
    
    # Init network speed tracking
    get_stats._last_net = psutil.net_io_counters()
    get_stats._last_time = time.time()
    
    server = HTTPServer(('127.0.0.1', PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n■ Monitor detenido.")
