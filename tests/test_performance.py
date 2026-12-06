import importlib.util
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


port = load("port_hyperos4")
check = load("check_performance")


def read_props(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines()
                if line.strip() and not line.lstrip().startswith("#"))


class PerformanceTests(unittest.TestCase):
    def test_performance_build_is_explicit_and_overrides_donor_debug_flag(self):
        for performance, expected in ((False, "1"), (True, "0")):
            with self.subTest(performance=performance), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                product = root / "product/etc/build.prop"
                product.parent.mkdir(parents=True)
                product.write_text("ro.debuggable=1\n")
                stats = {}
                port.patch_props(root, stats, performance_build=performance)
                self.assertEqual(expected, read_props(product)["ro.debuggable"])
                system = read_props(root / "system/system/build.prop")
                self.assertEqual(expected, system["ro.debuggable"])
                self.assertEqual("0", system["ro.adb.secure"])
                self.assertEqual("false", read_props(product)["ro.surface_flinger.enable_frame_rate_override"])
                self.assertEqual("performance" if performance else "debug", stats["build_profile"])

    def test_vendor_defaults_do_not_replace_graphics_startup_overrides(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / p for p in (
                "system/system/build.prop", "system_ext/etc/build.prop",
                "vendor/build.prop", "product/etc/build.prop")]
            # Simulate conflicts both in untouched stock vendor and later donor product.
            conflicting = ("ro.surface_flinger.max_frame_buffer_acquired_buffers=6\n"
                           "ro.surface_flinger.has_wide_color_display=true\n"
                           "ro.hwui.use_vulkan=false\n"
                           "debug.hwui.renderer=skiagl\n"
                           "debug.renderengine.blur_algorithm=kawase2\n"
                           "debug.sf.enable_gl_backpressure=1\n"
                           "dalvik.vm.usap_pool_enabled=false\n"
                           "vendor.debug.sf.hwc.min.duration=23000000\n"
                           "vendor.debug.sf.cpupolicy=1\n"
                           "debug.sf.late.sf.duration=23000000\n"
                           "ro.lmk.psi_complete_stall_ms=150\n"
                           "ro.lmk.thrashing_limit_decay=50\n"
                           "ro.lmk.swap_free_low_percentage=20\n")
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(conflicting)
            stats = {}
            port.patch_props(root, stats)
            first = read_props(paths[-1])
            port.patch_props(root, {})
            self.assertEqual(first, read_props(paths[-1]), "Repeated patch must preserve effective properties")
            self.assertEqual(conflicting, paths[2].read_text(), "Stock vendor stays untouched")
            merged = {}
            for path in paths:
                merged.update(read_props(path))
            self.assertEqual("4", merged["ro.surface_flinger.max_frame_buffer_acquired_buffers"])
            self.assertEqual("false", merged["ro.surface_flinger.has_wide_color_display"])
            self.assertEqual("true", merged["ro.hwui.use_vulkan"])
            self.assertEqual("skiavk", merged["debug.hwui.renderer"])
            self.assertEqual("skiagl", merged["debug.renderengine.backend"])
            self.assertEqual("kawase", merged["debug.renderengine.blur_algorithm"])
            self.assertEqual("0", merged["debug.sf.enable_gl_backpressure"])
            self.assertEqual("true", merged["dalvik.vm.usap_pool_enabled"])
            self.assertEqual("13800000", merged["debug.sf.late.sf.duration"])
            self.assertEqual("2000000", merged["vendor.debug.sf.hwc.min.duration"])
            self.assertEqual("50", merged["ro.lmk.psi_complete_stall_ms"])
            self.assertEqual("2", merged["ro.lmk.thrashing_limit_decay"])
            self.assertEqual("30", merged["ro.lmk.swap_free_low_percentage"])
            self.assertEqual("1", merged["persist.sys.gc_booster.enable"])
            self.assertEqual("true", merged["persist.sys.enable_inputopts"])
            self.assertEqual("false", merged["persist.sys.stability.PrereadEnable"])
            self.assertEqual("6-7", merged["persist.sys.miui_animator_sched.bigcores"])
            self.assertEqual("6-7", merged["persist.sys.miui_animator_sched.big_prime_cores"])
            self.assertEqual("true", merged["persist.sys.turbosched.local.viptask.balance.enable"])
            self.assertEqual("link,priority", merged["persist.sys.turbosched.policy_list"])

    def test_init_rc_contains_champion_mt6789_stack(self):
        rc = (Path(__file__).resolve().parents[1] / "patches/init.x6833b_hyperos4.rc").read_text(encoding="utf-8")
        for expected in (
            "setprop debug.renderengine.backend skiagl",
            "setprop debug.renderengine.blur_algorithm kawase",
            "setprop debug.hwui.renderer skiavk",
            "setprop persist.sys.miui_animator_sched.bigcores 6-7",
            "write /proc/sys/vm/vfs_cache_pressure 50",
            "write /proc/sys/kernel/sched_schedstats 0",
            "write /proc/sys/kernel/sched_latency_ns 6000000",
            "write /dev/cpuctl/display/cpu.uclamp.min 35",
            "write /dev/cpuctl/foreground/cpu.uclamp.min 15",
            "write /sys/block/sdc/queue/scheduler none",
            "write /sys/kernel/ged/hal/loading_base_dvfs_step 12",
            "write /sys/module/ged/parameters/g_fb_dvfs_threshold 50",
            "write /sys/kernel/fpsgo/fbt/boost_ta 1",
            "write /sys/kernel/fpsgo/fbt/ultra_rescue 1",
            "write /sys/kernel/fpsgo/fbt/thrm_temp_th 75",
            "write /sys/kernel/fpsgo/fstb/adopt_low_fps 0",
            "write /sys/kernel/fpsgo/fstb/margin_mode 2",
        ):
            self.assertIn(expected, rc)

    def test_diagnostic_uses_effective_values_not_requested_properties(self):
        props = check.parse_props("[vendor.debug.sf.hwc.min.duration]: [2000000]\n"
                                  "[debug.sf.enable_gl_backpressure]: [0]\n")
        result = check.summarize(props,
            "NUM_FRAMEBUFFER_SURFACE_BUFFERS=6]\nHWC min duration: 23000000 ns",
            "Total frames rendered: 100\nJanky frames: 8 (8%)\n"
            "Janky frames (legacy): 70 (70%)\n95th percentile: 42ms\n95th gpu percentile: 15ms",
            "mWakefulness=Dozing")
        self.assertFalse(result["display_confirmed_awake"])
        self.assertEqual(23_000_000, result["effective_hwc_min_ns"])
        self.assertEqual(8.0, result["systemui"]["janky_percent_since_reset"])
        self.assertEqual(15, result["systemui"]["gpu_p95_ms"])
        self.assertEqual(4, len(result["warnings"]))

    def test_incomplete_dump_does_not_report_zero_jank(self):
        result = check.summarize({}, "Permission Denial", "", "")
        self.assertIsNone(result["effective_hwc_min_ns"])
        self.assertIsNone(result["systemui"]["janky_percent_since_reset"])
        self.assertTrue(result["warnings"])

    def test_active_usap_is_not_marked_disabled_from_dalvik_default(self):
        result = check.summarize(
            {"dalvik.vm.usap_pool_enabled": "false"},
            "NUM_FRAMEBUFFER_SURFACE_BUFFERS=4]\nHWC min duration: 2000000 ns",
            "", "mWakefulness=Awake", "usap_pool_enabled=true\nusap_pool_size_max=3\n",
            "PID NAME\n1923 usap64\n969 zygote64\n")
        self.assertEqual("true", result["usap"]["configured_enabled"])
        self.assertEqual(1, result["usap"]["observed_pool_process_count"])
        self.assertFalse(any("USAP" in warning for warning in result["warnings"]))

    def test_missing_usap_observation_is_reported_as_unknown(self):
        result = check.summarize({"dalvik.vm.usap_pool_enabled": "false"}, "", "", "")
        self.assertIsNone(result["usap"]["observed_pool_process_count"])
        self.assertTrue(any("activity is unknown" in warning for warning in result["warnings"]))
        self.assertFalse(any("is disabled" in warning for warning in result["warnings"]))

    def test_schedboost_handles_inline_xml_and_preserves_unrelated_policy(self):
        fixture = '''<schedboost_config><!-- keep this comment -->
<ConfigGroup name="UNCHANGED"><param key="0x00400200">77</param></ConfigGroup>
<ConfigGroup extra="yes" name="MTK_GPU_AND_CPU_BOOST_LIST"><param unit="kHz" key="0x00400000">1800000</param><param key="0x00400100">2000000</param><param key="0x00400200">2000000</param><param key="0x01438500">100</param><param key="0x00c00000">35</param><param key="0x01404300">0</param><param key="other">42</param></ConfigGroup>
<ConfigGroup name="MTK_GAME_POLICY_OPEN_LIST"><param key="0x02064a00">3000000</param></ConfigGroup>
</schedboost_config>'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cfg = root / "system_ext/etc/schedboost_config.xml"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(fixture)
            stats = {}
            port.patch_schedboost_config(root, stats)
            tree = ET.parse(cfg)
            group = tree.find(".//ConfigGroup[@name='MTK_GPU_AND_CPU_BOOST_LIST']")
            params = {p.get("key"): p.text for p in group.findall("param")}
            self.assertEqual({
                "0x00400000": "2000000", "0x00400100": "2200000",
                "0x01438300": "100", "0x00c00000": "0",
                "0x01404300": "1", "0x01408300": "60",
                "0x0300c000": "15", "other": "42",
            }, params)
            self.assertEqual("kHz", group.find("param[@key='0x00400000']").get("unit"))
            self.assertEqual("77", tree.find(".//ConfigGroup[@name='UNCHANGED']/param").text)
            self.assertEqual([], tree.findall(".//ConfigGroup[@name='MTK_GAME_POLICY_OPEN_LIST']/param"))
            self.assertIn("keep this comment", cfg.read_text())
            self.assertEqual(3, stats["schedboost_cluster2_entries_removed"])
            first = cfg.read_bytes()
            port.patch_schedboost_config(root, {})
            self.assertEqual(first, cfg.read_bytes())

    def test_cust_device_features_replaces_mt6899_perf_boost_and_marks_hyperlights(self):
        fixture = '''<?xml version="1.0" encoding="UTF-8"?>
<cust_features><cust_feature>
<string-array name="miui_mtk_perf_boost_config">
<item>0x00400000</item><item>1000000</item>
<item>0x00400100</item><item>1000000</item>
<item>0x00c00000</item><item>39</item>
</string-array>
<bool name="keep_me">true</bool>
</cust_feature></cust_features>'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cfg = root / "product/etc/cust_features/device_features.xml"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(fixture)
            stats = {}
            port.patch_cust_device_features(root, stats)
            tree = ET.parse(cfg)
            items = [n.text for n in tree.findall(".//string-array[@name='miui_mtk_perf_boost_config']/item")]
            pairs = dict(zip(items[0::2], items[1::2]))
            self.assertEqual("1800000", pairs["0x00400000"])
            self.assertEqual("2200000", pairs["0x00400100"])
            self.assertEqual("4", pairs["0x00c00000"])
            self.assertEqual("50", pairs["0x01408300"])
            self.assertEqual("1", pairs["0x01404300"])
            self.assertEqual("15", pairs["0x0300c000"])
            self.assertEqual("Infinix", tree.find(".//string[@name='hyper_lights_unsupported_brand']").text)
            self.assertEqual("true", tree.find(".//bool[@name='keep_me']").text)
            first = cfg.read_bytes()
            port.patch_cust_device_features(root, {})
            self.assertEqual(first, cfg.read_bytes())

    def test_launch_boost_rc_disables_iorapd_for_kernel510(self):
        fixture = ("service iorapd /system_ext/bin/iorapd\n"
                   "    class main\n"
                   "on property:persist.sys.stability.PrereadEnable=true\n"
                   "    start iorapd\n")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rc = root / "system_ext/etc/init/init.launch_boost.rc"
            rc.parent.mkdir(parents=True)
            rc.write_text(fixture)
            port.patch_kernel510_init_shims(root, root, {})
            out = rc.read_text()
            self.assertIn("disabled", out)
            self.assertNotIn("\n    start iorapd\n", out)

    def test_schedboost_rejects_missing_or_duplicate_keys_without_writing(self):
        for extra in ("", '<param key="0x00400100">2</param><param key="0x00c00000">4</param>'):
            fixture = ('<root><ConfigGroup name="MTK_GPU_AND_CPU_BOOST_LIST">'
                       '<param key="0x00400000">1800000</param>'
                       '<param key="0x00400100">2000000</param>' + extra + '</ConfigGroup></root>')
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                cfg = root / "system_ext/etc/schedboost_config.xml"
                cfg.parent.mkdir(parents=True)
                cfg.write_text(fixture)
                before = cfg.read_bytes()
                stats = {}
                with self.assertRaises(RuntimeError):
                    port.patch_schedboost_config(root, stats)
                self.assertEqual(before, cfg.read_bytes())
                self.assertNotIn("schedboost_config_patched", stats)

    def test_target_features_replace_donor_display_modes_and_hardware_flags(self):
        fixture = '''<features><!-- preserve donor software features -->
<bool extra="yes" name='support_aod'>true</bool>
<integer name='defaultFps'>144</integer><integer name='fod_solution'>3</integer>
<integer-array name='fpsList'><item>144</item><item>60</item><item>120</item></integer-array>
<bool name='unrelated_software_feature'>true</bool></features>'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            features = root / "product/etc/device_features"
            features.mkdir(parents=True)
            src = features / "rodin.xml"
            dst = features / "Infinix-X6833B.xml"
            src.write_text(fixture)
            port.patch_device_features_xml(root, {})
            tree = ET.parse(dst)
            self.assertEqual(["120", "90", "60"],
                             [n.text for n in tree.findall(".//integer-array[@name='fpsList']/item")])
            self.assertEqual("120", tree.find(".//integer[@name='defaultFps']").text)
            self.assertEqual("0", tree.find(".//integer[@name='fod_solution']").text)
            self.assertEqual("false", tree.find(".//bool[@name='support_aod']").text)
            self.assertEqual("false", tree.find(".//bool[@name='support_hdr_hbm_brighten']").text)
            self.assertEqual("true", tree.find(".//bool[@name='unrelated_software_feature']").text)
            self.assertEqual(fixture, src.read_text())
            self.assertIn("preserve donor software features", dst.read_text())

    def test_ambiguous_target_features_do_not_replace_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            features = root / "product/etc/device_features"
            features.mkdir(parents=True)
            (features / "rodin.xml").write_text(
                '<features><integer name="defaultFps">120</integer>'
                '<integer name="defaultFps">144</integer></features>')
            dst = features / "Infinix-X6833B.xml"
            dst.write_text("previous output")
            with self.assertRaises(RuntimeError):
                port.patch_device_features_xml(root, {})
            self.assertEqual("previous output", dst.read_text())


if __name__ == "__main__":
    unittest.main()
