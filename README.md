# Experimental HyperOS 4 (Android 17) Port ROM Pipeline for Infinix Note 30 (`X6833B`)

Automated **GitHub Actions** ROM porting pipeline that downloads the official **Redmi Turbo 4 / POCO X7 Pro (`rodin`) HyperOS 4 (`OS4.0.4.0.XOJCNXM`, Android 17.0)** OTA package, merges `mi_ext`, applies X6833B (`mt6789`) hardware/display/VNDK31/kernel-5.10 compatibility shims, repacks EROFS within X6833B's `10.17 GB` `super` partition, and produces a **recovery-flashable dynamic-partition ZIP** compatible with **OrangeFox, PBRP, SHRP, and TWRP**.

> **Experimental R&D Status:** Porting Android 17 (API 37, 64-bit-only, kernel `6.6.118`) system images onto X6833B's stock Android 12 vendor (`230113V298`, VNDK 31, kernel `5.10.136`) bridges a 6-API-level Treble gap. Expect iterative bootloop debugging (`adb logcat` + `/sys/fs/pstore/`) and HAL/kernel backporting as needed.

## What the Pipeline Does
1. Downloads official `rodin-ota_full-OS4.0.4.0.XOJCNXM-user-17.0-4f53a233f4.zip` directly on GitHub Actions (`ubuntu-22.04`).
2. Extracts `system`, `product`, `system_ext`, and `mi_ext` via `payload-dumper-go` v2.1.0 and unpacks EROFS + `fs_config` + `file_contexts` via `sekaiacg/erofs-tools` v1.9.4.
3. Runs `scripts/port_hyperos4.py`:
   - Merges `mi_ext` into `product` / `system` / `system_ext` (since X6833B `super` has no `mi_ext` partition).
   - Debloats China/AI/`rodin`-only packages & conflicting `rodin`/`mt6899`/`Uwb` overlays so `system + product + system_ext` fits inside X6833B's `10,173,579,264` B `super` `main` group with stock `vendor` preserved.
   - Patches `build.prop` for X6833B (`1080×2460`, `480` dpi, notch, `mt6789`, disables `cust_erofs` & `tango`), registers VNDK 31 in `system_ext/etc/vintf/manifest.xml`, makes `bpfloader.rc`/`apexd.rc` non-fatal on kernel `5.10.136`, and enables early USB ADB (`ro.adb.secure=0`, `persist.sys.usb.config=mtp,adb`) + `/dev/kmsg` boot milestone logging (`patches/init.x6833b_hyperos4.rc`).
4. Repacks EROFS with exact updated `fs_config` & `file_contexts`, enforces X6833B `super` space budget, and packages a streaming `gunzip` + `lptools` dynamic-partition recovery ZIP (`installer/META-INF/com/google/android/update-binary`).

## Flashing & Debugging in Recovery (OrangeFox / PBRP / SHRP / TWRP)
1. **Back up** `System Image`, `Product Image`, `System_EXT Image`, and `VBMeta` in recovery first!
2. Flash `HyperOS4-OS4.0.4.0.XOJCNXM-X6833B-Experimental-Port-*.zip` in recovery.
   - *Safe design:* Only resizes/flashes `system`, `product`, and `system_ext` on your active slot; never touches `vendor`, `vendor_boot` (recovery), `boot`, `proinfo`, or `nvram`.
3. **Wipe → Format Data → yes**, then **Reboot → System**.
4. Connect USB to a PC and capture boot logs:
   ```bash
   adb logcat -b all > hyperos4_boot.log
   ```
   If it bootloops, hold **Power + Volume Up** to return straight to recovery and pull `/sys/fs/pstore/console-ramoops*` for analysis.
