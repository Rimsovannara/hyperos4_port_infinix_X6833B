#!/usr/bin/env python3
"""Experimental HyperOS 4 (Android 17 / rodin) -> Infinix Note 30 (X6833B) Porting Engine.

Runs on Linux x86_64 (GitHub Actions runner) against extracted EROFS trees from
rodin's official HyperOS 4 OTA payload (system, product, system_ext, mi_ext):
  1. Merges mi_ext into system/product/system_ext (X6833B super has no mi_ext partition).
  2. Applies debloat & rodin/mt6899 hardware-conflict pruning to fit X6833B's 10.17 GB super.
  3. Patches build.props for X6833B (1080x2460, 460dpi, mt6789, Skia Vulkan HWUI, Kawase blur, early ADB).
  4. Patches bpfloader/netbpfload/apexd/launch_boost init RCs for Linux 5.10 compatibility & disables iorapd.
  5. Registers VNDK 31 in system_ext VINTF manifest & installs early boot diagnostic RC.
  6. Syncs fs_config & file_contexts cleanly for mkfs.erofs repacking.
"""

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_libutils_epoll import patch_libutils
from patch_surfaceflinger_hwc import patch_surfaceflinger


def log(msg: str) -> None:
    print(f"[port_hyperos4] {msg}", flush=True)


def load_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def write_lines(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def comment_props(prop_path: Path, patterns: list[str]) -> int:
    if not prop_path.exists():
        return 0
    lines = load_lines(prop_path)
    out = []
    changed = 0
    compiled = [re.compile(rf"^\s*({p})\s*=") for p in patterns]
    for line in lines:
        if any(rx.match(line) for rx in compiled):
            out.append(f"# [X6833B-port] {line}")
            changed += 1
        else:
            out.append(line)
    if changed:
        write_lines(prop_path, out)
    return changed


def set_props(prop_path: Path, updates: dict[str, str]) -> int:
    if not prop_path.exists():
        prop_path.parent.mkdir(parents=True, exist_ok=True)
        lines = []
    else:
        lines = load_lines(prop_path)
    seen = set()
    out = []
    for line in lines:
        m = re.match(r"^\s*([^#=\s]+)\s*=", line)
        if m and m.group(1) in updates:
            k = m.group(1)
            out.append(f"{k}={updates[k]}")
            seen.add(k)
        else:
            out.append(line)
    missing = [f"{k}={v}" for k, v in updates.items() if k not in seen]
    if missing:
        out.append("")
        out.append("# Added by HyperOS 4 X6833B experimental port pipeline")
        out.extend(missing)
    write_lines(prop_path, out)
    return len(updates)


def copy_tree_merge(src: Path, dst: Path) -> list[Path]:
    """Merge directory tree src into dst, returning list of newly created/copied paths under dst."""
    copied: list[Path] = []
    if not src.exists():
        return copied
    for root, dirs, files in os.walk(src, followlinks=False):
        rel = Path(root).relative_to(src)
        target_dir = dst / rel
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            copied.append(target_dir)
        for d in dirs:
            sp = Path(root) / d
            dp = target_dir / d
            if sp.is_symlink():
                if dp.exists() or dp.is_symlink():
                    dp.unlink()
                os.symlink(os.readlink(sp), dp)
                copied.append(dp)
        for f in files:
            sp = Path(root) / f
            dp = target_dir / f
            if dp.exists() or dp.is_symlink():
                if dp.is_dir() and not dp.is_symlink():
                    shutil.rmtree(dp)
                else:
                    dp.unlink()
            if sp.is_symlink():
                os.symlink(os.readlink(sp), dp)
            else:
                shutil.copy2(sp, dp)
            copied.append(dp)
    return copied


def merge_mi_ext(work_dir: Path, stats: dict) -> None:
    mi_ext = work_dir / "mi_ext"
    if not mi_ext.exists():
        log("WARN: mi_ext directory not found, skipping merge")
        return

    log("Merging mi_ext into product, system/system, and system_ext...")
    mappings = [
        (mi_ext / "product", work_dir / "product"),
        (mi_ext / "system", work_dir / "system" / "system"),
        (mi_ext / "system_ext", work_dir / "system_ext"),
    ]
    total_merged = 0
    for src, dst in mappings:
        if src.exists():
            copied = copy_tree_merge(src, dst)
            total_merged += len(copied)
            log(f"  merged {src.relative_to(work_dir)} -> {dst.relative_to(work_dir)} ({len(copied)} entries)")

    # Append mi_ext/etc/build.prop into product/etc/build.prop (excluding conflicting props)
    mi_ext_prop = mi_ext / "etc" / "build.prop"
    prod_prop = work_dir / "product" / "etc" / "build.prop"
    if mi_ext_prop.exists() and prod_prop.exists():
        skip_prefixes = (
            "ro.mi_ext.",
            "ro.product.mi_ext.",
            "ro.miui.support.system.app.uninstall.v2",
            "ro.miui.cust_erofs",
        )
        extra = [
            ln for ln in load_lines(mi_ext_prop)
            if ln.strip() and not ln.strip().startswith("#") and not ln.startswith(skip_prefixes)
        ]
        if extra:
            lines = load_lines(prod_prop)
            lines.append("")
            lines.append("# Merged from mi_ext/etc/build.prop")
            lines.extend(extra)
            write_lines(prod_prop, lines)
            log(f"  appended {len(extra)} props from mi_ext/etc/build.prop into product/etc/build.prop")

    # Keep /mi_ext -> /system/mi_ext and /mi_product -> /system/mi_product symlinks,
    # and expose /system/mi_ext/{product,system,system_ext} -> /{product,system,system_ext}
    # so HyperOSCustFeatureResolve (/mi_ext/product/etc/cust_features) resolves cleanly.
    for mi_name in ("mi_ext", "mi_product"):
        sys_mi = work_dir / "system" / "system" / mi_name
        sys_mi.mkdir(parents=True, exist_ok=True)
        root_mi = work_dir / "system" / mi_name
        if root_mi.exists() or root_mi.is_symlink():
            if root_mi.is_dir() and not root_mi.is_symlink():
                shutil.rmtree(root_mi)
            else:
                root_mi.unlink()
        os.symlink(f"/system/{mi_name}", root_mi)

    mi_ext_dir = work_dir / "system" / "system" / "mi_ext"
    for sub_name, target_path in (("product", "/product"), ("system", "/system"), ("system_ext", "/system_ext")):
        link_p = mi_ext_dir / sub_name
        if link_p.exists() or link_p.is_symlink():
            if link_p.is_dir() and not link_p.is_symlink():
                shutil.rmtree(link_p)
            else:
                link_p.unlink()
        os.symlink(target_path, link_p)

    # Also merge mi_product/product into product if non-empty (HyperOS 4 partition)
    mi_product_prod = work_dir / "mi_product" / "product"
    if mi_product_prod.exists():
        copied = copy_tree_merge(mi_product_prod, work_dir / "product")
        total_merged += len(copied)
        log(f"  merged mi_product/product -> product ({len(copied)} entries)")

    stats["mi_ext_merged_entries"] = total_merged


def apply_debloat(work_dir: Path, debloat_file: Path, stats: dict) -> None:
    if not debloat_file.exists():
        return
    removed = 0
    bytes_freed = 0
    for raw in load_lines(debloat_file):
        pat = raw.strip()
        if not pat or pat.startswith("#"):
            continue
        matches = glob.glob(str(work_dir / pat))
        for m in matches:
            p = Path(m)
            if not (p.exists() or p.is_symlink()):
                continue
            if p.is_dir() and not p.is_symlink():
                for sub in p.rglob("*"):
                    if sub.is_file() and not sub.is_symlink():
                        bytes_freed += sub.stat().st_size
                shutil.rmtree(p)
            else:
                if p.is_file() and not p.is_symlink():
                    bytes_freed += p.stat().st_size
                p.unlink()
            removed += 1
    log(f"Debloat removed {removed} targets, freed {bytes_freed / 1048576:.1f} MiB")
    stats["debloat_removed"] = removed
    stats["debloat_freed_mib"] = round(bytes_freed / 1048576, 1)


CORE_CHINA_APPS = (
    "MIUIGallery",
    "MiMediaEditor",
    "HyperGalleryPluginCn",
    "MIUIBestPhotos",
    "MIUIDeskClock",
    "MIUICalendar",
    "MIUIWeather",
    "MIUICalculator",
    "MIUINotes",
    "MIUIScreenRecorder",
    "MIUISoundRecorderTargetSdk30",
    "DownloadProviderUi",
    "MIUICompass",
    "MiuiScanner",
    "MIUICleanMaster",
    "MIGalleryLockscreen",
    "MIUIThemeStore",
    "MIUISecurityManager",
    "MIUIXiaoAiSpeechEngine",
    "VoiceAssistProxy",
)


def promote_core_china_apps(work_dir: Path, stats: dict) -> None:
    """Promote core HyperOS 4 China apps from product/data-app -> product/app.

    Ensures Gallery, MediaEditor, Weather, Clock, Calendar, Notes, Calculator, Recorders,
    Scanner, ThemeStore, XiaoAI engine, etc. install natively on every boot (both clean
    and dirty flashes) without blank Home placeholders, while leaving remaining removable
    China apps intact in product/data-app/.
    """
    data_app_dir = work_dir / "product" / "data-app"
    prod_app_dir = work_dir / "product" / "app"
    if not data_app_dir.exists():
        log("WARN: product/data-app not found, skipping core China app promotion")
        return
    prod_app_dir.mkdir(parents=True, exist_ok=True)
    promoted: list[str] = []
    for app_name in CORE_CHINA_APPS:
        src = data_app_dir / app_name
        dst = prod_app_dir / app_name
        if src.is_dir() and not dst.exists():
            shutil.move(str(src), str(dst))
            promoted.append(app_name)
    log(f"Promoted {len(promoted)} core HyperOS 4 China apps to product/app/: {promoted}")
    stats["core_china_apps_promoted"] = promoted


def patch_device_features_xml(work_dir: Path, stats: dict) -> None:
    """Generate /product/etc/device_features/Infinix-X6833B.xml from donor rodin.xml.

    FeatureParser looks up /product/etc/device_features/${Build.DEVICE}.xml; without it,
    all Xiaomi FeatureParser flags fail to load. Hardware-incompatible OLED/FOD/SoC flags
    are adjusted for X6833B's 1080x2460 120/90/60Hz IPS LCD, side FP, and Helio G99 SoC.
    """
    feat_dir = work_dir / "product" / "etc" / "device_features"
    src = feat_dir / "rodin.xml"
    dst = feat_dir / "Infinix-X6833B.xml"
    if not src.exists():
        raise FileNotFoundError(f"Donor device_features XML not found: {src}")

    tree = ET.parse(src, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    root = tree.getroot()

    def feature(tag: str, name: str) -> ET.Element:
        matches = [node for node in root if node.get("name") == name]
        if len(matches) > 1 or (matches and matches[0].tag != tag):
            raise RuntimeError(f"Ambiguous or wrong-type device feature {name} in {src}")
        return matches[0] if matches else ET.SubElement(root, tag, {"name": name})

    updates = {
        ("bool", "support_aod"): "false",
        ("bool", "support_ir"): "false",
        ("integer", "fod_solution"): "0",
        ("bool", "support_hdr_hbm_brighten"): "false",
        ("bool", "support_dolby_version_brighten"): "false",
        ("bool", "support_manual_brightness_boost"): "false",
        ("bool", "support_hdr_enhance"): "false",
        ("bool", "support_gallery_hdr"): "false",
        ("bool", "support_true_color"): "false",
        ("bool", "support_smart_fps"): "false",
        ("bool", "support_power_seg_bpf_track"): "false",
        ("bool", "support_power_seg_thermal_log_track"): "false",
        ("integer", "cpu_max_freq"): "220",
        ("integer", "defaultFps"): "120",
    }
    for (tag, name), value in updates.items():
        feature(tag, name).text = value
    # Replace the donor list regardless of ordering, whitespace, attributes or
    # unsupported modes. These three modes were observed on the target HWC.
    fps = feature("integer-array", "fpsList")
    for item in list(fps):
        fps.remove(item)
    fps.text = None
    for value in ("120", "90", "60"):
        ET.SubElement(fps, "item").text = value
    applied = len(updates) + 1
    ET.indent(tree, space="    ")
    tree.write(dst, encoding="utf-8", xml_declaration=True)
    log(f"Generated {dst.relative_to(work_dir)} from rodin.xml ({applied} X6833B hardware adjustments)")
    stats["device_features_xml"] = "product/etc/device_features/Infinix-X6833B.xml"
    stats["device_features_adjustments"] = applied


def patch_props(work_dir: Path, stats: dict, *, performance_build: bool = False) -> None:
    sys_prop = work_dir / "system" / "system" / "build.prop"
    prod_prop = work_dir / "product" / "etc" / "build.prop"
    sext_prop = work_dir / "system_ext" / "etc" / "build.prop"

    # Comment incompatible Xiaomi/rodin/MT6899/5G/Android17-only props
    c_prod = comment_props(prod_prop, [
        r"ro\.miui\.cust_erofs",
        r"ro\.miui\.has_cust_partition",
        r"ro\.miui\.cust_img_path",
        r"ro\.miui\.product_to_cust",
        r"ro\.miui\.support\.system\.app\.uninstall\.v2",
        r"ro\.display\.enable_pwm_switch",
        r"ro\.miui\.cust_dm_path",
        r"ro\.miui\.restrict_imei",
        # Disable donor MT6899 / 5G / zRAM-disable props (sf.cpupolicy=0 is set explicitly below)
        r"vendor\.zram\.disable",
        r"ro\.vendor\.radio\.5g",
        r"persist\.vendor\.vonr_setting_support",
        r"ro\.vendor\.bt\.taglogenable",
        r"persist\.vendor\.connsys\.coredump\.mode",
    ])
    c_sys = comment_props(sys_prop, [
        r"tango\.enabled",
        r"tango\.debug",
        r"tango\.pretrans\..*",
        r"ro\.miui\.cust_erofs",
        r"ro\.miui\.has_cust_partition",
        r"persist\.vendor\.mdlog\.need_dump",
        r"persist\.vendor\.MB\.wifisalog",
    ])
    c_sext = comment_props(sext_prop, [
        r"ro\.miui\.has_cust_partition",
    ]) if sext_prop.exists() else 0

    # Apply X6833B hardware + 120Hz SurfaceFlinger + low-overhead ADB properties
    sys_updates = {
        "ro.product.system.brand": "Infinix",
        "ro.product.system.manufacturer": "INFINIX",
        "ro.product.system.device": "Infinix-X6833B",
        "ro.product.system.model": "Infinix NOTE 30",
        "ro.product.system.name": "X6833B-GL",
        "ro.sf.lcd_density": "460",
        "ro.treble.enabled": "true",
        "ro.adb.secure": "0",
        # Xiaomi SurfaceControlRegistryStubImpl auto-enables transition stack
        # traces in debuggable SystemUI/Home/system_server. Keep debug mode by
        # default; --performance-build opts out (matching real rodin ro.debuggable=0).
        "ro.debuggable": "0" if performance_build else "1",
        "ro.secure": "1",
        "persist.sys.usb.config": "mtp,adb",
        "ro.control_privapp_permissions": "log",
        # NXP HIDL 1.2 NFC compatibility on Android 16/17 NfcNci (prevents NCI_ANDROID_GET_CAPS timeout SIGABRT)
        "ro.nfc.get_caps_supported": "false",
        "ro.nfc.observe_mode_supported": "false",
        # Mali-G57 MC2 native Skia Vulkan HWUI (matches real rodin; cuts Settings GPU 9ms -> 2ms, CC p99 81ms -> 32ms)
        "ro.hwui.use_vulkan": "true",
        "debug.hwui.renderer": "skiavk",
        # RenderEngine: SkiaGL (matches real rodin) + single-pass Kawase blur (-62% GPU load, full Liquid Glass look)
        "debug.renderengine.backend": "skiagl",
        "debug.renderengine.blur_algorithm": "kawase",
        "ro.vndk.version": "31",
        "ro.product.vndk.version": "31",
        "ro.vendor.transsion.backlight_hal.optimization": "1",
        # Verified Helio G99 120Hz SurfaceFlinger durations & HWC min (2ms fixes SF's 23ms default)
        "vendor.debug.sf.hwc.min.duration": "2000000",
        "debug.sf.high_fps.hwc.min.duration": "2000000",
        "debug.sf.hwc.min.duration": "2000000",
        "debug.sf.late.app.duration": "11100000",
        "debug.sf.late.sf.duration": "13800000",
        "debug.sf.early.app.duration": "11100000",
        "debug.sf.early.sf.duration": "15600000",
        "debug.sf.earlyGl.app.duration": "11100000",
        "debug.sf.earlyGl.sf.duration": "16600000",
        "debug.sf.high_fps.early.app.duration": "11100000",
        "debug.sf.high_fps.early.sf.duration": "15600000",
        "debug.sf.high_fps.earlyGl.app.duration": "11100000",
        "debug.sf.high_fps.earlyGl.sf.duration": "16600000",
        "debug.sf.high_fps.late.app.duration": "11100000",
        "debug.sf.high_fps.late.sf.duration": "13800000",
        "debug.sf.default_idle_timer_ms": "1100",
        "debug.sf.set_idle_timer_ms": "1100",
        # A/B proven faster on 2-core Mali-G57 MC2 with 120Hz KawaseDualFilterV2 blur (matches real rodin)
        "debug.sf.enable_gl_backpressure": "0",
        "debug.hwui.initialize_gl_always": "1",
        # Override stock vendor's 6 -> 4 (matches real rodin, avoids PresentLatencyTracker overflow)
        "ro.surface_flinger.max_frame_buffer_acquired_buffers": "4",
        # X6833B has an 8-bit IPS LCD (not rodin's 10-bit OLED); avoids gralloc4 0x3b errors
        "ro.surface_flinger.has_wide_color_display": "false",
        # Match real rodin (false keeps constant 120Hz without per-app downgrade jitter)
        "ro.surface_flinger.enable_frame_rate_override": "false",
        # Match real rodin HyperOS 4 LMK PSI responsiveness (override loose vendor defaults)
        "ro.lmk.psi_complete_stall_ms": "50",
        "ro.lmk.psi_partial_stall_ms": "70",
        "ro.lmk.thrashing_limit": "30",
        "ro.lmk.thrashing_limit_decay": "2",
        "ro.lmk.swap_free_low_percentage": "30",
        "ro.lmk.swap_compression_ratio": "3",
        # Disable iorapd (X6833B 5.10 kernel lacks Xiaomi's /dev/iorap_dev -> prevents 5s crash loop)
        "ro.iorapd.enable": "false",
        "persist.sys.stability.PrereadEnable": "false",
        # Enable USAP pre-forked Zygote pool; startup gains require device measurement.
        "dalvik.vm.usap_pool_enabled": "true",
        "dalvik.vm.usap_pool_size_max": "3",
        "dalvik.vm.usap_pool_size_min": "1",
        "dalvik.vm.usap_refill_threshold": "1",
        "persist.device_config.runtime_native.usap_pool_enabled": "true",
        # Isolate normal/background dex2oat from BIG cores. Boot and
        # interactive-fast/restore compilation have separate ART policies.
        "dalvik.vm.dex2oat-threads": "4",
        "dalvik.vm.background-dex2oat-threads": "2",
        "dalvik.vm.boot-dex2oat-threads": "4",
        "dalvik.vm.dex2oat-cpu-set": "0,1,2,3,4,5",
        "dalvik.vm.background-dex2oat-cpu-set": "0,1,2,3",
        "persist.dalvik.vm.dex2oat-threads": "4",
        "ro.surface_flinger.supports_background_blur": "1",
        # 350 exceeds the recorded A55 capacity (348), encouraging BIG placement.
        # A utilization clamp is not CPU affinity and does not guarantee residency.
        "ro.surface_flinger.uclamp.min": "350",
        "ro.surface_flinger.set_touch_timer_ms": "1100",
        "ro.surface_flinger.game_default_frame_rate_override": "120",
        "vendor.debug.sf.cpupolicy": "0",
        "persist.vendor.mdlog.need_dump": "0",
        "persist.vendor.MB.wifisalog": "0",
        # Disable 24/7 background Perfetto SystemUI tracing & JDWP overhead
        "persist.debug.perfetto.persistent_sysui_tracing_for_bugreport": "0",
        "persist.traced.enable": "0",
        "persist.debug.dalvik.vm.jdwp.enabled": "0",
    }
    set_props(sys_prop, sys_updates)
    set_props(prod_prop, {
        "ro.product.product.brand": "Infinix",
        "ro.product.product.manufacturer": "INFINIX",
        "ro.product.product.device": "Infinix-X6833B",
        "ro.product.product.model": "Infinix NOTE 30",
        "ro.product.product.marketname": "Infinix NOTE 30",
        "ro.sf.lcd_density": "460",
        "persist.miui.density_v2": "460",
        "ro.miui.notch": "1",
        "ro.mi.os.soc.vendor": "mtk",
        "ro.miui.has_cust_partition": "false",
        "ro.miui.preinstall_to_data": "1",
        # Required by MiuiHomeLauncherResOverlay.apk -> binds OverviewProxyService & Gesture Nav
        "ro.miui.product.home": "com.miui.home",
        # Authentic HyperOS 4 Visual Engine: Liquid Glass / Soft Glass / Blur v4 / Bionic Material
        "persist.sys.advanced_visual_release": "6",
        "persist.sys.bionic_material_supported": "true",
        "persist.sys.background_blur_supported": "true",
        "persist.sys.background_blur_status_default": "true",
        "persist.sys.background_blur_setting": "1",
        "persist.sys.background_blur_version": "4",
        "persist.sys.interruption_anim": "true",
        "persist.hyper.barfollow_anim": "true",
        "persist.sys.computility.cpulevel": "6",
        "persist.sys.computility.gpulevel": "6",
        "persist.sys.computilityV2.cpulevel": "4",
        "persist.sys.computilityV2.gpulevel": "4",
        "persist.sys.computilityV2.devicelevel": "4",
        "persist.sys.resolutiontuner.enable": "true",
        # Pin HyperOS animator & Flutter launcher render threads strictly to MT6789 BIG Cortex-A76 cores (6-7)
        "persist.sys.miui_animator_sched.bigcores": "6-7",
        "persist.sys.miui_animator_sched.big_prime_cores": "6-7",
        "persist.sys.speedui_uclamp_min": "570",
        "persist.sys.enable_rtmode_uclamp": "true",
        "persist.sys.usap_pool_enabled": "true",
        # Real rodin HyperOS 4 runtime performance engines (missing from donor default props)
        "persist.sys.enable_inputopts": "true",
        "persist.sys.gc_booster.enable": "1",
        "persist.sys.enable_miui_booster": "1",
        "persist.sys.miuibooster.name": "miui_booster",
        "persist.sys.hardcoder.name": "miui_booster",
        "persist.sys.enable_pinfile": "true",
        "persist.sys.task_isolation": "true",
        "persist.sys.baseline.enable": "true",
        "persist.sys.mem_cgated": "1",
        "persist.sys.mem_fgated": "1",
        "persist.sys.turbosched.enable_v2": "true",
        "persist.sys.turbosched.enable.coreApp.optimizer": "true",
        "persist.sys.turbosched.viptask.balance.enable": "true",
        "persist.sys.turbosched.local.viptask.balance.enable": "true",
        "persist.sys.turbosched.policy_list": "link,priority",
        "persist.sys.turbosched.csprotect.enable": "2",
        "persist.sys.stability.PrereadEnable": "false",
        # Xiaomi's exact stock rodin spelling ("Commerical") disables MiSight debug logging
        "persist.sys.misight.testmode": "Commerical" if performance_build else "InnerUser",
        # Lean Helio G99 precache: keep core HyperOS UI hot, avoid precaching heavy CN social apps
        "persist.sys.precache.number": "2",
        "persist.sys.precache.appstrs1": "com.miui.home,com.android.systemui,com.android.settings",
        "persist.sys.precache.appstrs2": "com.miui.gallery,com.android.thememanager,com.miui.securitycenter",
        # Disable 20+ MT6899 background telemetry/leak-abort/coredump monitors to free Helio G99 CPU & I/O
        "persist.sys.enable_miui_coredump": "false",
        "persist.sys.debug.enable_scout_memory_monitor": "false",
        "persist.sys.debug.enable_scout_memory_resume": "false",
        "persist.sys.support_power_seg_thermal_log_track": "false",
        "persist.sys.support_power_seg_bpf_track": "false",
        "persist.sys.stability.enable_sentinel_resource_monitor": "false",
        "persist.sys.stability.enable_rss_monitor": "false",
        "persist.sys.stability.enable_process_exit_monitor": "false",
        "persist.sys.stability.enable_thread_monitor": "false",
        "persist.sys.stability.enable_dmabuf_monitor": "false",
        "persist.sys.stability.enable_fd_monitor": "false",
        "persist.sys.stability.enable_slab_monitor": "false",
        "persist.sys.stability.monitor_third_party_app": "false",
        "persist.sys.stability.enable_res_leak_abort": "false",
        "persist.sys.stability.enable_pss_leak_abort": "false",
        "persist.sys.stability.enable_fd_leak_abort": "false",
        "persist.sys.stability.enable_thread_leak_abort": "false",
        "persist.sys.stability.window_monitor.enabled": "false",
        "persist.sys.stability.nativehang.enable": "false",
        "persist.sys.stability.nativehangII.enable": "false",
        "persist.sys.stability.report_app_launch.enable": "false",
        "persist.sys.stability.miui_fbo_enable": "false",
        "persist.sys.stability.picwatch": "false",
        "persist.sys.stability.f2fsTrackEnable": "false",
    })
    if sext_prop.exists():
        set_props(sext_prop, {
            "ro.product.system_ext.device": "Infinix-X6833B",
            "ro.product.system_ext.model": "Infinix NOTE 30",
            "persist.sys.stability.enable_sentinel_resource_monitor": "false",
            "persist.sys.stability.enable_rss_monitor": "false",
            "persist.sys.stability.enable_process_exit_monitor": "false",
            "persist.sys.stability.enable_thread_monitor": "false",
            "persist.sys.stability.enable_dmabuf_monitor": "false",
            "persist.sys.stability.enable_fd_monitor": "false",
            "persist.sys.stability.enable_slab_monitor": "false",
            "persist.sys.stability.monitor_third_party_app": "false",
            "persist.sys.stability.enable_res_leak_abort": "false",
            "persist.sys.stability.enable_pss_leak_abort": "false",
            "persist.sys.stability.enable_fd_leak_abort": "false",
            "persist.sys.stability.enable_thread_leak_abort": "false",
            "persist.sys.stability.window_monitor.enabled": "false",
            "persist.sys.stability.nativehang.enable": "false",
            "persist.sys.stability.nativehangII.enable": "false",
            "persist.sys.stability.report_app_launch.enable": "false",
            "persist.sys.stability.miui_fbo_enable": "false",
            "persist.sys.stability.picwatch": "false",
            "persist.sys.stability.f2fsTrackEnable": "false",
        })
    # Init merges system -> system_ext -> vendor -> odm -> product properties.
    # A system-only ro.* override can lose to stock vendor; ro.* is then immutable
    # before init.rc runs. Put these startup settings in product as well, after
    # donor product edits, so SF/ART see the intended values at process creation.
    perf_updates = {
        key: value for key, value in sys_updates.items()
        if key.startswith((
            "ro.surface_flinger.", "ro.lmk.", "ro.hwui.", "ro.nfc.",
            "debug.sf.", "vendor.debug.sf.", "debug.hwui.",
            "debug.renderengine.", "dalvik.vm.",
        ))
        or key in {
            "persist.device_config.runtime_native.usap_pool_enabled",
            "persist.sys.stability.PrereadEnable",
            "ro.iorapd.enable",
            "ro.debuggable",
        }
    }
    set_props(prod_prop, perf_updates)
    stats["performance_boot_props"] = perf_updates
    stats["build_profile"] = "performance" if performance_build else "debug"
    log(f"Patched build.props (commented {c_prod} product + {c_sys} system + {c_sext} system_ext incompatible props)")
    stats["props_commented"] = c_prod + c_sys + c_sext


def patch_kernel510_init_shims(work_dir: Path, repo_dir: Path, stats: dict) -> None:
    """Make Android 17 BPF loaders / apexd non-fatal on kernel 5.10.136 & install X6833B diagnostic rc."""
    rc_targets = [
        work_dir / "system" / "system" / "etc" / "init" / "bpfloader.rc",
        work_dir / "system" / "system" / "etc" / "init" / "netbpfload.rc",
        work_dir / "system" / "system" / "etc" / "init" / "apexd.rc",
        work_dir / "system_ext" / "etc" / "init" / "hyper_bpfloader.rc",
        work_dir / "system_ext" / "etc" / "init" / "init.launch_boost.rc",
    ]
    patched_rcs = []
    for rc in rc_targets:
        if not rc.exists():
            continue
        txt = rc.read_text(encoding="utf-8", errors="replace")
        orig = txt
        txt = re.sub(r"^\s*reboot_on_failure\b.*$", "    # [X6833B-5.10] disabled reboot_on_failure", txt, flags=re.M)
        if rc.name in ("bpfloader.rc", "netbpfload.rc", "hyper_bpfloader.rc"):
            txt = re.sub(r"^\s*critical\b.*$", "    # [X6833B-5.10] disabled critical", txt, flags=re.M)
            # Prevent indefinite init hang on kernel 5.10.136 if Android 17 BPF progs fail to verify
            txt = re.sub(
                r"^(\s*)wait_for_prop\s+bpf\.progs_loaded\s+1\s*$",
                r"\1# [X6833B-5.10] non-blocking fallback if BPF verifier rejects A17 progs on 5.10\n\1setprop bpf.progs_loaded 1",
                txt,
                flags=re.M,
            )
        if rc.name == "init.launch_boost.rc":
            # X6833B's MT6789 5.10 kernel lacks Xiaomi's /dev/iorap_dev, causing a 5s crash loop
            # and flags_health_check storm unless service iorapd is disabled.
            if not re.search(r"^\s*disabled\s*$", txt, flags=re.M):
                txt = re.sub(
                    r"^(service\s+iorapd\b.*)$",
                    r"\1\n    disabled  # [X6833B-5.10] no /dev/iorap_dev",
                    txt,
                    count=1,
                    flags=re.M,
                )
            txt = re.sub(
                r"^(\s*)start\s+iorapd\s*$",
                r"\1# [X6833B-5.10] disabled start iorapd",
                txt,
                flags=re.M,
            )
        if txt != orig:
            rc.write_text(txt, encoding="utf-8")
            patched_rcs.append(rc.relative_to(work_dir).as_posix())

    # Install early boot kmsg + ADB diagnostic rc
    init_dir = work_dir / "system" / "system" / "etc" / "init"
    diag_src = repo_dir / "patches" / "init.x6833b_hyperos4.rc"
    if diag_src.exists() and init_dir.exists():
        shutil.copy2(diag_src, init_dir / "init.x6833b_hyperos4.rc")
        patched_rcs.append("system/system/etc/init/init.x6833b_hyperos4.rc(added)")

    log(f"Applied kernel 5.10.136 init shims: {patched_rcs}")
    stats["patched_init_rcs"] = patched_rcs


def patch_vintf_vndk31(work_dir: Path, vndk31_apex: Path | None, stats: dict) -> None:
    """Register VNDK 31 in system_ext VINTF manifest and inject com.android.vndk.v31.apex if supplied."""
    sext_manifest = work_dir / "system_ext" / "etc" / "vintf" / "manifest.xml"
    if sext_manifest.exists():
        txt = sext_manifest.read_text(encoding="utf-8", errors="replace")
        if "<version>31</version>" not in txt and "</manifest>" in txt:
            block = "    <vendor-ndk>\n        <version>31</version>\n    </vendor-ndk>\n</manifest>"
            txt = txt.replace("</manifest>", block, 1)
            sext_manifest.write_text(txt, encoding="utf-8")
            log("Added <vendor-ndk><version>31</version></vendor-ndk> to system_ext/etc/vintf/manifest.xml")
            stats["vintf_vndk31_added"] = True

    if vndk31_apex and vndk31_apex.exists():
        apex_dir = work_dir / "system_ext" / "apex"
        apex_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(vndk31_apex, apex_dir / "com.android.vndk.v31.apex")
        log(f"Injected {vndk31_apex.name} into system_ext/apex/")
        stats["vndk31_apex_injected"] = True


def patch_libutils_for_kernel510(work_dir: Path, stats: dict) -> None:
    """Patch 64-bit and 32-bit libutils.so so Android 17 Looper avoids epoll_pwait2 (ENOSYS on 5.10)."""
    patched: list[str] = []
    lib64 = work_dir / "system" / "system" / "lib64" / "libutils.so"
    lib32 = work_dir / "system" / "system" / "lib" / "libutils.so"

    if not lib64.exists():
        raise FileNotFoundError(f"Expected 64-bit libutils.so not found: {lib64}")
    if not patch_libutils(lib64):
        raise RuntimeError(f"Failed to patch 64-bit libutils.so (missing pollOnceNs?): {lib64}")
    patched.append("system/lib64/libutils.so")

    if lib32.exists():
        if patch_libutils(lib32):
            patched.append("system/lib/libutils.so")
        else:
            log(f"WARN: 32-bit {lib32} did not export pollOnceNs; skipped")

    log(f"Patched libutils.so for Linux 5.10 epoll_pwait compatibility: {patched}")
    stats["libutils_patched"] = patched


def patch_surfaceflinger_for_hwc23(work_dir: Path, stats: dict) -> None:
    """Patch libsurfaceflinger.so so HidlComposer::getDisplayConnectionType returns Internal (0).

    Eliminates 4-5x/frame UNSUPPORTED (8) ALOGE & HWC 2.3 error-path overhead on SurfaceFlinger's
    real-time compositor thread.
    """
    sf_lib = work_dir / "system_ext" / "lib64" / "libsurfaceflinger.so"
    if not sf_lib.exists():
        raise FileNotFoundError(f"Expected libsurfaceflinger.so not found: {sf_lib}")
    if not patch_surfaceflinger(sf_lib):
        raise RuntimeError(f"Failed to patch HidlComposer::getDisplayConnectionType in {sf_lib}")
    log("Patched system_ext/lib64/libsurfaceflinger.so for HWC 2.3 getDisplayConnectionType")
    stats["surfaceflinger_patched"] = "system_ext/lib64/libsurfaceflinger.so"


def patch_cust_device_features(work_dir: Path, stats: dict) -> None:
    """Tune /product/etc/cust_features/device_features.xml for MT6789 Helio G99.

    Donor rodin sets miui_mtk_perf_boost_config (used by system_server on every scroll and
    Control Center gesture) to 1.0/1.0 GHz CPU and GPU OPP 39 (519 MHz on MT6789's 0..44 OPP
    table). Replace with verified MT6789 powercontable.xml commands: 1.8/2.2 GHz CPU, GPU OPP 4
    (1045 MHz), top-app uclamp.min=50%, latency_sensitive=1, and MTK task_turbo=15. Also marks
    Infinix unsupported for rodin's rear HyperLights LED strip.
    """
    cfg = work_dir / "product" / "etc" / "cust_features" / "device_features.xml"
    if not cfg.exists():
        log("WARN: product/etc/cust_features/device_features.xml not found, skipping cust boost patch")
        return
    tree = ET.parse(cfg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    root = tree.getroot()
    cust = root.find("cust_feature")
    if cust is None:
        raise RuntimeError(f"Expected <cust_feature> element in {cfg}")

    boost_pairs = [
        ("0x00400000", "1800000"),  # Cluster 0 (A55) min 1.8 GHz
        ("0x00400100", "2200000"),  # Cluster 1 (A76) min 2.2 GHz
        ("0x00c00000", "4"),        # Mali-G57 MC2 GPU OPP 4 = 1045 MHz (was 39 = 519 MHz)
        ("0x01408300", "50"),       # PERF_RES_SCHED_UCLAMP_MIN_TA = 50%
        ("0x01404300", "1"),        # PERF_RES_SCHED_PREFER_IDLE_TA = 1
        ("0x01404400", "1"),        # PERF_RES_SCHED_PREFER_IDLE_RT = 1
        ("0x0300c000", "15"),       # PERF_RES_PERF_TASK_TURBO = 15
    ]
    arrays = [node for node in cust.findall("string-array")
              if node.get("name") == "miui_mtk_perf_boost_config"]
    if len(arrays) > 1:
        raise RuntimeError(f"Expected at most one miui_mtk_perf_boost_config in {cfg}, got {len(arrays)}")
    arr = arrays[0] if arrays else ET.SubElement(cust, "string-array", {"name": "miui_mtk_perf_boost_config"})
    for child in list(arr):
        arr.remove(child)
    arr.text = None
    for key, val in boost_pairs:
        ET.SubElement(arr, "item").text = key
        ET.SubElement(arr, "item").text = val

    hl_nodes = [node for node in cust.findall("string")
                if node.get("name") == "hyper_lights_unsupported_brand"]
    if len(hl_nodes) > 1:
        raise RuntimeError(f"Duplicate hyper_lights_unsupported_brand in {cfg}")
    hl = hl_nodes[0] if hl_nodes else ET.SubElement(cust, "string", {"name": "hyper_lights_unsupported_brand"})
    hl.text = "Infinix"

    ET.indent(tree, space="    ")
    tree.write(cfg, encoding="utf-8", xml_declaration=True)
    log("Patched product/etc/cust_features/device_features.xml for MT6789 (1.8/2.2GHz, GPU OPP 4, uclamp/task_turbo)")
    stats["cust_device_features_patched"] = "product/etc/cust_features/device_features.xml"
    stats["miui_mtk_perf_boost_pairs"] = dict(boost_pairs)


def patch_schedboost_config(work_dir: Path, stats: dict) -> None:
    """Tune /system_ext/etc/schedboost_config.xml MTK_GPU_AND_CPU_BOOST_LIST for Helio G99 (MT6789).

    Verified against X6833B's decoded /vendor/etc/powercontable.xml:
      - Cluster 0/1 max: 0x00400000=2000000, 0x00400100=2200000; remove Cluster 2 0x00400200.
      - Replace unsupported Cluster 2 up_rate_limit 0x01438500 -> Cluster 0 0x01438300=100.
      - Mali-G57 MC2 burst GPU floor: 0x00c00000=0 (1100 MHz on X6833B's 0..44 OPP table).
      - Fix 0x01404300 (top-app latency_sensitive) 0 -> 1, add 0x01408300=60 & 0x0300c000=15.
      - Clear unsupported MT6899 keys inside MTK_GAME_POLICY_OPEN_LIST if present.
    """
    cfg = work_dir / "system_ext" / "etc" / "schedboost_config.xml"
    if not cfg.exists():
        log("WARN: system_ext/etc/schedboost_config.xml not found, skipping Helio G99 boost patch")
        return
    tree = ET.parse(cfg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    groups = [node for node in tree.iter("ConfigGroup")
              if node.get("name") == "MTK_GPU_AND_CPU_BOOST_LIST"]
    if len(groups) != 1:
        raise RuntimeError(f"Expected exactly one MTK_GPU_AND_CPU_BOOST_LIST group in {cfg}, got {len(groups)}")
    group = groups[0]
    updates = {"0x00400000": "2000000", "0x00400100": "2200000", "0x00c00000": "0"}
    params = {}
    for key in updates:
        matches = [node for node in group.findall("param") if node.get("key") == key]
        if len(matches) != 1:
            raise RuntimeError(f"Expected exactly one boost param {key} in {cfg}, got {len(matches)}")
        params[key] = matches[0]
    for key, node in params.items():
        node.text = updates[key]

    removed = 0
    had_cluster2_rate = False
    for node in list(group):
        if node.tag == "param" and node.get("key") in ("0x00400200", "0x01438500"):
            if node.get("key") == "0x01438500":
                had_cluster2_rate = True
            group.remove(node)
            removed += 1

    def upsert_param(key: str, val: str) -> None:
        existing = [n for n in group.findall("param") if n.get("key") == key]
        if existing:
            existing[0].text = val
        else:
            el = ET.SubElement(group, "param", {"key": key})
            el.text = val

    if had_cluster2_rate:
        upsert_param("0x01438300", "100")
    for node in group.findall("param"):
        if node.get("key") == "0x01404300":
            node.text = "1"
    upsert_param("0x01408300", "60")
    upsert_param("0x0300c000", "15")

    # Clear unsupported MT6899 game policy commands that log unknown cmd on MT6789
    for grp in tree.iter("ConfigGroup"):
        if grp.get("name") == "MTK_GAME_POLICY_OPEN_LIST":
            for child in list(grp):
                if child.tag == "param" and child.get("key") in ("0x02064a00", "0x02064b00", "0x02064c00"):
                    grp.remove(child)
                    removed += 1

    ET.indent(tree, space="    ")
    tree.write(cfg, encoding="utf-8", xml_declaration=True)
    log("Patched system_ext/etc/schedboost_config.xml for MT6789 (2-cluster 2.0/2.2GHz, GPU OPP 0, uclamp/task_turbo)")
    stats["schedboost_config_patched"] = "system_ext/etc/schedboost_config.xml"
    stats["schedboost_params"] = updates
    stats["schedboost_cluster2_entries_removed"] = removed


def install_x6833b_overlays(
    work_dir: Path, repo_dir: Path, build_tools_dir: Path | None, stats: dict
) -> None:
    """Compile and install X6833B static RRO overlays into product/overlay/."""
    overlays_dir = repo_dir / "overlays"
    framework_res = work_dir / "system" / "system" / "framework" / "framework-res.apk"
    out_dir = work_dir / "product" / "overlay"
    if not overlays_dir.exists():
        log("WARN: overlays directory not found, skipping RRO build")
        return
    if not framework_res.exists():
        raise FileNotFoundError(f"framework-res.apk not found for RRO compilation: {framework_res}")

    cmd = [
        sys.executable,
        str(repo_dir / "scripts" / "build_overlays.py"),
        "--overlays-dir", str(overlays_dir),
        "--framework-res", str(framework_res),
        "--out-dir", str(out_dir),
    ]
    if build_tools_dir:
        cmd.extend(["--tools-dir", str(build_tools_dir)])
    log(f"Building X6833B static RRO overlays -> {out_dir}")
    subprocess.run(cmd, check=True)

    installed = [
        f"{sub.name}.apk"
        for sub in sorted(overlays_dir.iterdir())
        if sub.is_dir() and (out_dir / f"{sub.name}.apk").exists()
    ]
    if len(installed) < 2:
        raise RuntimeError(f"Expected X6833B overlay APKs missing in {out_dir}: {installed}")
    log(f"Installed X6833B overlays: {installed}")
    stats["x6833b_overlays"] = installed


_ERE_SPECIAL = re.compile(r"([.\\+*?\[\]^$(){}|])")


def escape_fc_path(path: str) -> str:
    return _ERE_SPECIAL.sub(r"\\\1", path)


def unescape_fc_path(pat: str) -> str:
    return re.sub(r"\\(.)", r"\1", pat)


def is_valid_selinux_ctx(ctx: str) -> bool:
    c = ctx.strip()
    if not c or any(ch.isspace() for ch in c) or not c.startswith("u:object_r:"):
        return False
    low = c.lower()
    return not ("unlabeled" in low or "<<none>>" in low or "mi_ext" in low)


def load_mi_ext_metadata(work_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Load original UID/GID/mode/caps and SELinux contexts from mi_ext configs for merged files."""
    cfg_dir = work_dir / "config"
    mi_fs: dict[str, str] = {}
    mi_fc: dict[str, str] = {}
    for ln in load_lines(cfg_dir / "mi_ext_fs_config"):
        parts = ln.strip().split(None, 1)
        if len(parts) == 2:
            norm = parts[0].lstrip("/")
            if norm.startswith("mi_ext/"):
                norm = norm[len("mi_ext/"):]
            mi_fs[norm] = parts[1]
    for ln in load_lines(cfg_dir / "mi_ext_file_contexts"):
        parts = ln.strip().split()
        if len(parts) >= 2 and not ln.strip().startswith("#"):
            norm = unescape_fc_path(parts[0]).lstrip("/")
            if norm.startswith("mi_ext/"):
                norm = norm[len("mi_ext/"):]
            mi_fc[norm] = parts[-1]
    return mi_fs, mi_fc


def sync_erofs_configs(work_dir: Path, part: str, mi_fs: dict[str, str], mi_fc: dict[str, str]) -> tuple[Path, Path]:
    """Reconcile extract.erofs config/<part>_fs_config and <part>_file_contexts preserving exact format."""
    cfg_dir = work_dir / "config"
    fs_cfg = cfg_dir / f"{part}_fs_config"
    fc_cfg = cfg_dir / f"{part}_file_contexts"
    part_dir = work_dir / part

    existing_fs_lines = load_lines(fs_cfg)
    existing_fs: dict[str, str] = {}
    for ln in existing_fs_lines:
        s = ln.strip()
        if not s:
            continue
        key = s.split()[0]
        existing_fs[key] = s

    existing_fc = load_lines(fc_cfg)
    fc_exact: set[str] = set()
    fc_unescaped: set[str] = set()
    for ln in existing_fc:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        pat = s.split()[0]
        fc_exact.add(pat)
        fc_unescaped.add(unescape_fc_path(pat))

    # Walk partition once
    walk_entries: list[tuple[str, Path]] = []
    for root, dirs, files in os.walk(part_dir, followlinks=False):
        dirs.sort()
        files.sort()
        rel_root = Path(root).relative_to(part_dir)
        for name in dirs + files:
            rel = (rel_root / name).as_posix()
            walk_entries.append((rel, Path(root) / name))

    # Auto-detect exact key format used by extract.erofs (e.g. erofs-tools v1.9.4 uses "/<rel>" or "/<part>/<rel>")
    sample_rels = [rel for rel, _ in walk_entries[:200]]
    fs_templates = [
        ("slash_rel", lambda r: f"/{r}"),
        ("slash_part_rel", lambda r: f"/{part}/{r}"),
        ("bare_rel", lambda r: r),
        ("bare_part_rel", lambda r: f"{part}/{r}"),
    ]
    fs_scores = {name: sum(1 for r in sample_rels if fn(r) in existing_fs) for name, fn in fs_templates}
    best_fs_name, best_fs_fn = max(fs_templates, key=lambda kv: fs_scores[kv[0]])

    fc_templates = [
        ("slash_rel", lambda r: f"/{r}"),
        ("slash_part_rel", lambda r: f"/{part}/{r}"),
    ]
    fc_scores = {name: sum(1 for r in sample_rels if fn(r) in fc_unescaped) for name, fn in fc_templates}
    best_fc_name, best_fc_fn = max(fc_templates, key=lambda kv: fc_scores[kv[0]])

    # Determine mount point for mkfs.erofs matching the detected fs_config/file_contexts prefix
    mount_point = f"/{part}" if "part_rel" in best_fs_name else "/"
    mkfs_opts_file = cfg_dir / f"{part}_mkfs_options"
    if mkfs_opts_file.exists():
        m = re.search(r"--mount-point[=\s]+(\S+)", mkfs_opts_file.read_text(encoding="utf-8", errors="replace"))
        if m:
            mount_point = m.group(1).strip('"\'')
    (cfg_dir / f"{part}_mount_point").write_text(mount_point + "\n", encoding="utf-8")

    log(
        f"[{part}] detected fs_config={best_fs_name} ({fs_scores[best_fs_name]}/{len(sample_rels)}), "
        f"file_contexts={best_fc_name} ({fc_scores[best_fc_name]}/{len(sample_rels)}), mount_point={mount_point}"
    )

    # Preserve root / lost+found header entries from original fs_config
    new_fs_lines: list[str] = []
    header_keys = ("/", "/lost+found", part, f"/{part}", f"{part}/lost+found", f"/{part}/lost+found")
    seen_keys: set[str] = set()
    for hk in header_keys:
        if hk in existing_fs and hk not in seen_keys:
            new_fs_lines.append(existing_fs[hk])
            seen_keys.add(hk)
    if not new_fs_lines:
        new_fs_lines.append("/ 0 0 0755")

    matched_fs = 0
    added_fs = 0
    added_fc = 0
    for rel, full in walk_entries:
        fs_key = best_fs_fn(rel)
        if fs_key in existing_fs:
            new_fs_lines.append(existing_fs[fs_key])
            matched_fs += 1
        else:
            # Check if this entry was merged from mi_ext (preserve original mi_ext mode/caps!)
            mi_rel = f"product/{rel}" if part == "product" else (rel if part == "system" else f"system_ext/{rel}")
            if mi_rel in mi_fs:
                new_fs_lines.append(f"{fs_key} {mi_fs[mi_rel]}")
            else:
                if full.is_symlink():
                    uid_gid_mode = "0 0 0644"
                elif full.is_dir():
                    uid_gid_mode = "0 2000 0755" if rel.endswith("/bin") or rel == "bin" else "0 0 0755"
                elif "/bin/" in f"/{rel}" or rel.endswith(".sh"):
                    uid_gid_mode = "0 2000 0755"
                else:
                    uid_gid_mode = "0 0 0644"
                new_fs_lines.append(f"{fs_key} {uid_gid_mode}")
            added_fs += 1

        fc_raw = best_fc_fn(rel)
        if fc_raw not in fc_unescaped:
            fc_pat = "/" + escape_fc_path(fc_raw.lstrip("/"))
            if fc_pat not in fc_exact:
                mi_rel = f"product/{rel}" if part == "product" else (rel if part == "system" else f"system_ext/{rel}")
                cand_ctx = mi_fc.get(mi_rel, "")
                if is_valid_selinux_ctx(cand_ctx):
                    ctx = cand_ctx
                elif part == "system" and "/" not in rel:
                    ctx = "u:object_r:rootfs:s0"
                elif "/lib/" in f"/{rel}" or "/lib64/" in f"/{rel}":
                    ctx = "u:object_r:system_lib_file:s0"
                else:
                    ctx = "u:object_r:system_file:s0"
                existing_fc.append(f"{fc_pat} {ctx}")
                fc_exact.add(fc_pat)
                fc_unescaped.add(fc_raw)
                added_fc += 1

    total_entries = len(walk_entries)
    hit_pct = (100.0 * matched_fs / total_entries) if total_entries else 100.0
    log(
        f"Synced {part} EROFS configs: preserved {matched_fs}/{total_entries} ({hit_pct:.1f}%), "
        f"+{added_fs} fs_config, +{added_fc} file_contexts"
    )
    if existing_fs and total_entries >= 50 and hit_pct < 80.0:
        sample_existing = list(existing_fs.keys())[:8]
        raise RuntimeError(
            f"fs_config match rate for {part} is only {hit_pct:.1f}%! "
            f"Refusing to pack broken permissions. Sample existing keys: {sample_existing}, sample rels: {sample_rels[:5]}"
        )

    write_lines(fs_cfg, new_fs_lines)
    write_lines(fc_cfg, existing_fc)
    return fs_cfg, fc_cfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", required=True, type=Path)
    ap.add_argument("--repo-dir", required=True, type=Path)
    ap.add_argument("--vndk31-apex", type=Path, default=None)
    ap.add_argument("--build-tools-dir", type=Path, default=None)
    ap.add_argument("--skip-debloat", action="store_true")
    ap.add_argument("--performance-build", action="store_true",
                    help="Use ro.debuggable=0 to avoid Xiaomi automatic transition stack tracing; limits debug features")
    args = ap.parse_args()

    stats: dict = {"target": "Infinix-X6833B", "donor": "rodin-OS4.0.5.0.XOJCNXM"}
    merge_mi_ext(args.work_dir, stats)
    if not args.skip_debloat:
        apply_debloat(args.work_dir, args.repo_dir / "config" / "debloat.txt", stats)
    promote_core_china_apps(args.work_dir, stats)
    patch_props(args.work_dir, stats, performance_build=args.performance_build)
    patch_device_features_xml(args.work_dir, stats)
    patch_cust_device_features(args.work_dir, stats)
    patch_kernel510_init_shims(args.work_dir, args.repo_dir, stats)
    patch_vintf_vndk31(args.work_dir, args.vndk31_apex, stats)
    patch_libutils_for_kernel510(args.work_dir, stats)
    patch_surfaceflinger_for_hwc23(args.work_dir, stats)
    patch_schedboost_config(args.work_dir, stats)
    install_x6833b_overlays(args.work_dir, args.repo_dir, args.build_tools_dir, stats)

    mi_fs, mi_fc = load_mi_ext_metadata(args.work_dir)
    for part in ("system", "product", "system_ext"):
        if (args.work_dir / part).exists():
            sync_erofs_configs(args.work_dir, part, mi_fs, mi_fc)

    report_path = args.work_dir / "port_report.json"
    report_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    log(f"Porting step completed cleanly -> {report_path}")


if __name__ == "__main__":
    main()
