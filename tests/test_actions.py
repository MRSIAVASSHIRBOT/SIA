import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

from el_agent import actions


def test_capture_screenshot_uses_mss_png_encoder_without_pillow(tmp_path, monkeypatch):
    expected_png = b"\x89PNG\r\n\x1a\nencoded-by-mss"
    shot = SimpleNamespace(rgb=b"rgb-pixels", size=(320, 200))
    monitor = {"left": 0, "top": 0, "width": 320, "height": 200}
    encoder_calls = []

    class FakeCapture:
        monitors = [{}, monitor]

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def grab(self, selected_monitor):
            assert selected_monitor is monitor
            return shot

    def fake_to_png(rgb, size):
        encoder_calls.append((rgb, size))
        return expected_png

    mss_module = ModuleType("mss")
    mss_module.mss = lambda: FakeCapture()
    mss_tools_module = ModuleType("mss.tools")
    mss_tools_module.to_png = fake_to_png
    mss_module.tools = mss_tools_module

    monkeypatch.setitem(sys.modules, "mss", mss_module)
    monkeypatch.setitem(sys.modules, "mss.tools", mss_tools_module)
    monkeypatch.setattr(actions.platform, "system", lambda: "Windows")

    result = actions.capture_screenshot(tmp_path)

    saved_file = Path(result["local_path"])
    assert saved_file.parent == tmp_path
    assert saved_file.read_bytes() == expected_png
    assert result["width"] == 320
    assert result["height"] == 200
    assert result["filename"].endswith(".png")
    assert encoder_calls == [(shot.rgb, shot.size)]
