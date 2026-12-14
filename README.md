# HyperOS 4 Global & China — Infinix Note 30 (`X6833B`)

**Android 17** · **Global `OS4.0.1.0.XFOMIXM` (`global-r3`)** · **China `OS4.0.5.0.XOJCNXM` (`experimental-r11`)** · **120 Hz + Liquid Glass** · **No Root**

[![HyperOS 4 Global](https://img.shields.io/badge/Download-HyperOS%204%20Global%20(A17)-2ea44f?style=for-the-badge&logo=github)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/global-r3)
[![HyperOS 4 China](https://img.shields.io/badge/Download-HyperOS%204%20China%20(A17)-1f6feb?style=for-the-badge&logo=github)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r11)
[![X6833B MultiBoot](https://img.shields.io/badge/Dual--Boot-X6833B%20MultiBoot-8957e5?style=for-the-badge)](https://github.com/Rimsovannara/x6833b_multiboot/releases/latest)

Live-verified, **Helio G99 (`MT6789`) tuned HyperOS 4 (Android 17)** ports for **Infinix Note 30 (`X6833B`)** — available in both **Global (`emerald_r_global`, exact MT6789 twin with full Google Play Services)** and **China (`rodin`)**, with locked 120 Hz scrolling, Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, and full core hardware support.

---

## Choose Your Build

| Edition | Version | Donor | Languages & GMS | Download |
| :--- | :--- | :--- | :--- | :---: |
| **HyperOS 4 Global** *(Recommended)* | `OS4.0.1.0.XFOMIXM` (`global-r3`) | `emerald_r_global` (Exact **MT6789** Helio G99 twin) | Full Global multi-language + Google Play Store & GMS built in | [**Download `global-r3`**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/global-r3) |
| **HyperOS 4 China** | `OS4.0.5.0.XOJCNXM` (`experimental-r11`) | `rodin` (Redmi Turbo 4) | English / Chinese (enable Google Basic Services for Play Store) | [**Download `experimental-r11`**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r11) |

> **Dual-Boot Option:** Want to keep your current ROM and run HyperOS 4 Global alongside it? Flash [**X6833B MultiBoot Manager**](https://github.com/Rimsovannara/x6833b_multiboot/releases/latest) (live-verified with AxionOS 2.9 A16 + HyperOS 4 Global A17!).

---

## 4-Step Install Guide

**Requirements:** Unlocked bootloader, stock **Android 14 (`240703V808`)** base, and a custom recovery ([OrangeFox](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [Lineage](https://github.com/Rimsovannara/lineage_recovery_infinix_X6833B/releases/tag/v2.0-A14-240703V808)). Back up your data first.

1. **Download** your chosen release above (if split into `.part01/.part02/.part03`, follow the 1-line merge command on the release page).
2. **Boot into Recovery** and **Install / Flash** the ZIP directly.
3. **First install:** Tap **Wipe → Format Data** → type `yes`. *(Upgrading from an older HyperOS 4 build of the same edition? Skip Format Data.)*
4. Tap **Reboot → System**.

---

## What Works & Important Notes

- **Live-Verified Working (`global-r3` & `experimental-r11`):** 120 / 90 / 60 Hz display (`1080×2460`), 12-bit (`0–4095`) IPS LCD backlight & auto-brightness, HyperOS 4 Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, touch (`mtk-tpd`), full-screen gestures, Wi-Fi, Dual-SIM 4G LTE RIL (`MOLY.LR13.R2.MP.V141.P1`), Bluetooth, Audio, Camera, Side Fingerprint, NXP HIDL 1.2 NFC fix (`ro.nfc.get_caps_supported=false`), Google Play Store & GMS (Global), and USB MTP/ADB (`0` crashes).
- **Safety & Root:** No root included (preserves existing KernelSU-Next/Magisk on `boot`). Never touches `vendor`, `boot`, `vendor_boot`, `proinfo`, or `nvram`; auto-backs up `vbmeta`.

---

## Live 120 Hz Benchmarks (`X6833B`)

| Test (120 Hz) | `r7` → **`r8+`** | Gain |
| :--- | :--- | :---: |
| **Home + Recents** | `240` → **`0`** missed | **-100%** |
| **Settings Scroll** | `2.65%` → **`0.08%`** jank | **-97%** |
| **Control Center Blur** | `2.04%` → **`0.95%`** jank | **-53%** |
| **Total SF Missed** | `624` → **`170`** frames | **-73%** |

<details>
<summary>Helio G99 Champion Optimizations & Donor Specs</summary>

### Key Optimizations
- **Mali-G57 Skia Vulkan + Kawase Blur:** `ro.hwui.use_vulkan=true`, `debug.hwui.renderer=skiavk`, `debug.renderengine.blur_algorithm=kawase` (~62% lower GPU blur load), `hwc.min.duration=2ms`, `acquired_buffers=4`.
- **GED Fast GPU DVFS + FPSGO 120 Hz Rescue:** 3× faster GPU ramp across MT6789's 45 OPP levels + FPSGO `boost_ta=1`, `ultra_rescue=1`, `thrm_temp_th=75°C`.
- **MT6789 PowerHAL & EAS:** Matched to X6833B's `powercontable.xml` (Mali-G57 OPP `0/4` `1100/1045 MHz`, `bigcores=6-7`), lockless UFS (`scheduler=none`), `6 ms` CFS preemption, and LITTLE-core `dex2oat`.
- **Core Linux `5.10` Fixes:** Disabled `iorapd` crash loop, HWC 2.3 `libsurfaceflinger.so` patch, 64/32-bit `libutils.so` `epoll_pwait2` patch, `460 DPI` (`375.6 dp`), `mi_ext` SELinux hardening, and `--performance-build` (`sCallStackDebuggingEnabled=false`).

### Target vs Donor Hardware
| Spec | Target (`X6833B`) | Global Donor (`emerald_r_global`) | China Donor (`rodin`) |
| :--- | :--- | :--- | :--- |
| **SoC** | Helio G99 (`MT6789`) | **Helio G99 (`MT6789`)** | Dimensity 8400 (`MT6899`) |
| **GPU** | Mali-G57 MC2 | **Mali-G57 MC2** | Immortalis-G720 MC7 |
| **Display** | `1080×2460` 120 Hz IPS | `1080×2400` 120 Hz | `1220×2712` 120 Hz AMOLED |
| **Vendor** | Android 12 (`VNDK 31`) | Android 17 | Android 17 / Linux `6.6` |

### Local Verification
```powershell
python -B -m unittest discover -s tests -v
```

</details>

---

## Other `X6833B` ROMs, Tools & Recoveries

| Project | Download |
| :--- | :---: |
| [**X6833B MultiBoot Manager**](https://github.com/Rimsovannara/x6833b_multiboot)<br>Native `1080×2460` Graphical Dual-Boot (`Slot A & B`, `dm-linear`) | [**v1.0 ZIP**](https://github.com/Rimsovannara/x6833b_multiboot/releases/latest) |
| [**OxygenOS 15 Global**](https://github.com/Rimsovannara/oxygenos15_port_infinix_X6833B)<br>Android 15 · `r10` · Full HW, Power key fixed | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/OxygenOS-15/OxygenOS15-CPH2605_15.0.0.2000_EX01-X6833B-Port-r10.zip/download) |
| [**HyperOS 4 Global & China**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B)<br>Android 17 · `global-r3` & `experimental-r11` · 120 Hz, Liquid Glass | [**Releases**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases) |
| [**HyperOS 3 Global**](https://github.com/Rimsovannara/hyperos3_global_port_infinix_X6833B)<br>Android 16 · `r3` · Global GMS, Full HW | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/HyperOS3-Global/HyperOS3-Global-OS3.0.308.0.WNFMIXM-X6833B-Port-r3.zip/download) |
| [**AOSP Custom ROMs Hub**](https://github.com/Rimsovannara/aosp_roms_infinix_X6833B)<br>Android 15–17 · `r7` · 30 ROMs | [**Hub**](https://sourceforge.net/projects/infinix-x6833b-roms/files/) |
| [**Nothing OS 5.0 Global**](https://github.com/Rimsovannara/nothingos5_port_infinix_X6833B)<br>Android 17 · `r6` · Beta (Wi-Fi only, no SIM) | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/NothingOS-5.0/NothingOS5-C5.0-261112-1938-X6833B-Port-r6.zip/download) |
| [**Pyongyang 2407 Modernized**](https://github.com/Rimsovannara/pyongyang2407_port_infinix_X6833B)<br>Android 17 · `r2` · crDroid + 2407 media | [**ZIP**](https://sourceforge.net/projects/infinix-x6833b-roms/files/Pyongyang-2407/Pyongyang2407-Modernized-A17-X6833B-r2.zip/download) |

**A14 Recoveries:** [OrangeFox](https://github.com/Rimsovannara/ofox_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [TWRP](https://github.com/Rimsovannara/recovery_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [PBRP](https://github.com/Rimsovannara/pbrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [SHRP](https://github.com/Rimsovannara/shrp_device_infinix_X6833B/releases/tag/v2.0-A14-240703V808) · [Lineage](https://github.com/Rimsovannara/lineage_recovery_infinix_X6833B/releases/tag/v2.0-A14-240703V808)
