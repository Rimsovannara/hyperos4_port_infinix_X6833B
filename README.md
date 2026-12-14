# HyperOS 4 China — Infinix Note 30 (`X6833B`)

**Android 17** · **Latest `r8`** · **`4.76 GiB` Single ZIP** · **120 Hz + Liquid Glass** · **No Root**

[![Download Single ZIP](https://img.shields.io/badge/Download-Single%20ZIP%20(4.76%20GiB)-FF6600?style=for-the-badge&logo=sourceforge&logoColor=white)](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS4-China/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)
[![Latest Release](https://img.shields.io/github/v/release/Rimsovannara/hyperos4_port_infinix_X6833B?style=for-the-badge&label=GitHub&color=2ea44f)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/latest)

Live-verified, **Helio G99 (`MT6789`) tuned HyperOS 4 China (`OS4.0.4.0.XOJCNXM` / Android 17)** port for **Infinix Note 30 (`X6833B`)** with locked 120 Hz scrolling, Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, and full core hardware support.

---

## Easy 1-Click Download (`r8`)

> **No split-file merging needed!** Tap the single SourceForge link below and flash directly in recovery.

- [**Download HyperOS 4 `r8` Single ZIP (`4.76 GiB`)**](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS4-China/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download)
- **GitHub Release & Changelog:** [`experimental-r8`](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r8)

---

## 4-Step Install Guide

**Requirements:** Unlocked bootloader, stock **Android 14 (`240703V808`)** base, and a custom recovery ([OrangeFox](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [Lineage](https://github.com/Rimsovannara/lineage_recovery_infinix_X6833B/releases/tag/v2.0-A14-240703V808)). Back up your data first.

1. **Download** the single `r8` ZIP above.
2. **Boot into Recovery** and **Install / Flash** the ZIP directly.
3. **First install:** Tap **Wipe → Format Data** → type `yes`. *(Upgrading from `r4–r7`? Skip Format Data.)*
4. Tap **Reboot → System**.

---

## What Works & Important Notes

- **Verified Working:** 120 / 90 / 60 Hz display, 12-bit (`0–4095`) IPS LCD backlight & auto-brightness, HyperOS 4 Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, touch (`mtk-tpd`), full-screen gestures, Wi-Fi, Dual-SIM 4G LTE RIL, Bluetooth, Audio, Camera, Side Fingerprint, and USB MTP/ADB.
- **China ROM Base:** English & Chinese built in. For Google Play Store, enable **Google Basic Services** in **Settings → Additional settings → Accounts & sync**, then install the Play Store APK.
- **Safety & Root:** No root included (preserves existing KernelSU-Next/Magisk on `boot`). Never touches `vendor`, `boot`, `vendor_boot`, `proinfo`, or `nvram`; auto-backs up `vbmeta`.

---

## Live 120 Hz Benchmarks (`X6833B`)

| Test (120 Hz) | `r7` → **`r8`** | Gain |
| :--- | :--- | :---: |
| **Home + Recents** | `240` → **`0`** missed | **-100%** |
| **Settings Scroll** | `2.65%` → **`0.08%`** jank | **-97%** |
| **Control Center Blur** | `2.04%` → **`0.95%`** jank | **-53%** |
| **Total SF Missed** | `624` → **`170`** frames | **-73%** |

<details>
<summary>Helio G99 Champion Optimizations & Donor Specs</summary>

### Key Optimizations (`r8`)
- **Mali-G57 Skia Vulkan + Kawase Blur:** `ro.hwui.use_vulkan=true`, `debug.hwui.renderer=skiavk`, `debug.renderengine.blur_algorithm=kawase` (~62% lower GPU blur load), `hwc.min.duration=2ms`, `acquired_buffers=4`.
- **GED Fast GPU DVFS + FPSGO 120 Hz Rescue:** 3× faster GPU ramp across MT6789's 45 OPP levels + FPSGO `boost_ta=1`, `ultra_rescue=1`, `thrm_temp_th=75°C`.
- **Cross-SoC (`MT6899` → `MT6789`) PowerHAL & EAS:** Remapped `device_features.xml` & `schedboost_config.xml` to X6833B's `powercontable.xml` (Mali-G57 OPP `0/4` `1100/1045 MHz`, `bigcores=6-7`), lockless UFS (`scheduler=none`), `6 ms` CFS preemption, and LITTLE-core `dex2oat`.
- **Core Linux `5.10` Fixes:** Disabled `iorapd` crash loop, HWC 2.3 `libsurfaceflinger.so` patch, 64/32-bit `libutils.so` `epoll_pwait2` patch, `460 DPI` (`375.6 dp`), and `--performance-build` (`sCallStackDebuggingEnabled=false`).

### Target vs Donor Hardware
| Spec | Target (`X6833B`) | Donor (`rodin`) |
| :--- | :--- | :--- |
| **SoC** | Helio G99 (`MT6789`) | Dimensity 8400 (`MT6899`) |
| **GPU** | Mali-G57 MC2 | Immortalis-G720 MC7 |
| **Display** | `1080×2460` 120 Hz IPS | `1220×2712` 120 Hz AMOLED |
| **Vendor** | Android 12 (`VNDK 31`) | Android 17 / Linux `6.6` |

### Local Verification
```powershell
python -B -m unittest discover -s tests -v
```

</details>

---

## Other `X6833B` ROMs & Recoveries

| ROM | Download |
| :--- | :---: |
| [**OxygenOS 15 Global**](https://github.com/Rimsovannara/oxygenos15_port_infinix_X6833B)<br>Android 15 · `r10` · Full HW, Power key fixed | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/OxygenOS-15/OxygenOS15-CPH2605_15.0.0.2000_EX01-X6833B-Port-r10.zip/download) |
| [**HyperOS 4 China**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B)<br>Android 17 · `r8` · 120 Hz, Liquid Glass | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS4-China/HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-r8.zip/download) |
| [**HyperOS 3 Global**](https://github.com/Rimsovannara/hyperos3_global_port_infinix_X6833B)<br>Android 16 · `r3` · Global GMS, Full HW | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS3-Global/HyperOS3-Global-OS3.0.308.0.WNFMIXM-X6833B-Port-r3.zip/download) |
| [**AOSP Custom ROMs Hub**](https://github.com/Rimsovannara/aosp_roms_infinix_X6833B)<br>Android 15–17 · `r7` · 30 ROMs | [**Hub**](https://sourceforge.net/projects/infinix-x6833b-roms/files/) |
| [**Nothing OS 5.0 Global**](https://github.com/Rimsovannara/nothingos5_port_infinix_X6833B)<br>Android 17 · `r6` · Beta (Wi-Fi only, no SIM) | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/NothingOS-5.0/NothingOS5-C5.0-261112-1938-X6833B-Port-r6.zip/download) |
| [**Pyongyang 2407 Modernized**](https://github.com/Rimsovannara/pyongyang2407_port_infinix_X6833B)<br>Android 17 · `r2` · crDroid + 2407 media | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/Pyongyang-2407/Pyongyang2407-Modernized-A17-X6833B-r2.zip/download) |

**A14 Recoveries:** [OrangeFox](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [Lineage](https://github.com/Rimsovannara/lineage_recovery_infinix_X6833B/releases/tag/v2.0-A14-240703V808)
