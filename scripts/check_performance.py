#!/usr/bin/env python3
"""Read-only ADB snapshot of active graphics settings and cumulative frame stats.

No root, device settings changes, counter resets, app launches, or restarts.
Requires an explicit serial to avoid inspecting a connected donor by accident.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess


def parse_props(text: str) -> dict[str, str]:
    return dict(re.findall(r"^\[([^\]]+)\]: \[(.*)\]$", text, re.M))


def summarize(props: dict[str, str], sf: str, gfx: str, power: str,
              device_config: str = "", processes: str | None = None) -> dict:
    def integer(pattern: str, text: str) -> int | None:
        match = re.search(pattern, text, re.M)
        return int(match.group(1)) if match else None

    hwc_ns = integer(r"HWC min duration:\s+(\d+) ns", sf)
    buffers = integer(r"NUM_FRAMEBUFFER_SURFACE_BUFFERS=(\d+)", sf)
    total = integer(r"^Total frames rendered:\s+(\d+)", gfx)
    janky = integer(r"^Janky frames:\s+(\d+)", gfx)
    awake = bool(re.search(r"mWakefulness=Awake\b", power))
    config = dict(re.findall(r"^([^=\s]+)=(.*)$", device_config, re.M))
    mirror = props.get("persist.device_config.runtime_native.usap_pool_enabled", "")
    configured_usap = mirror or config.get("usap_pool_enabled") or props.get("dalvik.vm.usap_pool_enabled")
    usap_count = len(re.findall(r"\busap(?:32|64)?\s*$", processes, re.M)) if processes is not None else None
    sc_debug = re.search(r"^sCallStackDebuggingEnabled=(true|false)\s*$", gfx, re.M)
    warnings = []
    if not awake:
        warnings.append("Display is not confirmed Awake; this snapshot is not an animation benchmark.")
    if hwc_ns is not None and hwc_ns != 2_000_000:
        warnings.append("Effective HWC minimum differs from the port's 2 ms target; getprop alone is insufficient.")
    if buffers is not None and buffers != 4:
        warnings.append("Effective framebuffer buffer count differs from the port's target of 4.")
    if props.get("debug.sf.enable_gl_backpressure") in {"0", "false"}:
        warnings.append("GPU composition backpressure is disabled; compare an enabled build using FrameTimeline.")
    if configured_usap in {"0", "false"} and usap_count is None:
        warnings.append("USAP configuration is false; process state was not collected, so pool activity is unknown.")
    elif configured_usap in {"0", "false"} and usap_count == 0:
        warnings.append("USAP configuration is false and this snapshot has no pool process; an empty pool alone does not establish sustained disablement.")
    if sc_debug and sc_debug.group(1) == "true":
        warnings.append("SystemUI SurfaceControl call-stack debugging is enabled; inspect Xiaomi's logging controls before adding CPU boosts.")
    if props.get("ro.debuggable") == "0" and props.get("persist.sys.wm.debug.sc.tx.dog_fooding") == "true":
        warnings.append("Xiaomi dogfooding logging is enabled; a performance build alone will not suppress special SurfaceControl logging.")
    if hwc_ns is None or buffers is None:
        warnings.append("SurfaceFlinger dump is incomplete or has an unknown format; inspect raw output.")
    return {
        "display_confirmed_awake": awake,
        "effective_hwc_min_ns": hwc_ns,
        "effective_framebuffer_buffers": buffers,
        "usap": {
            "dalvik_default": props.get("dalvik.vm.usap_pool_enabled"),
            "device_config_enabled": config.get("usap_pool_enabled"),
            "mirrored_device_config_enabled": mirror or None,
            "configured_enabled": configured_usap,
            "observed_pool_process_count": usap_count,
            "note": "Configuration and process observations are separate; an empty pool can refill later and does not prove USAP is disabled.",
        },
        "surface_control_debugging_enabled": sc_debug.group(1) == "true" if sc_debug else None,
        "systemui": {
            "frames_since_reset": total,
            "janky_frames_since_reset": janky,
            "janky_percent_since_reset": round(100 * janky / total, 2)
            if total and janky is not None else None,
            "p95_ms": integer(r"^95th percentile:\s+(\d+)ms", gfx),
            "gpu_p95_ms": integer(r"^95th gpu percentile:\s+(\d+)ms", gfx),
        },
        "warnings": warnings,
        "measurement_limit": "Cumulative counters include earlier workloads; they do not establish sustained FPS or a before/after improvement.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--out", required=True, type=Path, help="New local evidence directory")
    parser.add_argument("--adb", default="adb")
    args = parser.parse_args()

    def adb(*command: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [args.adb, "-s", args.serial, *command],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )

    # Check transport and identity before creating output. The donor may also be attached.
    state = adb("get-state")
    if state.returncode or state.stdout.strip() != "device":
        raise SystemExit(f"ADB device unavailable: {state.stderr.strip() or state.stdout.strip()}")
    prop_result = adb("shell", "getprop")
    if prop_result.returncode:
        raise SystemExit(f"Cannot read device properties: {prop_result.stderr.strip()}")
    props = parse_props(prop_result.stdout)
    device = props.get("ro.product.device", "")
    if "x6833b" not in device.lower():
        raise SystemExit(f"Expected X6833B target, got {device!r}; no data collected.")

    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "getprop.txt").write_text(prop_result.stdout, encoding="utf-8")
    commands = {
        "surfaceflinger": ["dumpsys", "SurfaceFlinger"],
        "systemui_gfx": ["dumpsys", "gfxinfo", "com.android.systemui"],
        "launcher_gfx": ["dumpsys", "gfxinfo", "com.miui.home"],
        "thermal": ["dumpsys", "thermalservice"],
        "power": ["dumpsys", "power"],
        "memory": ["cat", "/proc/meminfo"],
        "runtime_native": ["device_config", "list", "runtime_native"],
        "processes": ["ps", "-A", "-o", "PID,NAME"],
    }
    outputs = {}
    failures = {}
    for name, command in commands.items():
        try:
            result = adb("shell", *command)
            outputs[name] = result.stdout
            if result.returncode or result.stderr.strip():
                failures[name] = {"returncode": result.returncode, "stderr": result.stderr.strip()}
        except subprocess.TimeoutExpired:
            outputs[name] = ""
            failures[name] = {"error": "ADB command timed out after 30 seconds"}
        (args.out / f"{name}.txt").write_text(outputs[name], encoding="utf-8")

    summary = summarize(props, outputs["surfaceflinger"], outputs["systemui_gfx"], outputs["power"],
                        outputs["runtime_native"], outputs["processes"] if "processes" not in failures else None)
    summary.update({
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "serial": args.serial,
        "device": device,
        "android": props.get("ro.build.version.release"),
        "collection_failures": failures,
    })
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
