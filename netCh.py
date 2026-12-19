#!/usr/bin/env python3
# Library imports
import sys
import os
import re
import time
import select
import tty
import termios
import subprocess
import argparse
from pathlib import Path

# ---------- Colors & Formatting ----------
RED = "\033[0;31m"
YELLOW = "\033[0;33m"
GREEN = "\033[0;32m"
CYAN = "\033[0;36m"
BOLD = "\033[1m"
RESET = "\033[0m" #very imp

# ---------- Thresholds ----------
LAT_GOOD, LAT_OK = 50, 100
LVL_GOOD, LVL_OK = -50, -70
LINK_GOOD, LINK_OK = 50, 30

HISTORY_SIZE = 20
SPARK_CHARS = ["▁", "▂", "▃", "▄", "▅", "▆", "▇", "█"]

BANNER = r""" _   _     __     ____ _               _    
| \ | | ___| |_  / ___| |__   ___  ___| | __
|  \| |/ _ \ __|| |   | '_ \ / _ \/ __| |/ /
| |\  |  __/ |_ | |___| | | |  __/ (__|   < 
|_| \_|\___|\__| \____|_| |_|\___|\___|_|\_\_
----------------------------------------------------
"""

# Functions--------------------------
# 1. color_for() assigns color based on if the number is good for that stat or not
def color_for(value: float, higher_is_better: bool, good: float, ok: float) -> str:
    if higher_is_better: #normal
        if value >= good:
            return GREEN
        elif value >= ok:
            return YELLOW
        return RED

    else: #inversed
        if value <= good:
            return GREEN
        elif value <= ok:
            return YELLOW
        return RED

# 2. get_wireless_stats() reads /proc/net/wireless for net stats
def get_wireless_stats():
    path = Path("/proc/net/wireless")
    if not path.exists():#Prob not linux then
        return None, None, None

    try:
        with path.open("r") as f:
            for line in f:
                if "wlan" in line or ":" in line:
                    parts = line.split()
                    if len(parts) >= 5 and not parts[0].startswith("Inter"):
                        # Typical format: interface: status link level noise
                        link = parts[2].rstrip(".")
                        level = parts[3].rstrip(".")
                        noise = parts[4]
                        return link, level, noise
    except Exception:
        pass
    return None, None, None

# 3. ping_host() pings the given website and gives latency
def ping_host(target: str):
    try:
        # ping -c 1 -W 1 <target>
        res = subprocess.run(
            ["ping", "-c", "1", "-W", "1", target],
            capture_output=True,
            text=True,
            timeout=2
        )
        if res.returncode == 0:
            match = re.search(r"time=([0-9.]+)\s*ms", res.stdout)
            if match:
                ms_float = float(match.group(1))
                return f"{match.group(1)} ms", ms_float
    except (subprocess.TimeoutExpired, Exception):
        pass
    return None, None

# 4. build_chart() makes the bar chart
def build_chart(history):
    v_min, v_max = min(history), max(history)
    v_range = v_max - v_min
    if v_range <= 0:
        v_range = 1.0

    line = ""
    for v in history:
        idx = int((v - v_min) * 7 / v_range)
        idx = max(0, min(7, idx))
        c = color_for(v, False, LAT_GOOD, LAT_OK)
        line += f"{c}{SPARK_CHARS[idx]}{RESET}"

    return f"{line}\n   {GREEN}low{RESET} {v_min:.0f} ms   {RED}high{RESET} {v_max:.0f} ms"

# 5. Checks for input (for now 'q' for quit)
def check_keypress():
    dr, _, _ = select.select([sys.stdin], [], [], 1.0)
    if dr:
        key = sys.stdin.read(1)
        return key.lower() == "q"
    return False

#-------------------------main------------------------------
def main():
    parser = argparse.ArgumentParser(description="Live terminal network monitor")
    parser.add_argument("-t", "--target", default="steampowered.com", help="Target host to ping")
    #should add user input soon
    args = parser.parse_args()

    site = args.target
    latency_history = []

    # Hide cursor and clear screen
    sys.stdout.write("\033[?25l\033[2J")
    
    #Printing static things (NetCheck and site name)
    header = f"{BANNER}Monitoring: {site}\n\n"
    sys.stdout.write(f"\033[1;1H{header}")
    sys.stdout.flush()

    # Number of lines the header occupies
    header_lines = len(header.splitlines())

    # Set terminal to raw mode to capture 'q' without pressing Enter
    fd = sys.stdin.fileno()
    old_attr = termios.tcgetattr(fd)

    try:
        tty.setcbreak(fd)
        while True:
            link, level, noise = get_wireless_stats()
            out = [f"{BOLD}WiFi Status:{RESET}"]

            # Link status
            if link and link.replace("-", "").isdigit():
                link_num = float(link)
                out.append(f"Link : {color_for(link_num, True, LINK_GOOD, LINK_OK)}{link}{RESET}")
            else:
                out.append(f"Link : {link if link else 'N/A'}")

            # Signal Level
            if level and level.replace("-", "").isdigit():
                lvl_num = float(level)
                out.append(f"Level: {color_for(lvl_num, True, LVL_GOOD, LVL_OK)}{level}{RESET}")
            else:
                out.append(f"Level: {level if level else 'N/A'}")

            # Noise
            if noise == "-256":
                out.append("Noise: Unsupported") #almost always
            else:
                out.append(f"Noise: {noise if noise else 'N/A'}")

            out.append("")

            # Latency
            ping_str, ping_ms = ping_host(site)
            if ping_str:
                lat_color = color_for(ping_ms, False, LAT_GOOD, LAT_OK)
                out.append(f"Latency: {lat_color}{ping_str}{RESET}")
                latency_history.append(ping_ms)
            else:
                out.append(f"Latency: {RED}Timeout{RESET}")
                latency_history.append(float(LAT_OK * 2))

            if len(latency_history) > HISTORY_SIZE:
                latency_history.pop(0)

            out.append("")

            # Lag Chart
            if len(latency_history) >= 5:
                out.append(f"{CYAN}Lag chart (last {len(latency_history)} pings):{RESET}")
                out.append(build_chart(latency_history))
                out.append("")

            out.append("Press q to quit.\n")

            # Jump below the header (\033[<row>;<col>H) and clear rest of screen (\033[J)
            sys.stdout.write(f"\033[{header_lines + 1};1H\033[J")
            sys.stdout.write("\n".join(out))
            sys.stdout.flush()

            if check_keypress():
                break

    finally: # Restore terminal settings and unhide cursor
        termios.tcsetattr(fd, termios.TCSADRAIN, old_attr)
        sys.stdout.write("\033[?25h\n")
        sys.stdout.flush()

if __name__ == "__main__":
    main()
