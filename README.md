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
   - Fixes donor `rodin`'s `vendor.debug.sf.cpupolicy=1` sabotage (which trapped `surfaceflinger` at `uclamp.max=262` on LITTLE A55 cores) by forcing `vendor.debug.sf.cpupolicy=0` and `ro.surface_flinger.uclamp.min=350` (> A55 capacity `348`, scheduling 120 Hz blur on BIG Cortex-A76 cores `cpu6–7`).
   - Overrides vendor legacy 60 Hz SF timings in `patches/init.x6833b_hyperos4.rc` (`hwc.min.duration=2ms`, `late.sf.duration=15.6ms`, `high_fps.*=11.1/13.8ms`, `initialize_gl_always=1`).
   - Matches Helio G99 topology (`persist.sys.miui_animator_sched.bigcores=6-7`, `cpu_max_freq=220`), preserves 8 GB `lz4` zRAM, and disables 20+ MT6899 background telemetry/Perfetto/JDWP monitors.
4. **Authentic HyperOS 4 China Visual Engine, Navigation & Core Apps**:
   - Enables **Liquid Glass (Soft Glass / Frosted Glass) Blur v4**, `advanced_visual_release=6`, `bionic_material_supported=true`, `440` DPI (`393dp`), and generates `/product/etc/device_features/Infinix-X6833B.xml` (`120/90/60 Hz`, `defaultFps=120`, IPS LCD, side FP, no IR).
   - Adds `ro.miui.product.home=com.miui.home` so `MiuiHomeLauncherResOverlay.apk` loads and binds `OverviewProxyService` to `com.miui.home/RecentsActivity` (fixing Full-Screen Gesture Navigation & Recents).
   - Promotes 20 core HyperOS 4 China apps (`MIUIGallery`, `MiMediaEditor`, `MIUIWeather`, `MIUIDeskClock`, `MIUICalendar`, `MIUINotes`, `MIUICalculator`, `MIUIScreenRecorder`, `MIUISoundRecorder`, `MiuiScanner`, `MIUIThemeStore`, `MIGalleryLockscreen`, `MIUIXiaoAiSpeechEngine`, etc.) to `/product/app/` and keeps GetApps, XiaoAI/HyperAI, MiBrowser, and SecurityCenter overlays while trimming only hardware conflicts (`MIUIFindDeviceCN`, `Uwb`, `rodin/mt6899`, IR/NFC Pay) and China ad/shopping/duplicate-IME bloat.

## Flashing Instructions (Android 14 Custom Recovery)

1. Flash a verified **Android 14 (`240703V808`) Custom Recovery**:
   - [OrangeFox R12.0 A14](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP A14](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP A14](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP A14](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808)
2. Reassemble split release parts (`cat HyperOS4-*.zip.* > HyperOS4.zip`) and verify `SHA256SUMS.txt`.
3. Flash `HyperOS4.zip` in recovery.
   - *Safety:* Only resizes/flashes `system`, `product`, and `system_ext` on your active slot; never touches `vendor`, `vendor_boot`, `boot`, `proinfo`, or `nvram`.
4. **Wipe → Format Data → yes** (required for first install), then **Reboot → System**.
