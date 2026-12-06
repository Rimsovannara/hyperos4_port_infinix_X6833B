# HyperOS 4 China (Android 17) Port ROM Pipeline for Infinix Note 30 (`X6833B`)

Automated **GitHub Actions** ROM porting pipeline that builds an authentic, **Helio G99 (`MT6789`) tuned HyperOS 4 China (`rodin OS4.0.4.0.XOJCNXM`, Android 17.0)** port for the **Infinix Note 30 (`X6833B`)**, packaged as a **recovery-flashable dynamic-partition ZIP** compatible with **OrangeFox, PBRP, SHRP, and TWRP**.

> **Live-Verified Booting & 120 Hz Smoothness on Infinix Note 30 (`X6833B`):** Boots cleanly to Home Screen (`sys.boot_completed=1`, zero tombstones, `sCallStackDebuggingEnabled=false`) on Android 14 (`240703V808`) / Android 12 vendor (`VNDK 31`, Linux `5.10.209`) with working **120/90/60 Hz display**, **12-bit LCD backlight & auto-brightness**, **Liquid Glass Soft/Frosted Glass Blur v4**, **Mali-G57 native Skia Vulkan HWUI**, **touch (`mtk-tpd`)**, **Wi-Fi**, **RIL/Modem**, **Bluetooth**, **Audio**, **Camera**, and **Side Fingerprint**.

## Latest Release
- **1-Click Direct Download (Single Flashable ZIP — Recommended for All Users):** [HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip (SourceForge Global Mirrors)](https://sourceforge.net/projects/hyperos4-infinix-x6833b/files/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)
- **GitHub Release & Notes (`experimental-r8`):** [GitHub Releases](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r8)

## Live-Verified 120 Hz Performance Benchmarks (`X6833B` Hardware)

Measured head-to-head on **Infinix Note 30 (`H894X6833B012345`, Helio G99 `MT6789`, Mali-G57 MC2, 120 Hz)** with full HyperOS 4 Liquid Glass enabled (`advanced_visual_release=6`, `460` DPI / `375.6 dp` matching real `rodin`):

| Workload (120 Hz) | Native `r7` Baseline | **`r8` Champion Stack** | Improvement |
|---|---|---|---|
| **Home Swipes + Recents (`SF Missed`)** | `240` Total (`137` GPU) | **`0` Total (`0` GPU)** | **-100%** (locked 120 Hz) |
| **Settings 120 Hz Fast Fling Scroll** | `2.65%` jank (`14/36/48/101 ms`, GPU `9 ms`, `171` missed) | **`0.08%` jank** (`6/11/11/11 ms`, **GPU `2 ms`**, **`0` missed**, `0` VSync, `0` SlowUI) | **-97% jank, -89% p99, -78% GPU** |
| **Control Center Liquid Glass (5×)** | `2.04%` jank (`13/27/38/81 ms`, `31` GPU missed) | **`0.95%` jank** (`13/24/27/32 ms`, **`0` GPU missed**; beats real `rodin`'s `2.12%`) | **-53% jank, -60% p99, -100% GPU missed** |
| **App Close-to-Home (`SfAnimApp`)** | `62.0 – 66.8 ms` | **`62.2 – 64.8 ms`** | Locked 120.0 FPS |
| **Total SF Missed Frames (Full Suite)** | `624` (`310` GPU) | **`170` Total (`111` GPU)** | **-72.8% Total, -64.2% GPU** |

Verified via `scripts/check_performance.py --serial H894X6833B012345`: `effective_hwc_min_ns=2000000`, `effective_framebuffer_buffers=4`, `surface_control_debugging_enabled=false`, `usap observed_pool_process_count=1`, `systemui jank=0.98%`, `p95=26 ms`.

## Key Port Fixes & Helio G99 (`MT6789`) Champion Optimizations (`r8`)

1. **Mali-G57 MC2 Native Skia Vulkan HWUI + Single-Pass `Kawase` Blur**:
   - Enables **`ro.hwui.use_vulkan=true`** + **`debug.hwui.renderer=skiavk`** (matching real `rodin` and leveraging X6833B's `/vendor/lib64/hw/vulkan.mali.so` Vulkan 1.1 Level 1 driver) while keeping **`debug.renderengine.backend=skiagl`** + **`debug.renderengine.blur_algorithm=kawase`** (~62% lower GPU blur cost while preserving full HyperOS 4 Liquid Glass visuals).
   - Overrides stock vendor defaults via `product/etc/build.prop` (loaded after `/vendor/build.prop`): `vendor.debug.sf.hwc.min.duration=2000000`, `ro.surface_flinger.max_frame_buffer_acquired_buffers=4`, `ro.surface_flinger.has_wide_color_display=false` (8-bit IPS LCD), `debug.sf.enable_gl_backpressure=0`, and `11.1 / 13.8–16.6 ms` SF work durations.
2. **Mali-G57 GED Fast GPU DVFS + MediaTek FPSGO 120 Hz Rescue (`patches/init.x6833b_hyperos4.rc`)**:
   - Tunes MediaTek GED for **3× faster GPU ramp** across MT6789's 45 OPP levels (`loading_base_dvfs_step=12`, `loading_window_size=4`, `loading_stride_size=1`, `dvfs_margin_value=150`, `timer_base_dvfs_margin=65`, `g_fb_dvfs_threshold=50`, `gx_fb_dvfs_margin=65`, `ged_smart_boost=1`).
   - Tunes MediaTek FPSGO (`boost_ta=1`, `ultra_rescue=1`, `margin_mode=2`, `adopt_low_fps=0`, `thrm_temp_th=75°C` instead of premature `65°C` throttling).
3. **Cross-SoC (`MT6899` → `MT6789`) PowerHAL, EAS, CFS 120 Hz & Lockless UFS 2.2**:
   - Decoded X6833B's `/vendor/etc/powercontable.xml` to replace donor `rodin`'s mismatched MT6899 boosts in `product/etc/cust_features/device_features.xml` (`1.8/2.2 GHz`, Mali-G57 **OPP `4 = 1045 MHz`** instead of `519 MHz`, `uclamp.min=50%`, `task_turbo=15`) and `system_ext/etc/schedboost_config.xml` (`2.0/2.2 GHz`, **OPP `0 = 1100 MHz`**, removed invalid Cluster-2 keys).
   - Tunes 120 Hz CFS preemption (`sched_schedstats=0`, `latency=6 ms`, `min_gran=1.5 ms`, `wakeup_gran=1.0 ms`), EAS `sugov_ext` (`down_rate_limit_us=20000`, `up_rate_limit_us=500`), RT & display placement (`sched_util_clamp_min_rt_default=360`, `display/cpu.uclamp.min=35%`, `foreground/cpu.uclamp.min=15%`, `background/system-background max=50% & shares=512`), true MT6789 BIG Cortex-A76 pinning (`persist.sys.miui_animator_sched.bigcores=6-7`, `misf=6-7`, `restricted=0-5`), lockless UFS 2.2 (`scheduler=none`, `read_ahead_kb=128`, `iostats=0`), balanced zRAM (`swappiness=100`, `vfs_cache_pressure=50`), and real-`rodin` LMK (`50/70/30/2/30/3`) & runtime engines (`gc_booster`, `inputopts`, `miui_booster`, `turbosched_v2`, `pinfile`, `task_isolation`, `baseline`).
4. **Core Binary, Kernel 5.10, Display & Authentic HyperOS 4 Fixes**:
   - **Disabled `iorapd` 5s crash loop** (`system_ext/etc/init/init.launch_boost.rc`, `ro.iorapd.enable=false`) since Linux 5.10 lacks Xiaomi's `/dev/iorap_dev`.
   - **SurfaceFlinger HWC 2.3 binary patch** (`scripts/patch_surfaceflinger_hwc.py`) eliminating 4–5×/frame `getDisplayConnectionType UNSUPPORTED (8)` errors.
   - **Linux 5.10 `epoll_pwait2` patch** (`scripts/patch_libutils_epoll.py`) on both 64-bit & 32-bit `libutils.so`.
   - **12-bit (`0..4095`) IPS LCD Backlight & Auto-Brightness** (`overlays/`) + `460` DPI (`375.6 dp`, matching real `rodin`'s `375.4 dp` Settings/UI layout) + `Infinix-X6833B.xml` (`120/90/60 Hz`, `defaultFps=120`, IPS LCD, side FP, no IR/AOD/OLED HBM).
   - **Performance build default (`--performance-build`, `ro.debuggable=0`, `ro.adb.secure=0`)** disables Xiaomi's automatic `SurfaceControlRegistryStubImpl` transition stack tracing (`sCallStackDebuggingEnabled=false`), paired with LITTLE-core `dex2oat` isolation (`0–5` / `0–3`), USAP pool, `ro.miui.product.home=com.miui.home`, and 20 promoted core HyperOS 4 China apps.

## Verification & Unit Tests

Run local unit tests and read-only device diagnostics:

```powershell
python -B -m unittest discover -s tests -v
python -B scripts/check_performance.py --serial H894X6833B012345 --out out/perf-snapshot
```

## Flashing Instructions (Android 14 Custom Recovery)

1. Flash a verified **Android 14 (`240703V808`) Custom Recovery**:
   - [OrangeFox R12.0 A14](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP A14](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP A14](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP A14](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808)
2. Download the single unsplit **`HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip`** directly from SourceForge *(or reassemble split GitHub Release parts with `cat HyperOS4-*.zip.* > HyperOS4.zip`)* and verify SHA-256.
3. Flash the single `.zip` directly in recovery.
   - *Safety:* Only resizes/flashes `system`, `product`, and `system_ext` on your active slot; never touches `vendor`, `vendor_boot`, `boot`, `proinfo`, or `nvram`.
4. **Wipe → Format Data → yes** (required for first install; dirty flash works when upgrading from `r4–r7`), then **Reboot → System**.
