#!/usr/bin/env python3
"""
AliceLabs System Monitor — Terminal Edition
Dashboard de recursos PC directo en CMD/PowerShell.
Marca: AliceLabs LLC · operator: eddyflores

Uso:
  pip install psutil rich
  python monitor.py
  → se abre en la terminal, Ctrl+C para salir
"""
import psutil, time, os, platform, socket, shutil
from datetime import datetime
from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich.live import Live
from rich.bar import Bar
from rich.columns import Columns
from rich import box

console = Console()

def fmt_bytes(b):
    if b < 1024: return f"{b:.0f}B"
    if b < 1048576: return f"{b/1024:.1f}KB"
    if b < 1073741824: return f"{b/1048576:.1f}MB"
    return f"{b/1073741824:.2f}GB"

def fmt_speed(b):
    if b < 1024: return f"{b:.0f}B/s"
    if b < 1048576: return f"{b/1024:.1f}KB/s"
    return f"{b/1048576:.1f}MB/s"

def color_pct(pct):
    """Color based on percentage: green < 60, yellow < 80, red >= 80"""
    if pct >= 80: return "bold red"
    if pct >= 60: return "bold yellow"
    return "bold green"

def make_bar(pct, width=20):
    """ASCII bar with color."""
    filled = int(pct / 100 * width)
    color = "red" if pct >= 80 else "yellow" if pct >= 60 else "green"
    bar_str = "█" * filled + "░" * (width - filled)
    return Text(bar_str, style=color)

def build_dashboard(stats, term_width):
    """Build the full dashboard layout."""
    # Header
    header = Text()
    header.append("╔══════════════════════════════════════════════════════════════╗\n", style="green")
    header.append("║   ", style="green")
    header.append("ALICELABS // SYSTEM_MONITOR", style="bold cyan")
    header.append("   ·   operator: ", style="green")
    header.append("eddyflores", style="bold yellow")
    header.append("   ║\n", style="green")
    header.append("╚══════════════════════════════════════════════════════════════╝", style="green")

    # CPU panel
    cpu_table = Table(show_header=True, header_style="bold green", box=box.SIMPLE, expand=True)
    cpu_table.add_column("CORE", style="green", width=6)
    cpu_table.add_column("USAGE", style="green", width=10)
    
    cores = stats["cpu"]["percent_per_core"]
    for i, pct in enumerate(cores):
        cpu_table.add_row(f"C{i}", f"[{color_pct(pct)}]{pct:.0f}%[/{color_pct(pct)}]")
    
    cpu_info = Table(show_header=False, box=None, expand=True)
    cpu_info.add_row("Total", f"[{color_pct(stats['cpu']['percent_total'])}]{stats['cpu']['percent_total']:.1f}%")
    cpu_info.add_row("Cores/Threads", f"[green]{stats['cpu']['cores']}/{stats['cpu']['threads']}[/]")
    cpu_info.add_row("Freq", f"[green]{stats['cpu']['freq_mhz']:.0f} MHz[/]")
    cpu_info.add_row(make_bar(stats['cpu']['percent_total']))

    cpu_panel = Panel(
        Group(cpu_info, Text(""), cpu_table),
        title="[bold green]// CPU",
        border_style="green",
        box=box.ROUNDED,
    )

    # Memory panel
    ram_table = Table(show_header=False, box=None, expand=True)
    ram_table.add_row("RAM", f"[{color_pct(stats['ram']['percent'])}]{stats['ram']['percent']:.1f}%[/]")
    ram_table.add_row(make_bar(stats['ram']['percent']))
    ram_table.add_row("Used", f"[green]{fmt_bytes(stats['ram']['used'])}[/]")
    ram_table.add_row("Total", f"[green]{fmt_bytes(stats['ram']['total'])}[/]")
    ram_table.add_row("Avail", f"[green]{fmt_bytes(stats['ram']['available'])}[/]")
    ram_table.add_row(Text(""))
    ram_table.add_row("SWAP", f"[{color_pct(stats['swap']['percent'])}]{stats['swap']['percent']:.1f}%[/]")
    ram_table.add_row(make_bar(stats['swap']['percent']))

    ram_panel = Panel(
        ram_table,
        title="[bold green]// MEMORY",
        border_style="green",
        box=box.ROUNDED,
    )

    # Network panel
    net_table = Table(show_header=False, box=None, expand=True)
    net_table.add_row("↑ Upload", f"[cyan]{fmt_speed(stats['network']['sent_speed'])}[/]")
    net_table.add_row("↓ Download", f"[cyan]{fmt_speed(stats['network']['recv_speed'])}[/]")
    net_table.add_row(Text(""))
    net_table.add_row("Total ↑", f"[green]{fmt_bytes(stats['network']['sent'])}[/]")
    net_table.add_row("Total ↓", f"[green]{fmt_bytes(stats['network']['recv'])}[/]")

    net_panel = Panel(
        net_table,
        title="[bold green]// NETWORK",
        border_style="green",
        box=box.ROUNDED,
    )

    # Disk panel
    disk_table = Table(show_header=False, box=None, expand=True)
    for dk in stats["disks"][:4]:
        disk_table.add_row(f"{dk['mountpoint'][:20]}", f"[{color_pct(dk['percent'])}]{dk['percent']:.0f}%[/]")
        disk_table.add_row(make_bar(dk['percent']))
        disk_table.add_row(f"  {fmt_bytes(dk['used'])}/{fmt_bytes(dk['total'])}", style="dim green")
    
    disk_panel = Panel(
        disk_table,
        title="[bold green]// STORAGE",
        border_style="green",
        box=box.ROUNDED,
    )

    # System info panel
    sys_table = Table(show_header=False, box=None, expand=True)
    sys_table.add_row("Host", f"[green]{stats['hostname']}[/]")
    sys_table.add_row("OS", f"[green]{stats['os']}[/]")
    sys_table.add_row("Arch", f"[green]{stats['arch']}[/]")
    sys_table.add_row("Uptime", f"[green]{stats['uptime']}[/]")
    sys_table.add_row("Boot", f"[green]{stats['boot_time'][11:]}[/]")
    if stats.get("battery"):
        bat = stats["battery"]
        sys_table.add_row("Battery", f"[{'yellow' if bat['percent'] < 20 else 'green'}]{bat['percent']:.0f}% {'⚡' if bat['plugged'] else '🔋'}[/]")
    if stats.get("temps"):
        for t in stats["temps"][:3]:
            sys_table.add_row(t["label"][:12], f"[{'red' if t['current'] > 70 else 'green'}]{t['current']:.0f}°C[/]")

    sys_panel = Panel(
        sys_table,
        title="[bold green]// SYSTEM",
        border_style="green",
        box=box.ROUNDED,
    )

    # Process table
    proc_table = Table(show_header=True, header_style="bold green", box=box.SIMPLE, expand=True)
    proc_table.add_column("PID", style="green", width=7)
    proc_table.add_column("NAME", style="green", width=20)
    proc_table.add_column("CPU%", width=7)
    proc_table.add_column("MEM%", width=7)
    proc_table.add_column("RSS", style="green", width=10)
    
    for p in stats["processes"]:
        proc_table.add_row(
            str(p["pid"]),
            p["name"][:18],
            f"[{color_pct(p['cpu'])}]{p['cpu']}[/]",
            f"[{color_pct(p['mem'])}]{p['mem']}[/]",
            fmt_bytes(p["rss"]),
        )
    
    proc_panel = Panel(
        proc_table,
        title="[bold green]// PROCESSES (top 12)",
        border_style="green",
        box=box.ROUNDED,
    )

    # Top row: CPU | MEM | NET | DISK
    top_row = Columns([cpu_panel, ram_panel, net_panel, disk_panel], expand=True, equal=True)
    
    # Bottom row: SYSTEM | PROCESSES
    bottom_row = Columns([sys_panel, proc_panel], expand=True, equal=False)
    
    # Footer
    footer = Text()
    footer.append(f"\n[ {stats['timestamp']} ]", style="dim green")
    footer.append("  ·  ALICELABS LLC  ·  ", style="green")
    footer.append("eddyflores", style="bold cyan")
    footer.append("  ·  Ctrl+C to exit", style="dim green")

    return Group(header, Text(""), top_row, Text(""), bottom_row, footer)


def get_stats():
    """Collect system metrics."""
    cpu_percent = psutil.cpu_percent(interval=0.3, percpu=True)
    cpu_freq = psutil.cpu_freq()
    ram = psutil.virtual_memory()
    swap = psutil.swap_memory()
    
    disks = []
    for part in psutil.disk_partitions(all=False):
        if os.name == 'nt' and ('cdrom' in part.opts or part.fstype == ''):
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
            disks.append({"mountpoint": part.mountpoint, "total": usage.total, "used": usage.used, "percent": usage.percent})
        except: pass
    
    net = psutil.net_io_counters()
    if hasattr(get_stats, '_last_net'):
        dt = max(0.1, time.time() - get_stats._last_time)
        sent_speed = (net.bytes_sent - get_stats._last_net.bytes_sent) / dt
        recv_speed = (net.bytes_recv - get_stats._last_net.bytes_recv) / dt
    else:
        sent_speed = recv_speed = 0
    get_stats._last_net = net
    get_stats._last_time = time.time()
    
    temps = []
    try:
        for name, entries in psutil.sensors_temperatures().items():
            for entry in entries:
                temps.append({"label": entry.label or name, "current": entry.current})
    except: pass
    
    battery = None
    try:
        bat = psutil.sensors_battery()
        if bat: battery = {"percent": bat.percent, "plugged": bat.power_plugged}
    except: pass
    
    uptime_secs = int(time.time() - psutil.boot_time())
    uptime = f"{uptime_secs//3600:02d}:{(uptime_secs%3600)//60:02d}:{uptime_secs%60:02d}"
    
    procs = []
    for p in sorted(psutil.process_iter(['pid','name','cpu_percent','memory_percent','memory_info']),
                     key=lambda x: x.info.get('cpu_percent',0) or 0, reverse=True)[:12]:
        try:
            mi = p.info.get('memory_info')
            procs.append({"pid":p.info['pid'], "name":p.info['name'][:25], "cpu":round(p.info.get('cpu_percent',0) or 0,1),
                          "mem":round(p.info.get('memory_percent',0) or 0,1), "rss":mi.rss if mi else 0})
        except: pass
    
    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "cpu": {"cores": psutil.cpu_count(logical=False) or psutil.cpu_count(), "threads": psutil.cpu_count(),
                "percent_per_core": cpu_percent, "percent_total": sum(cpu_percent)/len(cpu_percent) if cpu_percent else 0,
                "freq_mhz": cpu_freq.current if cpu_freq else 0},
        "ram": {"total": ram.total, "used": ram.used, "available": ram.available, "percent": ram.percent},
        "swap": {"total": swap.total, "used": swap.used, "percent": swap.percent},
        "disks": disks,
        "network": {"sent": net.bytes_sent, "recv": net.bytes_recv, "sent_speed": sent_speed, "recv_speed": recv_speed},
        "temps": temps, "battery": battery,
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
        "uptime": uptime, "processes": procs,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    }


def main():
    console.clear()
    console.print("[bold green]Initializing AliceLabs System Monitor...[/]", style="green")
    time.sleep(0.5)
    
    # Initialize network tracking
    get_stats._last_net = psutil.net_io_counters()
    get_stats._last_time = time.time()
    
    term_width = shutil.get_terminal_size().columns
    
    with Live(console=console, refresh_per_second=1, screen=True) as live:
        try:
            while True:
                stats = get_stats()
                term_width = shutil.get_terminal_size().columns
                dashboard = build_dashboard(stats, term_width)
                live.update(dashboard)
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    
    console.clear()
    console.print("[bold green]■ AliceLabs Monitor — detenido.[/]")
    console.print("[dim green]eddyflores · AliceLabs LLC[/]")


if __name__ == "__main__":
    main()
