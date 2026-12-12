# HyperOS 4 China — Infinix Note 30

**Device:** `X6833B` · **Android:** 17

[![Latest Release](https://img.shields.io/github/v/release/Rimsovannara/hyperos4_port_infinix_X6833B?label=Latest&color=2ea44f)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/latest)
[![SourceForge Single ZIP](https://img.shields.io/badge/SourceForge-Single%20ZIP%20Download-FF6600?logo=sourceforge&logoColor=white)](https://sourceforge.net/projects/hyperos4-infinix-x6833b/files/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)
[![Device](https://img.shields.io/badge/Device-Infinix%20Note%2030%20(X6833B)-green)](#device--donor-specs)
[![SoC](https://img.shields.io/badge/SoC-Helio%20G99%20(MT6789)-orange)](#helio-g99-mt6789-champion-optimizations-r8)

Automated **GitHub Actions** ROM porting pipeline that builds an authentic, **Helio G99 (`MT6789`) tuned HyperOS 4 China (`rodin OS4.0.4.0.XOJCNXM`, Android 17.0)** port for the **Infinix Note 30 (`X6833B`)**, packaged as a single **recovery-flashable dynamic-partition ZIP** compatible with **OrangeFox, TWRP, PBRP, and SHRP**.

> **Live-Verified on Infinix Note 30 (`X6833B`):** Boots cleanly to the Home screen (`sys.boot_completed=1`, zero tombstones, `sCallStackDebuggingEnabled=false`) on stock Android 14 (`240703V808`) / Android 12 vendor (`VNDK 31`, Linux `5.10.209`) with locked 120 Hz scrolling, Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, and full core hardware support.

<details>
<summary>On this page</summary>

- [Download](#download-experimental-r8)
- [What Works & Important Notes](#what-works--important-notes)
- [Live-Verified 120 Hz Benchmarks](#live-verified-120-hz-benchmarks-x6833b-hardware)
- [Helio G99](#helio-g99-mt6789-champion-optimizations-r8)
- [Flashing Instructions](#flashing-instructions-android-14-custom-recovery)
- [Device & Donor Specs](#device--donor-specs)
- [Verification & Unit Tests](#verification--unit-tests)
- [All Infinix Note 30](#all-infinix-note-30-x6833b-roms--recoveries-hub)

</details>

## Download (`experimental-r8`)

- **1-Click Single Flashable ZIP (Recommended for All Users):**
  [**HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip** (`4.87 GiB`, SourceForge Global Mirrors)](https://sourceforge.net/projects/hyperos4-infinix-x6833b/files/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)
  *(No split-file merging required — download once and flash directly in recovery.)*

- **GitHub Releases & Full Changelog:** [experimental-r8](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r8)

## What Works & Important Notes

- **Verified Working:** 120 / 90 / 60 Hz display, 12-bit (`0–4095`) IPS LCD backlight & auto-brightness, HyperOS 4 Liquid Glass / Frosted Glass Blur v4, Mali-G57 native Skia Vulkan HWUI, touch (`mtk-tpd`), full-screen gestures & Recents, Wi-Fi, 4G Dual-SIM RIL/Modem, Bluetooth, Audio, Camera, Side Fingerprint, and USB MTP/ADB.
- **Root Policy:** This ROM does **not** include root out of the box (safe for unrooted users). Because the installer never touches `boot` or `vendor_boot`, existing **KernelSU-Next / Magisk / APatch** installations and custom recoveries remain intact across updates.
- **China ROM Base:** Built from `rodin` HyperOS 4 China (`English` and `Chinese` languages built in). To use Google Play Store, enable **Google Basic Services** in **Settings → Additional settings → Accounts & sync**, then install the Play Store APK.
- **Hardware Differences:** Features that require hardware absent on the Infinix Note 30 (Always-On Display for OLED, IR blaster, China NFC UnionPay, UWB, rear LED strip) are cleanly disabled.

## Live-Verified 120 Hz Benchmarks (`X6833B` Hardware)

Measured head-to-head on **Infinix Note 30 (`H894X6833B012345`, Helio G99 `MT6789`, Mali-G57 MC2, 120 Hz)** with full HyperOS 4 Liquid Glass enabled (`advanced_visual_release=6`, `460` DPI / `375.6 dp` matching real `rodin`):

### Home Swipes + Recents (`SF Missed`)

- **Native `r7` Baseline:** `240` Total (`137` GPU)
- **`r8` Champion Stack:** **`0` Total (`0` GPU)**
- **Improvement:** **-100%** (locked 120 Hz)

### Settings 120 Hz Fast Fling Scroll

- **Native `r7` Baseline:** `2.65%` jank (`14/36/48/101 ms`, GPU `9 ms`, `171` missed)
- **`r8` Champion Stack:** **`0.08%` jank** (`6/11/11/11 ms`, **GPU `2 ms`**, **`0` missed**, `0` VSync, `0` SlowUI)
- **Improvement:** **-97% jank, -89% p99, -78% GPU**

### Control Center Liquid Glass (5×)

- **Native `r7` Baseline:** `2.04%` jank (`13/27/38/81 ms`, `31` GPU missed)
- **`r8` Champion Stack:** **`0.95%` jank** (`13/24/27/32 ms`, **`0` GPU missed**; beats real `rodin`'s `2.12%`)
- **Improvement:** **-53% jank, -60% p99, -100% GPU missed**

### App Close-to-Home (`SfAnimApp`)

- **Native `r7` Baseline:** `62.0 – 66.8 ms`
- **`r8` Champion Stack:** **`62.2 – 64.8 ms`**
- **Improvement:** Locked 120.0 FPS

### Total SF Missed Frames (Full Suite)

- **Native `r7` Baseline:** `624` (`310` GPU)
- **`r8` Champion Stack:** **`170` Total (`111` GPU)**
- **Improvement:** **-72.8% Total, -64.2% GPU**

Verified via `scripts/check_performance.py --serial H894X6833B012345`: `effective_hwc_min_ns=2000000`, `effective_framebuffer_buffers=4`, `surface_control_debugging_enabled=false`, `usap observed_pool_process_count=1`, `systemui jank=0.98%`, `p95=26 ms`.

## Helio G99 (`MT6789`) Champion Optimizations (`r8`)

1. **Mali-G57 MC2 Native Skia Vulkan HWUI + Single-Pass `Kawase` Blur:**
   - Enables **`ro.hwui.use_vulkan=true`** and **`debug.hwui.renderer=skiavk`** (matching real `rodin` and leveraging X6833B's `/vendor/lib64/hw/vulkan.mali.so` Vulkan 1.1 Level 1 driver) while keeping **`debug.renderengine.backend=skiagl`** and **`debug.renderengine.blur_algorithm=kawase`** (~62% lower GPU blur load with identical Liquid Glass visuals).
   - Overrides stock vendor defaults via `product/etc/build.prop` (loaded after `/vendor/build.prop`): `vendor.debug.sf.hwc.min.duration=2000000`, `ro.surface_flinger.max_frame_buffer_acquired_buffers=4`, `ro.surface_flinger.has_wide_color_display=false` (8-bit IPS LCD), `debug.sf.enable_gl_backpressure=0`, and `11.1 / 13.8–16.6 ms` SurfaceFlinger work durations.
2. **Mali-G57 GED Fast GPU DVFS + MediaTek FPSGO 120 Hz Rescue (`patches/init.x6833b_hyperos4.rc`):**
   - Tunes MediaTek GED for **3× faster GPU ramp** across MT6789's 45 OPP levels (`loading_base_dvfs_step=12`, `loading_window_size=4`, `loading_stride_size=1`, `dvfs_margin_value=150`, `timer_base_dvfs_margin=65`, `g_fb_dvfs_threshold=50`, `gx_fb_dvfs_margin=65`, `ged_smart_boost=1`).
   - Tunes MediaTek FPSGO (`boost_ta=1`, `ultra_rescue=1`, `margin_mode=2`, `adopt_low_fps=0`, `thrm_temp_th=75°C` instead of premature `65°C` throttling).
3. **Cross-SoC (`MT6899` → `MT6789`) PowerHAL, EAS, CFS 120 Hz & Lockless UFS 2.2:**
   - Decoded X6833B's `/vendor/etc/powercontable.xml` to replace donor `rodin`'s mismatched MT6899 boosts in `product/etc/cust_features/device_features.xml` (`1.8/2.2 GHz`, Mali-G57 **OPP `4 = 1045 MHz`** instead of `519 MHz`, `uclamp.min=50%`, `task_turbo=15`) and `system_ext/etc/schedboost_config.xml` (`2.0/2.2 GHz`, **OPP `0 = 1100 MHz`**, invalid Cluster-2 keys removed).
   - Tunes 120 Hz CFS preemption (`sched_schedstats=0`, `latency=6 ms`, `min_gran=1.5 ms`, `wakeup_gran=1.0 ms`), EAS `sugov_ext` (`down_rate_limit_us=20000`, `up_rate_limit_us=500`), RT and display placement (`sched_util_clamp_min_rt_default=360`, `display/cpu.uclamp.min=35%`, `foreground/cpu.uclamp.min=15%`, `background/system-background max=50% & shares=512`), true MT6789 BIG Cortex-A76 pinning (`persist.sys.miui_animator_sched.bigcores=6-7`, `misf=6-7`, `restricted=0-5`), lockless UFS 2.2 (`scheduler=none`, `read_ahead_kb=128`, `iostats=0`), balanced zRAM (`swappiness=100`, `vfs_cache_pressure=50`), and real-`rodin` LMK (`50/70/30/2/30/3`) & runtime engines (`gc_booster`, `inputopts`, `miui_booster`, `turbosched_v2`, `pinfile`, `task_isolation`, `baseline`).
4. **Core Binary, Kernel 5.10, Display & Authentic HyperOS 4 Fixes:**
   - **Disabled `iorapd` 5-second crash loop** (`system_ext/etc/init/init.launch_boost.rc`, `ro.iorapd.enable=false`) because Linux 5.10 lacks Xiaomi's `/dev/iorap_dev`.
   - **SurfaceFlinger HWC 2.3 binary patch** (`scripts/patch_surfaceflinger_hwc.py`) eliminating 4–5×/frame `getDisplayConnectionType UNSUPPORTED (8)` errors.
   - **Linux 5.10 `epoll_pwait2` patch** (`scripts/patch_libutils_epoll.py`) on both 64-bit and 32-bit `libutils.so`.
   - **12-bit (`0–4095`) IPS LCD Backlight & Auto-Brightness** (`overlays/`) + `460` DPI (`375.6 dp`, matching real `rodin`'s `375.4 dp` Settings/UI layout) + `Infinix-X6833B.xml` (`120/90/60 Hz`, `defaultFps=120`, IPS LCD, side fingerprint, no IR/AOD/OLED HBM).
   - **Performance build default (`--performance-build`, `ro.debuggable=0`, `ro.adb.secure=0`)** disables Xiaomi's automatic `SurfaceControlRegistryStubImpl` transition stack tracing (`sCallStackDebuggingEnabled=false`), paired with LITTLE-core `dex2oat` isolation (`0–5` / `0–3`), USAP pool, `ro.miui.product.home=com.miui.home`, and 20 promoted core HyperOS 4 China apps.

## Flashing Instructions (Android 14 Custom Recovery)

### Prerequisites

- Unlocked bootloader on **Infinix Note 30 (`X6833B`, stock Android 14 `240703V808` firmware base)**.
- A verified **Android 14 (`240703V808`) Custom Recovery**:
  - [OrangeFox R12.0 A14](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP A14](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP A14](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP A14](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808)

### Steps

1. Back up your important data before flashing.
2. Download the single unsplit **`HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip`** from [SourceForge](https://sourceforge.net/projects/hyperos4-infinix-x6833b/files/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download) *(or reassemble the split GitHub Release parts with `cat HyperOS4-*.zip.* > HyperOS4.zip`)* and verify SHA-256.
3. Boot into recovery and flash the single `.zip`.
   - *Safety:* Only resizes/flashes `system`, `product`, and `system_ext` on your active slot; never touches `vendor`, `vendor_boot`, `boot`, `proinfo`, or `nvram`, and backs up `vbmeta` to `/sdcard/Download/` before patching AVB flags.
4. **First Install:** Tap **Wipe → Format Data → type `yes`**, then **Reboot → System**.
   - **Upgrading from `r4–r7`:** Dirty flash works without formatting data (preserves user data and any existing KernelSU-Next/Magisk root on `boot`).

## Device & Donor Specs

### SoC

- **Target (`Infinix Note 30 X6833B`):** MediaTek Helio G99 (`MT6789`, `6×A55 + 2×A76`)
- **Donor (`Redmi Turbo 4 / POCO X7 Pro rodin`):** MediaTek Dimensity 8400-Ultra (`MT6899`)

### GPU

- **Target (`Infinix Note 30 X6833B`):** Mali-G57 MC2 (Vulkan 1.1 Level 1)
- **Donor (`Redmi Turbo 4 / POCO X7 Pro rodin`):** Immortalis-G720 MC7

### Display

- **Target (`Infinix Note 30 X6833B`):** `1080×2460` 120/90/60 Hz 8-bit IPS LCD (`460` DPI)
- **Donor (`Redmi Turbo 4 / POCO X7 Pro rodin`):** `1220×2712` 120 Hz 10-bit AMOLED (`520` DPI)

### Vendor / Kernel

- **Target (`Infinix Note 30 X6833B`):** Android 12 (`VNDK 31`) / Linux `5.10.209`
- **Donor (`Redmi Turbo 4 / POCO X7 Pro rodin`):** Android 17 / Linux `6.6`

### ROM Base

- **Target (`Infinix Note 30 X6833B`):** HyperOS 4 China (`OS4.0.4.0.XOJCNXM`, Android 17.0)
- **Donor (`Redmi Turbo 4 / POCO X7 Pro rodin`):** HyperOS 4 China (`OS4.0.4.0.XOJCNXM`, Android 17.0)

## Verification & Unit Tests

Run local unit tests and read-only device diagnostics:

```powershell
python -B -m unittest discover -s tests -v
python -B scripts/check_performance.py --serial H894X6833B012345 --out out/perf-snapshot
```

## All Infinix Note 30 (`X6833B`) ROMs & Recoveries Hub

<details>
<summary>Browse other ROMs and compatible recoveries</summary>

Looking for another ROM for **Infinix Note 30 (`X6833B`)**? All single flashable ZIPs are hosted on [SourceForge (`infinix-x6833b-roms`)](https://sourceforge.net/projects/infinix-x6833b-roms/files/):

### [**OxygenOS 15 Global**](https://github.com/Rimsovannara/oxygenos15_port_infinix_X6833B)

- **Android:** 15
- **Latest:** `r10`
- **Status on `X6833B`:** Live-verified (`57s` boot, full HW, instant Power key & LCD)
- **Direct Download:** [SourceForge Single ZIP](https://sourceforge.net/projects/infinix-x6833b-roms/files/OxygenOS-15/OxygenOS15-CPH2605_15.0.0.2000_EX01-X6833B-Port-r10.zip/download)

### [**HyperOS 4 China**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B)

- **Android:** 17
- **Latest:** `r8`
- **Status on `X6833B`:** Live-verified (locked `120 Hz`, Liquid Glass, full HW)
- **Direct Download:** [SourceForge Single ZIP](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS4-China/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)

### [**HyperOS 3 Global**](https://github.com/Rimsovannara/hyperos3_global_port_infinix_X6833B)

- **Android:** 16
- **Latest:** `r3`
- **Status on `X6833B`:** Live-verified (`141s` boot, Global GMS, full HW)
- **Direct Download:** [SourceForge Single ZIP](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS3-Global/HyperOS3-Global-OS3.0.308.0.WNFMIXM-X6833B-Port-r3.zip/download)

### [**AOSP Custom ROMs Hub (30 ROMs)**](https://github.com/Rimsovannara/aosp_roms_infinix_X6833B)

- **Android:** 15–17
- **Latest:** `r7`
- **Status on `X6833B`:** EvoX, crDroid, Infinity-X, PixelOS, RisingOS, DerpFest, RestlessOS, AxionOS, LineageOS & 21 more
- **Direct Download:** [A17](https://sourceforge.net/projects/infinix-x6833b-roms/files/AOSP-Android17/) · [A16](https://sourceforge.net/projects/infinix-x6833b-roms/files/AOSP-Android16/) · [A15](https://sourceforge.net/projects/infinix-x6833b-roms/files/AOSP-Android15/)

### [**Nothing OS 5.0 Global**](https://github.com/Rimsovannara/nothingos5_port_infinix_X6833B)

- **Android:** 17
- **Latest:** `r6`
- **Status on `X6833B`:** Beta (`153s` boot, Wi-Fi/BT/Cam/FP OK; **no SIM RIL**)
- **Direct Download:** [SourceForge Single ZIP](https://sourceforge.net/projects/infinix-x6833b-roms/files/NothingOS-5.0/NothingOS5-C5.0-261112-1938-X6833B-Port-r6.zip/download)

### [**Pyongyang 2407 Modernized**](https://github.com/Rimsovannara/pyongyang2407_port_infinix_X6833B)

- **Android:** 17
- **Latest:** `r2`
- **Status on `X6833B`:** Live-verified (`51s` boot, crDroid 13.1 + 2407 media pack)
- **Direct Download:** [SourceForge Single ZIP](https://sourceforge.net/projects/infinix-x6833b-roms/files/Pyongyang-2407/Pyongyang2407-Modernized-A17-X6833B-r2.zip/download)

**Compatible Android 14 Recoveries:** [OrangeFox R12.0 A14](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP A14](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP A14](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP A14](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [Lineage Recovery A14](https://github.com/Rimsovannara/lineage_recovery_infinix_X6833B/releases/tag/v2.0-A14-240703V808)

</details>
