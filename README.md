# HyperOS 4 China (Android 17) Port ROM Pipeline for Infinix Note 30 (`X6833B`)

Automated **GitHub Actions** ROM porting pipeline that builds an authentic, **Helio G99 (`MT6789`) tuned HyperOS 4 China (`rodin OS4.0.4.0.XOJCNXM`, Android 17.0)** port for the **Infinix Note 30 (`X6833B`)**, packaged as a **recovery-flashable dynamic-partition ZIP** compatible with **OrangeFox, PBRP, SHRP, and TWRP**.

> **Live-Verified Booting on Infinix Note 30 (`X6833B`):** Boots cleanly to Home Screen (`sys.boot_completed=1`, zero tombstones) on Android 14 (`240703V808`) / Android 12 vendor (`VNDK 31`, Linux `5.10.209`) with working **120/90/60 Hz display**, **12-bit LCD backlight & auto-brightness**, **Liquid Glass Soft/Frosted Glass Blur v4**, **touch (`mtk-tpd`)**, **Wi-Fi**, **RIL/Modem**, **Bluetooth**, **Audio**, **Camera**, and **Side Fingerprint**.

## Latest Release
- **HyperOS 4 China Helio G99 Port (`experimental-r4`)**: [GitHub Releases](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r4)

## Key Port Fixes & Helio G99 (`MT6789`) Optimizations (`r4`)

1. **Linux 5.10 `epoll_pwait2` Compatibility (`scripts/patch_libutils_epoll.py`)**:
   - Patches both 64-bit (`system/lib64/libutils.so`, BTI-safe AArch64) and 32-bit (`system/lib/libutils.so`, Thumb-2) `Looper::pollOnceNs` / `pollInnerNs` to delegate to `pollOnce` / `pollInner`, eliminating all Android 17 `ENOSYS` `RenderThread` crashes on Linux `5.10`.
2. **Full 12-bit (`0..4095`) IPS LCD Backlight & Auto-Brightness (`overlays/`)**:
   - Replaces `MiuiFrameworkResOverlay.apk` (`config_support_led_strip=false`, `config_backlightBit=8`, disables OLED HBM / dual-ALS).
   - Adds `X6833BFrameworkResOverlay.apk` (`priority=9999`, 8-bit `0..255` + stock X6833B auto-brightness curve).
   - Enables `ro.vendor.transsion.backlight_hal.optimization=1` for MediaTek Lights HAL 12-bit scaling and symlinks `/system/mi_ext/{product,system,system_ext}`.
3. **Helio G99 (`MT6789`) Performance, 120 Hz Frame Pacing & SurfaceFlinger Uncap**:
   - Earlier project notes attributed an SF utilization cap to donor `vendor.debug.sf.cpupolicy=1`. The port requests `vendor.debug.sf.cpupolicy=0` and `ro.surface_flinger.uclamp.min=350`. The clamp influences placement; it does not establish CPU affinity or prove 120 FPS.
   - Overrides vendor legacy 60 Hz SF timings in `patches/init.x6833b_hyperos4.rc` (`hwc.min.duration=2ms`, `late.sf.duration=15.6ms`, `high_fps.*=11.1/13.8ms`, `initialize_gl_always=1`).
   - Matches Helio G99 topology (`persist.sys.miui_animator_sched.bigcores=6-7`, `cpu_max_freq=220`), preserves 8 GB `lz4` zRAM, and disables 20+ MT6899 background telemetry/Perfetto/JDWP monitors.
4. **Authentic HyperOS 4 China Visual Engine, Navigation & Core Apps**:
   - Enables **Liquid Glass (Soft Glass / Frosted Glass) Blur v4**, `advanced_visual_release=6`, `bionic_material_supported=true`, `440` DPI (`393dp`), and generates `/product/etc/device_features/Infinix-X6833B.xml` (`120/90/60 Hz`, `defaultFps=120`, IPS LCD, side FP, no IR).
   - Adds `ro.miui.product.home=com.miui.home` so `MiuiHomeLauncherResOverlay.apk` loads and binds `OverviewProxyService` to `com.miui.home/RecentsActivity` (fixing Full-Screen Gesture Navigation & Recents).
   - Promotes 20 core HyperOS 4 China apps (`MIUIGallery`, `MiMediaEditor`, `MIUIWeather`, `MIUIDeskClock`, `MIUICalendar`, `MIUINotes`, `MIUICalculator`, `MIUIScreenRecorder`, `MIUISoundRecorder`, `MiuiScanner`, `MIUIThemeStore`, `MIGalleryLockscreen`, `MIUIXiaoAiSpeechEngine`, etc.) to `/product/app/` and keeps GetApps, XiaoAI/HyperAI, MiBrowser, and SecurityCenter overlays while trimming only hardware conflicts (`MIUIFindDeviceCN`, `Uwb`, `rodin/mt6899`, IR/NFC Pay) and China ad/shopping/duplicate-IME bloat.

## Animation performance changes after r6 (not yet device-validated)

Source tests prove transformation behavior on their fixtures. Saved dumps prove
only the state present when captured. A verified improvement additionally needs
a built-image check, effective runtime values, and comparable before/after frame
measurements at the same refresh rate, workload and thermal state. Current local
changes have **not** passed that performance verification sequence. In particular,
GPU OPP 4, a 2 ms HWC setting, four framebuffer buffers and the SF work durations
are existing tuning candidates, not established optimal values for this vendor.

- Critical SurfaceFlinger and ART startup properties are also written to
  `product/etc/build.prop`. Android loads product after vendor/odm, so stock
  vendor defaults cannot silently replace system-only graphics overrides.
  `ro.*` properties cannot be corrected with a later init `setprop`.
- Restore `debug.sf.enable_gl_backpressure=1` before SurfaceFlinger starts.
  This follows the AOSP default for GPU composition; test it with blur-heavy
  transitions to check whether frame queueing improves on the X6833B vendor.
- Validate MT6789 scheduler parameters using XML structure, not formatting-sensitive
  regex. Reject missing/duplicate required keys before writing and remove the
  donor's third CPU-cluster request even if its tag is inline.
- Generate target display features explicitly: 120/90/60 Hz, default 120 Hz,
  LCD-compatible flags and no under-display fingerprint. Donor XML formatting or
  a different donor refresh-rate list cannot silently retain unsupported modes.
- Reapply animation CPU policy on `boot` after stored persistent properties load;
  an upgrade can otherwise retain the earlier `bigcores=6-7` value from `/data`.
- Preserve per-app frame-rate overrides. This is distinct from the panel refresh
  rate and should not be disabled globally as a shortcut to 120 Hz.
- Keep the existing r6 scheduling/timing changes for comparison. GPU OPP 4,
  CPU affinity, USAP, and longer SF work durations still need sustained hardware
  measurements. Longer work durations change scheduling lead time; they do not
  make GPU work execute faster or prove 120 FPS.

The connected phone inspected on 2026-12-06 was running older init settings:
SurfaceFlinger reported a **23 ms effective HWC minimum** and **6 framebuffer
buffers**, despite `debug.sf.hwc.min.duration=2000000`. GPU backpressure was off
and the Dalvik USAP default was false. A deeper check found DeviceConfig enabled
USAP and an `usap64` process running: the Dalvik default alone does **not** prove
the feature is disabled. The collector now saves both configuration and process
observations. SystemUI's cumulative counters reported 209/4525
janky frames (4.62%), a 42 ms frame p95 and 15 ms GPU p95. These are historical
counters, not a controlled animation benchmark. The phone was dozing during
inspection, so zero-period/idle-VSync logs are not evidence of an awake-display
failure. Miui Home reported Impeller/Vulkan and SystemUI Skia/OpenGL; a global
HWUI renderer property must not be assumed to switch the launcher renderer.

### Optional performance build

The saved Xiaomi framework's `android.view.SurfaceControlRegistryStubImpl`
automatically enables stack tracing for SystemUI/Home/system_server whenever
`Build.isDebuggable()` is true. This matches the observed `show,hide,reparent`
filters and `sCallStackDebuggingEnabled=true`. Clearing the usual trace filters
does not disable the automatic path. `new Throwable()` and stack formatting are
performed on matching transition operations.

Select **performance_build** in the Actions dispatch form, or pass
`--performance-build` to `scripts/port_hyperos4.py`, to build with
`ro.debuggable=0`. The default remains the current debug build. This limits debug
features; it retains the existing USB ADB configuration. A persisted
`persist.sys.wm.debug.sc.tx.dog_fooding=true` or explicit trace filters can still
enable logging, so verify the resulting runtime state. No runtime performance
gain or disabled-logging state has been measured for this new build profile.
Normal/background dex2oat affinity remains separate from boot and
interactive-fast/restore ART policy; it does not isolate every compilation job.

### Donor hardware versus target base

The donor family uses Dimensity 8400-Ultra/Mali-G720, LPDDR5X/UFS 4.0 and a
2712x1220 AMOLED display ([Xiaomi specifications](https://www.mi.com/global/product/poco-x7-pro/specs/)).
The target is Helio G99: two A76 + six A55 cores, Mali-G57 MC2, LPDDR4X/UFS 2.2
([MediaTek specifications](https://www.mediatek.com/products/smartphones/mediatek-helio-g99)).
The saved target HWC exposes 1080x2460 at 120/90/60 Hz. Keep the Infinix kernel,
stock vendor GPU/display/power/thermal HALs and firmware as the hardware authority;
adapt Xiaomi framework requests to them. Do not copy donor GPU drivers, thermal
tables, OPP-to-frequency mappings or CPU-cluster numbering merely because both
SoCs are MediaTek. The r6 GPU OPP 4 request, computed capability flags, SF durations,
and `misf` affinity still need target measurements. An allowed cpuset's CPU list
does not prove SF's actual threads have joined that group.

Collect a read-only snapshot before/after installing a test build (run from the
repository root; each output directory must be new):

```powershell
python -B scripts/check_performance.py --serial H894X6833B012345 --out out/perf-before
python -B -m unittest discover -s tests -v
```

The collector requires an explicit X6833B serial, saves raw dumps and a JSON
summary, and compares effective SF values with the intended startup settings.
It does not change the phone, reset counters, or establish an FPS improvement.
For a controlled comparison, repeat the same app opening, Home/Recents and
control-centre gestures at the same brightness/refresh rate and temperature;
check both a cold run and a warmed-up run. Use
[Perfetto FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline)
to distinguish app/GPU deadline misses from SF misses and buffer stuffing.
Trace services are disabled by this port, so tracing requires a separate
temporary profiling setup. Compare blur on/off before reducing visual quality;
do not disable thermal protection or shorten animation scales to claim FPS gains.

Property precedence and GPU backpressure behavior are documented in
[Android init](https://android.googlesource.com/platform/system/core/+/refs/heads/main/init/property_service.cpp)
and [SurfaceFlinger](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/android16-release/services/surfaceflinger/SurfaceFlinger.cpp).
The Xiaomi fork still requires runtime verification.

## Flashing Instructions (Android 14 Custom Recovery)

1. Flash a verified **Android 14 (`240703V808`) Custom Recovery**:
   - [OrangeFox R12.0 A14](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP A14](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP A14](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP A14](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808)
2. Reassemble split release parts (`cat HyperOS4-*.zip.* > HyperOS4.zip`) and verify `SHA256SUMS.txt`.
3. Flash `HyperOS4.zip` in recovery.
   - *Safety:* Only resizes/flashes `system`, `product`, and `system_ext` on your active slot; never touches `vendor`, `vendor_boot`, `boot`, `proinfo`, or `nvram`.
4. **Wipe → Format Data → yes** (required for first install), then **Reboot → System**.
