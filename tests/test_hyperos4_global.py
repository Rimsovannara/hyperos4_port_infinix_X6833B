import importlib.util
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET


REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


port_gl = load("port_hyperos4_global")
unpack_mod = load("unpack_image")


def read_props(path: Path) -> dict[str, str]:
    return dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    )


class HyperOS4GlobalTests(unittest.TestCase):
    def test_global_props_include_liquid_glass_champion_120hz_and_nfc_fix(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for rel in (
                "system/system/build.prop",
                "system_ext/etc/build.prop",
                "product/etc/build.prop",
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("ro.debuggable=1\nro.nfc.get_caps_supported=true\n", encoding="utf-8")

            stats = {}
            port_gl.patch_props(root, stats, performance_build=True)

            sys_p = read_props(root / "system/system/build.prop")
            prod_p = read_props(root / "product/etc/build.prop")

            self.assertEqual(sys_p["ro.product.system.name"], "X6833B-GL")
            self.assertEqual(sys_p["ro.nfc.get_caps_supported"], "false")
            self.assertEqual(prod_p["ro.nfc.get_caps_supported"], "false")
            self.assertEqual(prod_p["ro.nfc.observe_mode_supported"], "false")
            self.assertEqual(prod_p["ro.debuggable"], "0")
            self.assertEqual(prod_p["ro.hwui.use_vulkan"], "true")
            self.assertEqual(prod_p["debug.hwui.renderer"], "skiavk")
            self.assertEqual(prod_p["debug.renderengine.backend"], "skiagl")
            self.assertEqual(prod_p["debug.renderengine.blur_algorithm"], "kawase")
            self.assertEqual(prod_p["persist.sys.advanced_visual_release"], "6")
            self.assertEqual(prod_p["persist.sys.background_blur_version"], "4")
            self.assertEqual(prod_p["persist.sys.bionic_material_supported"], "true")
            self.assertEqual(prod_p["persist.sys.miui_animator_sched.bigcores"], "6-7")

    def test_device_features_merges_vendor_and_product_xml_with_x6833b_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vdir = root / "donor_vendor_features"
            pdir = root / "product/etc/device_features"
            vdir.mkdir(parents=True)
            pdir.mkdir(parents=True)
            (vdir / "emerald.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                "<features>\n"
                '  <bool name="support_aod">true</bool>\n'
                '  <bool name="is_oled">true</bool>\n'
                '  <integer name="screen_effect_supported">1</integer>\n'
                '  <bool name="keep_from_vendor">true</bool>\n'
                "</features>\n",
                encoding="utf-8",
            )
            (pdir / "emerald.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                "<features>\n"
                '  <bool name="keep_from_product">true</bool>\n'
                "</features>\n",
                encoding="utf-8",
            )

            stats = {}
            port_gl.patch_device_features_xml(root, stats)
            out = pdir / "Infinix-X6833B.xml"
            self.assertTrue(out.exists())
            vals = {el.get("name"): el.text for el in ET.parse(out).getroot()}
            self.assertEqual(vals["screen_effect_supported"], "1")
            self.assertEqual(vals["support_aod"], "false")
            self.assertEqual(vals["is_oled"], "false")
            self.assertEqual(vals["defaultFps"], "120")
            self.assertEqual(vals["keep_from_vendor"], "true")
            self.assertEqual(vals["keep_from_product"], "true")

    def test_debloat_removes_finddevice_and_msa_while_keeping_gms(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for rel in (
                "product/priv-app/MIUIFindDevice/MIUIFindDevice.apk",
                "product/app/MSA-Global/MSA-Global.apk",
                "product/overlay/emerald_overlay.apk",
                "product/priv-app/Phonesky/Phonesky.apk",
                "product/priv-app/GmsCore/GmsCore.apk",
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"apk")

            stats = {}
            port_gl.apply_debloat(root, REPO / "config/debloat_global.txt", stats)
            self.assertFalse((root / "product/priv-app/MIUIFindDevice").exists())
            self.assertFalse((root / "product/app/MSA-Global").exists())
            self.assertFalse((root / "product/overlay/emerald_overlay.apk").exists())
            self.assertTrue((root / "product/priv-app/Phonesky/Phonesky.apk").exists())
            self.assertTrue((root / "product/priv-app/GmsCore/GmsCore.apk").exists())

    def test_selinux_sanitizes_none_and_preserves_hyphenated_ere_paths(self):
        self.assertEqual(port_gl.escape_fc_path("product/priv-app/GoogleDialer/app.apk"), "product/priv-app/GoogleDialer/app\\.apk")
        self.assertEqual(unpack_mod.escape_fc_path("product/data-app/Test.apk"), "product/data-app/Test\\.apk")
        self.assertFalse(port_gl.is_valid_selinux_ctx("<<none>>"))
        self.assertFalse(port_gl.is_valid_selinux_ctx("u:object_r:unlabeled:s0"))
        self.assertFalse(port_gl.is_valid_selinux_ctx("u:object_r:mi_ext_file:s0"))
        self.assertTrue(port_gl.is_valid_selinux_ctx("u:object_r:system_file:s0"))

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config"
            cfg.mkdir(parents=True)
            apk = root / "product/priv-app/GoogleDialer/GoogleDialer.apk"
            apk.parent.mkdir(parents=True)
            apk.write_bytes(b"x")
            (cfg / "product_fs_config").write_text("/product 0 0 0755\n/product/priv-app 0 0 0755\n", encoding="utf-8")
            (cfg / "product_file_contexts").write_text("/product u:object_r:system_file:s0\n/product/priv-app <<none>>\n", encoding="utf-8")
            (cfg / "mi_ext_file_contexts").write_text("/mi_ext/product/priv-app/GoogleDialer/GoogleDialer\\.apk <<none>>\n", encoding="utf-8")

            extra_fs, extra_fc = port_gl.load_extra_metadata(root, ("mi_ext",))
            self.assertEqual(extra_fc, {})
            _, fc_path = port_gl.sync_erofs_configs(root, "product", extra_fs, extra_fc)
            fc_txt = fc_path.read_text(encoding="utf-8")
            self.assertNotIn("<<none>>", fc_txt)
            self.assertNotIn("priv\\-app", fc_txt)
            self.assertIn("/product/priv-app/GoogleDialer/GoogleDialer\\.apk u:object_r:system_file:s0", fc_txt)

    def test_kernel510_shims_install_shared_init_rc(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            init_dir = root / "system/system/etc/init"
            sext_init = root / "system_ext/etc/init"
            init_dir.mkdir(parents=True)
            sext_init.mkdir(parents=True)
            (init_dir / "bpfloader.rc").write_text(
                "service bpfloader /system/bin/bpfloader\n    critical\n    reboot_on_failure reboot\n    wait_for_prop bpf.progs_loaded 1\n",
                encoding="utf-8",
            )
            (sext_init / "init.launch_boost.rc").write_text(
                "service iorapd /system_ext/bin/iorapd\n    class main\non boot\n    start iorapd\n",
                encoding="utf-8",
            )
            stats = {}
            port_gl.patch_kernel510_init_shims(root, REPO, stats)
            self.assertTrue((init_dir / "init.x6833b_hyperos4.rc").exists())
            bpf_txt = (init_dir / "bpfloader.rc").read_text(encoding="utf-8")
            self.assertIn("setprop bpf.progs_loaded 1", bpf_txt)
            self.assertNotIn("\n    critical\n", bpf_txt)
            lb_txt = (sext_init / "init.launch_boost.rc").read_text(encoding="utf-8")
            self.assertIn("disabled", lb_txt)
