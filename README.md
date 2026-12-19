# HyperOS 4 Global & China — Infinix Note 30 (`X6833B`)

**Android 17** · **Global `OS4.0.1.0.XFOMIXM` (`global-r3`)** · **China `OS4.0.5.0.XOJCNXM` (`experimental-r11`)** · **120 Hz + Liquid Glass** · **No Root**

[![HyperOS 4 Global](https://img.shields.io/badge/Download-HyperOS%204%20Global%20(A17)-2ea44f?style=for-the-badge&logo=github)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/global-r3)
[![HyperOS 4 China](https://img.shields.io/badge/Download-HyperOS%204%20China%20(A17)-1f6feb?style=for-the-badge&logo=github)](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r11)

Live-verified, **Helio G99 (`MT6789`) tuned HyperOS 4 (Android 17)** ports for **Infinix Note 30 (`X6833B`)** — available in both **Global (`emerald_r_global`, exact MT6789 twin with full Google Play Services)** and **China (`rodin`)**, with locked 120 Hz scrolling, Liquid Glass Blur v4, Mali-G57 Skia Vulkan HWUI, and full core hardware support.

---

## Choose Your Build

| Edition | Download |
| :--- | :---: |
| **HyperOS 4 Global** *(Recommended)*<br>`OS4.0.1.0.XFOMIXM` (`global-r3`) · **MT6789** donor (`emerald_r_global`) · GMS + Play Store | [**`global-r3`**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/global-r3) |
| **HyperOS 4 China**<br>`OS4.0.5.0.XOJCNXM` (`experimental-r11`) · `rodin` donor · EN/CN | [**`r11`**](https://github.com/Rimsovannara/hyperos4_port_infinix_X6833B/releases/tag/experimental-r11) |

---

## 4-Step Install Guide

**Requirements:** Unlocked bootloader, stock **Android 14 (`240703V808`)** base, and a custom recovery (OrangeFox / TWRP / PBRP / SHRP / Lineage). Back up your data first.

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

- **Target (`X6833B`):** Helio G99 (`MT6789`) · Mali-G57 MC2 · `1080×2460` 120 Hz IPS · Vendor A12 (`VNDK 31`)
- **Global Donor (`emerald_r_global`):** Helio G99 (`MT6789`) · Mali-G57 MC2 · `1080×2400` 120 Hz · Android 17
- **China Donor (`rodin`):** Dimensity 8400 (`MT6899`) · Immortalis-G720 MC7 · `1220×2712` 120 Hz AMOLED · Android 17 / Linux `6.6`

### Local Verification
```powershell
python -B -m unittest discover -s tests -v
```

</details>

---

*Ported, maintained, and live-verified on real `X6833B` hardware by **RimSovannra**.*
