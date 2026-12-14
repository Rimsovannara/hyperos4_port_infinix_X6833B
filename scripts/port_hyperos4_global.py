#!/usr/bin/env python3
"""HyperOS 4 Global (Android 17 / emerald_r_global OS4.0.1.0.XFOMIXM) -> Infinix Note 30 (X6833B) Porting Engine.

Runs on Linux x86_64 against extracted trees from emerald_r_global's official HyperOS 4 Global OTA
(exact 1:1 MediaTek Helio G99 MT6789 + Mali-G57 MC2 SoC match!):
  1. Merges mi_ext (and mi_product if present) into system/product/system_ext with symlinks.
  2. Applies Global debloat (removes FindDevice TEE crash, emerald/IR/UWB conflicts, ad/sponsor junk;
     preserves full GMS, Play Store, Khmer & all Global languages, and HyperOS 4 core apps).
  3. Generates product/etc/device_features/Infinix-X6833B.xml for X6833B 1080x2460 120/90/60Hz IPS LCD & side FP.
  4. Patches build.props for X6833B (460dpi, HyperOS 4 Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI,
     single-pass Kawase blur, 120Hz Champion SF pacing, VNDK 31, NXP HIDL 1.2 NFC fix, early ADB).
  5. Tunes MTK PowerHAL/schedboost XMLs for MT6789 Helio G99.
  6. Patches Linux 5.10 BPF/apexd/iorapd init RCs & installs Helio G99 Champion 120Hz init.x6833b_hyperos4.rc.
  7. Registers VNDK 31 in system_ext VINTF manifest.
  8. Patches 64-bit and 32-bit libutils.so for Linux 5.10 epoll_pwait compatibility & HWC 2.3 libsurfaceflinger.so.
  9. Compiles & installs signed X6833BFrameworkResOverlay.apk + MiuiFrameworkResOverlay.apk.
 10. Reconciles EROFS fs_config & file_contexts cleanly (sanitizing <<none>>/unlabeled mi_ext contexts
     and preserving hyphenated POSIX ERE paths like /priv-app & /data-app) for mkfs.erofs repacking.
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
    print(f"[port_hyperos4_global] {msg}", flush=True)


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
        out.append("# Added by HyperOS 4 Global X6833B port pipeline")
        out.extend(missing)
    write_lines(prop_path, out)
    return len(updates)


def copy_tree_merge(src: Path, dst: Path) -> list[Path]:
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
    total_merged = 0
    if mi_ext.exists():
        log("Merging mi_ext into product, system/system, and system_ext...")
        mappings = [
            (mi_ext / "product", work_dir / "product"),
            (mi_ext / "system", work_dir / "system" / "system"),
            (mi_ext / "system_ext", work_dir / "system_ext"),
        ]
        for src, dst in mappings:
            if src.exists():
                copied = copy_tree_merge(src, dst)
                total_merged += len(copied)
                log(f"  merged {src.relative_to(work_dir)} -> {dst.relative_to(work_dir)} ({len(copied)} entries)")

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
    else:
        log("INFO: mi_ext directory not present in donor, skipping mi_ext merge")

    if (work_dir / "system" / "system").exists():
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
        for m in glob.glob(str(work_dir / pat)):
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


def patch_device_features_xml(work_dir: Path, stats: dict) -> None:
    """Generate /product/etc/device_features/Infinix-X6833B.xml for X6833B IPS LCD + MT6789.

    emerald_r_global splits device_features across donor vendor/etc/device_features/emerald.xml
    (full 100+ HyperOS 4 flags including screen_effect_supported) and product/etc/device_features/
    emerald.xml (camera overrides). Since X6833B retains stock Infinix vendor, we merge
    donor_vendor_features/emerald*.xml with product/etc/device_features/emerald*.xml and apply
    safe X6833B IPS LCD / side-FP overrides.
    """
    feat_dir = work_dir / "product" / "etc" / "device_features"
    dst = feat_dir / "Infinix-X6833B.xml"

    vendor_feat_dir = work_dir / "donor_vendor_features"
    vendor_src = None
    if vendor_feat_dir.exists():
        for name in ("emerald.xml", "emerald_r.xml", "tanzanite.xml"):
            if (vendor_feat_dir / name).exists():
                vendor_src = vendor_feat_dir / name
                break
        if vendor_src is None:
            vxmls = sorted(vendor_feat_dir.glob("*.xml"))
            if vxmls:
                vendor_src = vxmls[0]

    candidates = [feat_dir / "emerald.xml", feat_dir / "emerald_r.xml", feat_dir / "tanzanite.xml"]
    prod_src = next((c for c in candidates if c.exists()), None)
    if prod_src is None and feat_dir.exists():
        xmls = sorted(p for p in feat_dir.glob("*.xml") if p.name != "Infinix-X6833B.xml")
        if xmls:
            prod_src = xmls[0]

    src = vendor_src or prod_src
    if src is None:
        raise FileNotFoundError(f"Donor device_features XML not found in {feat_dir} or {vendor_feat_dir}")

    tree = ET.parse(src, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    root = tree.getroot()

    if vendor_src is not None and prod_src is not None:
        prod_tree = ET.parse(prod_src, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        for node in list(prod_tree.getroot()):
            name = node.get("name")
            if not name:
                continue
            for existing in [n for n in root if n.get("name") == name]:
                root.remove(existing)
            root.append(node)

    def feature(tag: str, name: str) -> ET.Element:
        matches = [node for node in root if node.get("name") == name]
        if len(matches) > 1:
            for extra in matches[1:]:
                root.remove(extra)
        if matches and matches[0].tag == tag:
            return matches[0]
        if matches:
            root.remove(matches[0])
        return ET.SubElement(root, tag, {"name": name})

    updates = {
        # CRITICAL: Enables DisplayFeatureManagerService ("displayfeature" binder service),
        # preventing com.miui.powerkeeper DisplayFeatureManager.setScreenEffect() NPE crash loop.
        ("integer", "screen_effect_supported"): "1",
        ("bool", "support_displayfeature_hidl"): "false",
        ("bool", "is_mediatek"): "true",
        # X6833B IPS LCD + side FP (disable donor AMOLED AOD, FOD, IR, OLED HDR/DC flags)
        ("bool", "support_aod"): "false",
        ("bool", "support_aod_fullscreen"): "false",
        ("bool", "aod_support_ambient_display_clock"): "false",
        ("bool", "support_ir"): "false",
        ("integer", "fod_solution"): "0",
        ("bool", "support_screen_fingerprint"): "false",
        ("bool", "is_oled"): "false",
        ("bool", "support_oled_panel"): "false",
        ("bool", "support_dc_backlight"): "false",
        ("bool", "support_hdr_hbm_brighten"): "false",
        ("bool", "support_dolby_version_brighten"): "false",
        ("bool", "support_manual_brightness_boost"): "false",
        ("bool", "support_hdr_enhance"): "false",
        ("bool", "support_gallery_hdr"): "false",
        ("bool", "support_true_color"): "false",
        ("bool", "support_truetone"): "false",
        ("bool", "support_display_expert_mode"): "false",
        ("bool", "support_smart_fps"): "false",
        ("bool", "support_video_dfps"): "false",
        ("bool", "support_power_seg_bpf_track"): "false",
        ("bool", "support_power_seg_thermal_log_track"): "false",
        ("integer", "cpu_max_freq"): "220",
        ("integer", "defaultFps"): "120",
    }
    for (tag, name), value in updates.items():
        feature(tag, name).text = value

    fps = feature("integer-array", "fpsList")
    for item in list(fps):
        fps.remove(item)
    fps.text = None
    for value in ("120", "90", "60"):
        ET.SubElement(fps, "item").text = value

    applied = len(updates) + 1
    feat_dir.mkdir(parents=True, exist_ok=True)
    ET.indent(tree, space="    ")
    tree.write(dst, encoding="utf-8", xml_declaration=True)
    total_nodes = sum(1 for n in root if isinstance(n.tag, str))
    log(
        f"Generated {dst.relative_to(work_dir)} from "
        f"{'vendor+' + prod_src.name if (vendor_src and prod_src) else src.name} "
        f"({total_nodes} total features, {applied} X6833B adjustments)"
    )
    stats["device_features_source"] = src.name
    stats["device_features_vendor_base"] = bool(vendor_src)
    stats["device_features_total_entries"] = total_nodes
    stats["device_features_xml"] = "product/etc/device_features/Infinix-X6833B.xml"
    stats["device_features_adjustments"] = applied


def patch_props(work_dir: Path, stats: dict, *, performance_build: bool = True) -> None:
    sys_prop = work_dir / "system" / "system" / "build.prop"
    prod_prop = work_dir / "product" / "etc" / "build.prop"
    sext_prop = work_dir / "system_ext" / "etc" / "build.prop"

    c_prod = comment_props(prod_prop, [
        r"ro\.miui\.cust_erofs",
        r"ro\.miui\.has_cust_partition",
        r"ro\.miui\.cust_img_path",
        r"ro\.miui\.product_to_cust",
        r"ro\.miui\.support\.system\.app\.uninstall\.v2",
        r"ro\.display\.enable_pwm_switch",
        r"ro\.miui\.cust_dm_path",
        r"ro\.miui\.restrict_imei",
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

    sys_updates = {
        "ro.product.system.brand": "Infinix",
        "ro.product.system.manufacturer": "INFINIX",
        "ro.product.system.device": "Infinix-X6833B",
        "ro.product.system.model": "Infinix NOTE 30",
        "ro.product.system.name": "X6833B-GL",
        "ro.sf.lcd_density": "460",
        "ro.treble.enabled": "true",
        "ro.adb.secure": "0",
        "ro.debuggable": "0" if performance_build else "1",
        "ro.secure": "1",
        "persist.sys.usb.config": "mtp,adb",
        "ro.control_privapp_permissions": "log",
        # NXP HIDL 1.2 NFC compatibility on Android 16/17 NfcNci (prevents NCI_ANDROID_GET_CAPS timeout SIGABRT)
        "ro.nfc.get_caps_supported": "false",
        "ro.nfc.observe_mode_supported": "false",
        # Mali-G57 MC2 native Skia Vulkan HWUI + SkiaGL RenderEngine with single-pass Kawase blur
        "ro.hwui.use_vulkan": "true",
        "debug.hwui.renderer": "skiavk",
        "debug.renderengine.backend": "skiagl",
        "debug.renderengine.blur_algorithm": "kawase",
        "ro.vndk.version": "31",
        "ro.product.vndk.version": "31",
        "ro.vendor.transsion.backlight_hal.optimization": "1",
        # Live-verified HyperOS 4 Helio G99 Champion 120Hz SurfaceFlinger pacing + 2ms HWC min duration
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
        "debug.sf.enable_gl_backpressure": "0",
        "debug.hwui.initialize_gl_always": "1",
        "ro.surface_flinger.max_frame_buffer_acquired_buffers": "4",
        "ro.surface_flinger.has_wide_color_display": "false",
        "ro.surface_flinger.enable_frame_rate_override": "false",
        "ro.surface_flinger.supports_background_blur": "1",
        "ro.surface_flinger.uclamp.min": "350",
        "ro.surface_flinger.set_touch_timer_ms": "1100",
        "ro.surface_flinger.game_default_frame_rate_override": "120",
        "vendor.debug.sf.cpupolicy": "0",
        # LMK PSI responsiveness
        "ro.lmk.psi_complete_stall_ms": "50",
        "ro.lmk.psi_partial_stall_ms": "70",
        "ro.lmk.thrashing_limit": "30",
        "ro.lmk.thrashing_limit_decay": "2",
        "ro.lmk.swap_free_low_percentage": "30",
        "ro.lmk.swap_compression_ratio": "3",
        # Disable iorapd (5.10 kernel lacks Xiaomi /dev/iorap_dev)
        "ro.iorapd.enable": "false",
        "persist.sys.stability.PrereadEnable": "false",
        # USAP Zygote pre-fork pool + LITTLE-core dex2oat isolation
        "dalvik.vm.usap_pool_enabled": "true",
        "dalvik.vm.usap_pool_size_max": "3",
        "dalvik.vm.usap_pool_size_min": "1",
        "dalvik.vm.usap_refill_threshold": "1",
        "persist.device_config.runtime_native.usap_pool_enabled": "true",
        "dalvik.vm.dex2oat-threads": "4",
        "dalvik.vm.background-dex2oat-threads": "2",
        "dalvik.vm.boot-dex2oat-threads": "4",
        "dalvik.vm.dex2oat-cpu-set": "0,1,2,3,4,5",
        "dalvik.vm.background-dex2oat-cpu-set": "0,1,2,3",
        "persist.dalvik.vm.dex2oat-threads": "4",
        "persist.vendor.mdlog.need_dump": "0",
        "persist.vendor.MB.wifisalog": "0",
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
        "ro.miui.product.home": "com.miui.home",
        # Full HyperOS 4 Visual Engine: Liquid Glass / Soft Glass / Blur v4 / Bionic Material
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
        # Pin HyperOS animator render threads strictly to MT6789 BIG Cortex-A76 cores (6-7)
        "persist.sys.miui_animator_sched.bigcores": "6-7",
        "persist.sys.miui_animator_sched.big_prime_cores": "6-7",
        "persist.sys.speedui_uclamp_min": "570",
        "persist.sys.enable_rtmode_uclamp": "true",
        "persist.sys.usap_pool_enabled": "true",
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
        "persist.sys.misight.testmode": "Commerical" if performance_build else "InnerUser",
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
            "persist.sys.stability.window_monitor.enabled": "false",
            "persist.sys.stability.nativehang.enable": "false",
            "persist.sys.stability.nativehangII.enable": "false",
            "persist.sys.stability.report_app_launch.enable": "false",
        })

    # Mirror critical startup ro.*/debug.*/dalvik.* properties into product/etc/build.prop
    # (evaluated AFTER stock vendor/build.prop so they override vendor defaults cleanly).
    perf_updates = {
        k: v for k, v in sys_updates.items()
        if k.startswith((
            "ro.surface_flinger.", "ro.lmk.", "ro.hwui.", "ro.nfc.",
            "debug.sf.", "vendor.debug.sf.", "debug.hwui.",
            "debug.renderengine.", "dalvik.vm.",
        ))
        or k in {
            "persist.device_config.runtime_native.usap_pool_enabled",
            "persist.sys.stability.PrereadEnable",
            "ro.iorapd.enable",
            "ro.debuggable",
            "ro.vendor.transsion.backlight_hal.optimization",
        }
    }
    set_props(prod_prop, perf_updates)
    stats["build_profile"] = "performance" if performance_build else "debug"
    stats["props_commented"] = c_prod + c_sys + c_sext
    log(f"Patched build.props (commented {stats['props_commented']} donor props)")


def patch_cust_and_schedboost(work_dir: Path, stats: dict) -> None:
    """Tune MTK perf boost configs if present on donor."""
    cfg = work_dir / "product" / "etc" / "cust_features" / "device_features.xml"
    if cfg.exists():
        tree = ET.parse(cfg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        cust = tree.getroot().find("cust_feature")
        if cust is not None:
            boost_pairs = [
                ("0x00400000", "1800000"),
                ("0x00400100", "2200000"),
                ("0x00c00000", "4"),
                ("0x01408300", "50"),
                ("0x01404300", "1"),
                ("0x01404400", "1"),
                ("0x0300c000", "15"),
            ]
            arrays = [n for n in cust.findall("string-array") if n.get("name") == "miui_mtk_perf_boost_config"]
            arr = arrays[0] if arrays else ET.SubElement(cust, "string-array", {"name": "miui_mtk_perf_boost_config"})
            for child in list(arr):
                arr.remove(child)
            arr.text = None
            for k, v in boost_pairs:
                ET.SubElement(arr, "item").text = k
                ET.SubElement(arr, "item").text = v
            ET.indent(tree, space="    ")
            tree.write(cfg, encoding="utf-8", xml_declaration=True)
            stats["cust_device_features_patched"] = True
            log("Patched product/etc/cust_features/device_features.xml for MT6789")

    scfg = work_dir / "system_ext" / "etc" / "schedboost_config.xml"
    if scfg.exists():
        tree = ET.parse(scfg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        groups = [n for n in tree.iter("ConfigGroup") if n.get("name") == "MTK_GPU_AND_CPU_BOOST_LIST"]
        if len(groups) == 1:
            grp = groups[0]
            for k, v in (("0x00400000", "2000000"), ("0x00400100", "2200000"), ("0x00c00000", "0"), ("0x01404300", "1")):
                for p in grp.findall("param"):
                    if p.get("key") == k:
                        p.text = v
            for node in list(grp):
                if node.tag == "param" and node.get("key") in ("0x00400200", "0x01438500"):
                    grp.remove(node)
            for k, v in (("0x01408300", "60"), ("0x0300c000", "15")):
                existing = [n for n in grp.findall("param") if n.get("key") == k]
                if existing:
                    existing[0].text = v
                else:
                    ET.SubElement(grp, "param", {"key": k}).text = v
            ET.indent(tree, space="    ")
            tree.write(scfg, encoding="utf-8", xml_declaration=True)
            stats["schedboost_config_patched"] = True
            log("Patched system_ext/etc/schedboost_config.xml for MT6789")


def patch_kernel510_init_shims(work_dir: Path, repo_dir: Path, stats: dict) -> None:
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
        if "bpf" in rc.name:
            txt = re.sub(r"^\s*critical\b.*$", "    # [X6833B-5.10] disabled critical", txt, flags=re.M)
            txt = re.sub(
                r"^(\s*)wait_for_prop\s+bpf\.progs_loaded\s+1\s*$",
                r"\1# [X6833B-5.10] non-blocking fallback on Linux 5.10\n\1setprop bpf.progs_loaded 1",
                txt,
                flags=re.M,
            )
        if rc.name == "init.launch_boost.rc":
            if not re.search(r"^\s*disabled\s*$", txt, flags=re.M):
                txt = re.sub(
                    r"^(service\s+iorapd\b.*)$",
                    r"\1\n    disabled  # [X6833B-5.10] no /dev/iorap_dev",
                    txt,
                    count=1,
                    flags=re.M,
                )
            txt = re.sub(r"^(\s*)start\s+iorapd\s*$", r"\1# [X6833B-5.10] disabled start iorapd", txt, flags=re.M)
        if txt != orig:
            rc.write_text(txt, encoding="utf-8")
            patched_rcs.append(rc.relative_to(work_dir).as_posix())

    init_dir = work_dir / "system" / "system" / "etc" / "init"
    rc_src = repo_dir / "patches" / "init.x6833b_hyperos4.rc"
    if rc_src.exists() and init_dir.exists():
        shutil.copy2(rc_src, init_dir / "init.x6833b_hyperos4.rc")
        patched_rcs.append("system/system/etc/init/init.x6833b_hyperos4.rc(added)")

    log(f"Applied kernel 5.10 init shims: {patched_rcs}")
    stats["patched_init_rcs"] = patched_rcs


def patch_vintf_vndk31(work_dir: Path, stats: dict) -> None:
    sext_manifest = work_dir / "system_ext" / "etc" / "vintf" / "manifest.xml"
    if sext_manifest.exists():
        txt = sext_manifest.read_text(encoding="utf-8", errors="replace")
        if "<version>31</version>" not in txt and "</manifest>" in txt:
            block = "    <vendor-ndk>\n        <version>31</version>\n    </vendor-ndk>\n</manifest>"
            sext_manifest.write_text(txt.replace("</manifest>", block, 1), encoding="utf-8")
            log("Added <vendor-ndk><version>31</version></vendor-ndk> to system_ext/etc/vintf/manifest.xml")
            stats["vintf_vndk31_added"] = True


def patch_libutils_for_kernel510(work_dir: Path, stats: dict) -> None:
    """Patch 64-bit and 32-bit libutils.so so Android 17 Looper avoids epoll_pwait2 (ENOSYS on 5.10)."""
    patched: list[str] = []
    for rel in ("system/system/lib64/libutils.so", "system/system/lib/libutils.so"):
        lib = work_dir / rel
        if not lib.exists():
            continue
        if patch_libutils(lib):
            patched.append(rel)
        elif b"epoll_pwait2" in lib.read_bytes():
            raise RuntimeError(f"{rel} references epoll_pwait2 but lacks Looper::pollOnceNs symbol!")
        else:
            log(f"INFO: {rel} does not use epoll_pwait2; no patch required")
    stats["libutils_patched"] = patched
    log(f"libutils epoll_pwait2 patch result: {patched}")


def patch_surfaceflinger_for_hwc23(work_dir: Path, stats: dict) -> None:
    """Search both system_ext/lib64 and system/system/lib64 for libsurfaceflinger.so HWC 2.3 patch."""
    candidates = [
        work_dir / "system_ext" / "lib64" / "libsurfaceflinger.so",
        work_dir / "system" / "system" / "lib64" / "libsurfaceflinger.so",
    ]
    sf_lib = next((p for p in candidates if p.exists()), None)
    if sf_lib is None:
        log("WARN: libsurfaceflinger.so not found in standard paths; skipping HWC 2.3 patch")
        stats["surfaceflinger_patched"] = None
        return
    if patch_surfaceflinger(sf_lib):
        rel = sf_lib.relative_to(work_dir).as_posix()
        log(f"Patched {rel} for HWC 2.3 getDisplayConnectionType")
        stats["surfaceflinger_patched"] = rel
    else:
        log(f"INFO: HidlComposer::getDisplayConnectionType symbol not present in {sf_lib}; skipped")
        stats["surfaceflinger_patched"] = "not_needed"


def install_x6833b_overlays(work_dir: Path, repo_dir: Path, build_tools_dir: Path | None, stats: dict) -> None:
    overlays_dir = repo_dir / "overlays"
    framework_res = work_dir / "system" / "system" / "framework" / "framework-res.apk"
    out_dir = work_dir / "product" / "overlay"
    if not overlays_dir.exists() or not framework_res.exists():
        raise FileNotFoundError(f"Missing overlays ({overlays_dir}) or framework-res.apk ({framework_res})")

    cmd = [
        sys.executable,
        str(repo_dir / "scripts" / "build_overlays.py"),
        "--overlays-dir", str(overlays_dir),
        "--framework-res", str(framework_res),
        "--out-dir", str(out_dir),
    ]
    if build_tools_dir:
        cmd.extend(["--tools-dir", str(build_tools_dir)])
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
    """Escape only POSIX ERE metacharacters for file_contexts (never '-' or '/')."""
    return _ERE_SPECIAL.sub(r"\\\1", path)


def unescape_fc_path(pat: str) -> str:
    return re.sub(r"\\(.)", r"\1", pat)


def is_valid_selinux_ctx(ctx: str) -> bool:
    """Accept only real Android SELinux file contexts; reject <<none>>, unlabeled, and mi_ext labels."""
    c = ctx.strip()
    if not c or any(ch.isspace() for ch in c):
        return False
    if not c.startswith("u:object_r:"):
        return False
    low = c.lower()
    if "unlabeled" in low or "<<none>>" in low or "mi_ext" in low:
        return False
    return True


def is_safe_system_ctx(ctx: str) -> bool:
    return ctx in {
        "u:object_r:system_file:s0",
        "u:object_r:system_lib_file:s0",
        "u:object_r:system_aconfig_storage_file:s0",
        "u:object_r:system_seccomp_policy_file:s0",
        "u:object_r:system_security_cacerts_file:s0",
        "u:object_r:system_linker_exec:s0",
        "u:object_r:system_bootstrap_lib_file:s0",
    }


def default_selinux_ctx(part: str, rel: str) -> str:
    norm = rel.lstrip("/")
    if part != "system" and norm.startswith(f"{part}/"):
        norm = norm[len(part) + 1:]
    if part == "system" and "/" not in norm:
        return "u:object_r:rootfs:s0"
    if "/lib/" in f"/{norm}" or "/lib64/" in f"/{norm}" or norm.endswith(".so"):
        return "u:object_r:system_lib_file:s0"
    return "u:object_r:system_file:s0"


def load_extra_metadata(work_dir: Path, extra_parts: tuple[str, ...]) -> tuple[dict[str, str], dict[str, str]]:
    cfg_dir = work_dir / "config"
    extra_fs: dict[str, str] = {}
    extra_fc: dict[str, str] = {}
    for ep in extra_parts:
        for ln in load_lines(cfg_dir / f"{ep}_fs_config"):
            parts = ln.strip().split(None, 1)
            if len(parts) == 2:
                norm = parts[0].lstrip("/")
                if norm.startswith(f"{ep}/"):
                    norm = norm[len(ep) + 1:]
                extra_fs[norm] = parts[1]
        for ln in load_lines(cfg_dir / f"{ep}_file_contexts"):
            parts = ln.strip().split()
            if len(parts) >= 2 and not ln.strip().startswith("#"):
                ctx = parts[-1]
                if not is_valid_selinux_ctx(ctx):
                    continue
                norm = unescape_fc_path(parts[0]).lstrip("/")
                if norm.startswith(f"{ep}/"):
                    norm = norm[len(ep) + 1:]
                extra_fc[norm] = ctx
    return extra_fs, extra_fc


def sync_erofs_configs(work_dir: Path, part: str, extra_fs: dict[str, str], extra_fc: dict[str, str]) -> tuple[Path, Path]:
    cfg_dir = work_dir / "config"
    fs_cfg = cfg_dir / f"{part}_fs_config"
    fc_cfg = cfg_dir / f"{part}_file_contexts"
    part_dir = work_dir / part

    existing_fs: dict[str, str] = {}
    for ln in load_lines(fs_cfg):
        s = ln.strip()
        if s:
            existing_fs[s.split()[0]] = s

    existing_fc: list[str] = []
    fc_exact: set[str] = set()
    fc_unescaped: set[str] = set()
    sanitized_fc = 0
    for ln in load_lines(fc_cfg):
        s = ln.strip()
        if not s or s.startswith("#"):
            existing_fc.append(ln)
            continue
        parts = s.split()
        pat = parts[0]
        ctx = parts[-1] if len(parts) >= 2 else ""
        unesc = unescape_fc_path(pat)
        if not is_valid_selinux_ctx(ctx):
            ctx = default_selinux_ctx(part, unesc)
            existing_fc.append(f"{pat} {ctx}")
            sanitized_fc += 1
        else:
            existing_fc.append(ln)
        fc_exact.add(pat)
        fc_unescaped.add(unesc)

    walk_entries: list[tuple[str, Path]] = []
    for root, dirs, files in os.walk(part_dir, followlinks=False):
        dirs.sort()
        files.sort()
        rel_root = Path(root).relative_to(part_dir)
        for name in dirs + files:
            rel = (rel_root / name).as_posix()
            walk_entries.append((rel, Path(root) / name))

    sample_rels = [rel for rel, _ in walk_entries[:200]]
    fs_templates = [
        ("slash_rel", lambda r: f"/{r}"),
        ("slash_part_rel", lambda r: f"/{part}/{r}"),
        ("bare_rel", lambda r: r),
        ("bare_part_rel", lambda r: f"{part}/{r}"),
    ]
    fs_scores = {name: sum(1 for r in sample_rels if fn(r) in existing_fs) for name, fn in fs_templates}
    best_fs_name, best_fs_fn = max(fs_templates, key=lambda kv: fs_scores[kv[0]])

    mount_point = f"/{part}" if "part_rel" in best_fs_name else "/"
    mkfs_opts_file = cfg_dir / f"{part}_mkfs_options"
    if mkfs_opts_file.exists():
        m = re.search(r"--mount-point[=\s]+(\S+)", mkfs_opts_file.read_text(encoding="utf-8", errors="replace"))
        if m:
            mount_point = m.group(1).strip('"\'')
    elif (cfg_dir / f"{part}_mount_point").exists():
        mp_txt = (cfg_dir / f"{part}_mount_point").read_text(encoding="utf-8").strip()
        if mp_txt:
            mount_point = mp_txt
    (cfg_dir / f"{part}_mount_point").write_text(mount_point + "\n", encoding="utf-8")

    mp_norm = mount_point.rstrip("/")
    best_fc_fn = (lambda r: f"/{r}") if not mp_norm else (lambda r: f"{mp_norm}/{r}")
    root_fc = "/" if not mp_norm else mp_norm
    if root_fc not in fc_unescaped:
        root_ctx = "u:object_r:rootfs:s0" if part == "system" else "u:object_r:system_file:s0"
        existing_fc.insert(0, f"{root_fc} {root_ctx}")
        fc_exact.add(root_fc)
        fc_unescaped.add(root_fc)

    new_fs_lines: list[str] = []
    seen_keys: set[str] = set()
    for hk in ("/", "/lost+found", part, f"/{part}", f"{part}/lost+found", f"/{part}/lost+found"):
        if hk in existing_fs and hk not in seen_keys:
            new_fs_lines.append(existing_fs[hk])
            seen_keys.add(hk)
    if not new_fs_lines:
        new_fs_lines.append(f"{mount_point} 0 0 0755")

    matched_fs = 0
    fallback_fs = 0
    added_fc = 0
    for rel, full in walk_entries:
        fs_key = best_fs_fn(rel)
        mi_rel = f"product/{rel}" if part == "product" else (rel if part == "system" else f"system_ext/{rel}")
        if fs_key in existing_fs:
            new_fs_lines.append(existing_fs[fs_key])
            matched_fs += 1
        elif mi_rel in extra_fs:
            new_fs_lines.append(f"{fs_key} {extra_fs[mi_rel]}")
            matched_fs += 1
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
            fallback_fs += 1

        fc_raw = best_fc_fn(rel)
        if fc_raw not in fc_unescaped:
            fc_pat = "/" + escape_fc_path(fc_raw.lstrip("/"))
            if fc_pat not in fc_exact:
                cand_ctx = extra_fc.get(mi_rel, "")
                if is_safe_system_ctx(cand_ctx):
                    ctx = cand_ctx
                else:
                    ctx = default_selinux_ctx(part, rel)
                existing_fc.append(f"{fc_pat} {ctx}")
                fc_exact.add(fc_pat)
                fc_unescaped.add(fc_raw)
                added_fc += 1

    total_entries = len(walk_entries)
    hit_pct = (100.0 * matched_fs / total_entries) if total_entries else 100.0
    log(
        f"Synced {part} EROFS configs: preserved {matched_fs}/{total_entries} ({hit_pct:.1f}%), "
        f"+{fallback_fs} fallback fs_config, +{added_fc} file_contexts, "
        f"sanitized={sanitized_fc}, mp={mount_point}"
    )
    if existing_fs and total_entries >= 50 and hit_pct < 80.0:
        raise RuntimeError(f"fs_config match rate for {part} is only {hit_pct:.1f}%! Refusing to pack.")

    write_lines(fs_cfg, new_fs_lines)
    write_lines(fc_cfg, existing_fc)
    return fs_cfg, fc_cfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", required=True, type=Path)
    ap.add_argument("--repo-dir", required=True, type=Path)
    ap.add_argument("--build-tools-dir", type=Path, default=None)
    ap.add_argument("--skip-debloat", action="store_true")
    ap.add_argument("--performance-build", action="store_true")
    args = ap.parse_args()

    stats: dict = {"target": "Infinix-X6833B", "donor": "emerald_r_global-OS4.0.1.0.XFOMIXM"}
    merge_mi_ext(args.work_dir, stats)
    if not args.skip_debloat:
        apply_debloat(args.work_dir, args.repo_dir / "config" / "debloat_global.txt", stats)
    patch_props(args.work_dir, stats, performance_build=args.performance_build)
    patch_device_features_xml(args.work_dir, stats)
    patch_cust_and_schedboost(args.work_dir, stats)
    patch_kernel510_init_shims(args.work_dir, args.repo_dir, stats)
    patch_vintf_vndk31(args.work_dir, stats)
    patch_libutils_for_kernel510(args.work_dir, stats)
    patch_surfaceflinger_for_hwc23(args.work_dir, stats)
    install_x6833b_overlays(args.work_dir, args.repo_dir, args.build_tools_dir, stats)

    extra_fs, extra_fc = load_extra_metadata(args.work_dir, ("mi_ext", "mi_product"))
    for part in ("system", "product", "system_ext"):
        if (args.work_dir / part).exists():
            sync_erofs_configs(args.work_dir, part, extra_fs, extra_fc)

    report_path = args.work_dir / "port_report.json"
    report_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    log(f"Porting step completed cleanly -> {report_path}")


if __name__ == "__main__":
    main()
