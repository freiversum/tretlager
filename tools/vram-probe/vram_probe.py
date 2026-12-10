#!/usr/bin/env python3
"""Measure how much video memory Zwift needs, with and without its video clips.

    vram_probe.py log [-i 2] [-o vram.csv]   # one CSV line per interval until Ctrl+C
    vram_probe.py fill 1024                  # occupy 1024 MiB on the NVIDIA card until Ctrl+C
    vram_probe.py summary vram.csv           # peak and average of a log

`log` reads NVIDIA cards through nvidia-smi (also the NVENC session count, which shows whether
Zwift's clip recording is running) and AMD cards through sysfs. `fill` allocates memory through the
CUDA driver library (libcuda.so.1, part of the NVIDIA driver) to make a 4 GB card behave like a
smaller one. Run everything on the host, not inside the Flatpak. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

NV_FIELDS = ["memory.used", "memory.total", "utilization.gpu",
             "encoder.stats.sessionCount", "encoder.stats.averageFps"]
COLUMNS = ["time", "gpu", "used_mib", "total_mib", "util_pct", "nvenc_sessions", "nvenc_fps",
           "top_process", "top_process_mib"]


def nvidia_rows() -> list[dict]:
    if not shutil.which("nvidia-smi"):
        return []
    out = subprocess.run(["nvidia-smi", "--query-gpu=index,name," + ",".join(NV_FIELDS),
                          "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        return []
    top = nvidia_top_process()
    rows = []
    for line in out.stdout.strip().splitlines():
        idx, name, used, total, util, sessions, fps = [p.strip() for p in line.split(",")]
        proc, mib = top.get(idx, ("", ""))
        rows.append({"gpu": f"{idx}:{name}", "used_mib": used, "total_mib": total,
                     "util_pct": util, "nvenc_sessions": sessions, "nvenc_fps": fps,
                     "top_process": proc, "top_process_mib": mib})
    return rows


def nvidia_top_process() -> dict[str, tuple[str, str]]:
    """Largest process per GPU from `nvidia-smi pmon` (lists graphics processes too, unlike
    --query-compute-apps)."""
    out = subprocess.run(["nvidia-smi", "pmon", "-c", "1", "-s", "m"],
                         capture_output=True, text=True, timeout=10)
    top: dict[str, tuple[str, str]] = {}
    for line in out.stdout.splitlines():
        if line.startswith("#"):
            continue
        parts = line.split()
        # gpu pid type fb [ccpm] command
        if len(parts) < 5 or not parts[3].isdigit():
            continue
        gpu, fb, command = parts[0], int(parts[3]), parts[-1]
        if gpu not in top or fb > int(top[gpu][1]):
            top[gpu] = (command, str(fb))
    return top


def amd_rows() -> list[dict]:
    rows = []
    for dev in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
        used, total = dev / "mem_info_vram_used", dev / "mem_info_vram_total"
        if not (used.exists() and total.exists()):
            continue
        busy = dev / "gpu_busy_percent"
        rows.append({"gpu": dev.parent.name, "used_mib": int(used.read_text()) // 2**20,
                     "total_mib": int(total.read_text()) // 2**20,
                     "util_pct": busy.read_text().strip() if busy.exists() else "",
                     "nvenc_sessions": "", "nvenc_fps": "", "top_process": "", "top_process_mib": ""})
    return rows


def cmd_log(args) -> int:
    first = nvidia_rows() + amd_rows()
    if not first:
        print("No NVIDIA (nvidia-smi) or AMD (sysfs) card found.", file=sys.stderr)
        return 1
    out = open(args.output, "w", newline="") if args.output else sys.stdout
    writer = csv.DictWriter(out, COLUMNS)
    writer.writeheader()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        while True:
            stamp = datetime.now().strftime("%H:%M:%S")
            for row in nvidia_rows() + amd_rows():
                writer.writerow({"time": stamp, **row})
            out.flush()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        if out is not sys.stdout:
            out.close()
    return 0


def cmd_fill(args) -> int:
    try:
        cuda = ctypes.CDLL("libcuda.so.1")
    except OSError:
        print("libcuda.so.1 not found (NVIDIA driver without CUDA library?).", file=sys.stderr)
        return 1

    def check(name, result):
        if result != 0:
            raise SystemExit(f"{name} failed with CUDA error {result}")

    check("cuInit", cuda.cuInit(0))
    device, context = ctypes.c_int(), ctypes.c_void_p()
    check("cuDeviceGet", cuda.cuDeviceGet(ctypes.byref(device), args.device))
    check("cuCtxCreate", cuda.cuCtxCreate_v2(ctypes.byref(context), 0, device))
    blocks, chunk = [], 64 * 2**20
    for _ in range((args.mib * 2**20 + chunk - 1) // chunk):
        ptr = ctypes.c_uint64()
        check("cuMemAlloc", cuda.cuMemAlloc_v2(ctypes.byref(ptr), ctypes.c_size_t(chunk)))
        check("cuMemsetD8", cuda.cuMemsetD8_v2(ptr, 0, ctypes.c_size_t(chunk)))  # really commit it
        blocks.append(ptr)
    print(f"Holding {len(blocks) * 64} MiB on device {args.device}. Ctrl+C releases it.", flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        signal.pause()
    except KeyboardInterrupt:
        pass
    return 0


def cmd_summary(args) -> int:
    with open(args.file, newline="") as f:
        rows = list(csv.DictReader(f))
    for gpu in dict.fromkeys(r["gpu"] for r in rows):
        used = [int(r["used_mib"]) for r in rows if r["gpu"] == gpu and r["used_mib"].isdigit()]
        enc = [r for r in rows if r["gpu"] == gpu and r["nvenc_sessions"] not in ("", "0")]
        total = next(r["total_mib"] for r in rows if r["gpu"] == gpu)
        print(f"{gpu}: {len(used)} samples, total {total} MiB, used avg {sum(used) // len(used)} "
              f"MiB, peak {max(used)} MiB, NVENC active in {len(enc)} samples")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("log", help="log video memory until Ctrl+C")
    p.add_argument("-i", "--interval", type=float, default=2.0)
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_log)
    p = sub.add_parser("fill", help="occupy MiB on the NVIDIA card until Ctrl+C")
    p.add_argument("mib", type=int)
    p.add_argument("--device", type=int, default=0)
    p.set_defaults(func=cmd_fill)
    p = sub.add_parser("summary", help="peak and average of a log")
    p.add_argument("file")
    p.set_defaults(func=cmd_summary)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
