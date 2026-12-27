#!/usr/bin/env python3
"""Sample Linux CPU, memory, disk and process counts; alert on thresholds."""
import argparse
import json
import logging
import os
from pathlib import Path
import shutil
import time


def cpu_counters(proc=Path("/proc")):
    fields = (proc / "stat").read_text().splitlines()[0].split()
    if fields[0] != "cpu":
        raise ValueError("CPU counters missing")
    numbers = [int(x) for x in fields[1:9]]
    return sum(numbers), numbers[3] + numbers[4]


def cpu_percent(interval=1, proc=Path("/proc")):
    total0, idle0 = cpu_counters(proc)
    time.sleep(interval)
    total1, idle1 = cpu_counters(proc)
    if total1 <= total0:
        raise ValueError("Unable to sample CPU usage")
    return 100 * (1 - (idle1 - idle0) / (total1 - total0))


def memory_percent(proc=Path("/proc")):
    info = {line.split(":")[0]: int(line.split()[1])
            for line in (proc / "meminfo").read_text().splitlines()}
    return 100 * (1 - info["MemAvailable"] / info["MemTotal"])


def inspect(disk="/", interval=1, proc=Path("/proc")):
    usage = shutil.disk_usage(disk)
    processes = sum(p.name.isdigit() for p in proc.iterdir())
    return {"cpu_percent": round(cpu_percent(interval, proc), 2),
            "memory_percent": round(memory_percent(proc), 2),
            "disk_percent": round(100 * usage.used / usage.total, 2),
            "processes": processes}


def alerts(metrics, args):
    limits = {"cpu_percent": args.cpu, "memory_percent": args.memory,
              "disk_percent": args.disk, "processes": args.processes}
    return [f"{key}: {value} exceeds {limits[key]}"
            for key, value in metrics.items() if value > limits[key]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cpu", type=float, default=80)
    p.add_argument("--memory", type=float, default=80)
    p.add_argument("--disk", type=float, default=85)
    p.add_argument("--processes", type=int, default=300)
    p.add_argument("--path", default="/")
    p.add_argument("--interval", type=float, default=1)
    p.add_argument("--log-file")
    args = p.parse_args()
    if args.interval <= 0 or args.processes < 1 or any(
        not 0 <= x <= 100 for x in (args.cpu, args.memory, args.disk)
    ):
        p.error("thresholds must be valid and interval/process count positive")
    logging.basicConfig(filename=args.log_file, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        metrics = inspect(args.path, args.interval)
        print(json.dumps(metrics))
        logging.info("Metrics %s", metrics)
        problems = alerts(metrics, args)
        for warning in problems:
            logging.warning("ALERT %s", warning)
        return 1 if problems else 0
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        logging.error("Monitoring failed: %s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
