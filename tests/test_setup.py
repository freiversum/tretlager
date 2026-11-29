import subprocess
import threading
import time

from tretlager.core import setup

OSSL = """Message digest algorithm  : SHA256
Signer's certificate:
	------------------
	Signer #0:
		Subject: jurisdictionC=US,jurisdictionST=Delaware,businessCategory=Private Organization,CN=Zwift\\, Inc.,serialNumber=5463328,O=Zwift\\, Inc.,L=Long Beach,ST=California,C=US
		Issuer : CN=SSL.com EV Code Signing Intermediate CA RSA R3,O=SSL Corp
Succeeded
"""


def test_parse_signer_and_requirements():
    signer = setup.parse_signer(OSSL)
    assert signer.startswith("jurisdictionC=US")
    assert all(part in signer for part in setup.SIGNER_REQUIRED)


def test_parse_signer_missing():
    assert setup.parse_signer("Failed") == ""


def test_parse_gltest():
    out = "ChoosePixelFormat: 25\nGL_VENDOR:   NVIDIA Corporation\nGL_RENDERER: NVIDIA GeForce RTX 3050 Ti Laptop GPU/PCIe/SSE2\nGL_VERSION:  4.6.0 NVIDIA 580.178.04\n"
    r = setup.parse_gltest(out)
    assert r == {"gl_vendor": "NVIDIA Corporation", "gl_renderer": "NVIDIA GeForce RTX 3050 Ti Laptop GPU/PCIe/SSE2",
                 "gl_version": "4.6.0 NVIDIA 580.178.04"}


def test_graphics_env():
    assert setup.graphics_env({"offload": True}) == {"__NV_PRIME_RENDER_OFFLOAD": "1",
                                                      "__GLX_VENDOR_LIBRARY_NAME": "nvidia"}
    assert setup.graphics_env({"offload": False}) == {}


def test_game_version_utf16_reference(tmp_path):
    (tmp_path / "Zwift_ver_cur_filename.txt").write_bytes("Zwift_ver_cur.167761.xml".encode("utf-16-le"))
    (tmp_path / "Zwift_ver_cur.167761.xml").write_text('<Zwift version="1.0.167761" sversion="1.124.0 (167761)"/>')
    assert setup.game_version(tmp_path) == "1.124.0 (167761)"
    assert setup.game_version(tmp_path / "missing") == ""


def test_verb_weights_cover_all_verbs():
    assert set(setup.VERB_WEIGHT) == set(setup.VERBS) and sum(setup.VERB_WEIGHT.values()) == 100


def test_run_setup_skips_done_and_stops_on_error():
    class Done(setup.Step):
        id = "a"
        def done(self, ctx): return True

    class Fails(setup.Step):
        id = "b"
        def done(self, ctx): return False
        def run(self, ctx): raise setup.SetupError("broken")

    class Never(setup.Step):
        id = "c"
        def done(self, ctx): raise AssertionError("must not run")

    calls = []
    old = setup.STEPS
    setup.STEPS = [Done(), Fails(), Never()]
    try:
        ok = setup.run_setup(setup.Context(), lambda i, s, t: calls.append((i, s, t)))
    finally:
        setup.STEPS = old
    assert not ok
    assert calls == [("a", "skipped", "already done"), ("b", "running", ""), ("b", "error", "broken")]


# --- Context.run(): waits for the process, not for the end of the pipe ---------------------------
# Wine helpers inherit the output pipe and outlive the command. Until 2026-11-13 run() read until
# end-of-file and therefore hung: after the .NET installation the setup stood still for half an hour.

def _ctx():
    lines = []
    ctx = setup.Context(log=lines.append)
    return ctx, lines


def test_run_logs_output_and_returns_code():
    ctx, lines = _ctx()
    assert ctx.run(["sh", "-c", "echo hello; echo world >&2; exit 3"], env={}) == 3
    assert "hello" in lines and "world" in lines


def test_run_returns_when_a_child_keeps_the_pipe_open(monkeypatch):
    """The command exits, a grandchild holds the pipe: run() must not wait for it."""
    monkeypatch.setattr(setup, "OUTPUT_GRACE", 0.5)
    ctx, lines = _ctx()
    started = time.monotonic()
    # The background sleep inherits stdout, so the pipe stays open for 30 s
    rc = ctx.run(["sh", "-c", "echo before; sleep 30 & exit 0"], env={}, timeout=3600)
    took = time.monotonic() - started
    assert rc == 0
    assert "before" in lines                      # output up to then is kept
    assert took < 10, f"run() waited {took:.1f} s for the pipe"


def test_run_honours_cancel():
    ctx, _lines = _ctx()
    threading.Timer(0.3, ctx.cancel.set).start()
    started = time.monotonic()
    ctx.run(["sh", "-c", "sleep 30"], env={}, timeout=3600)
    assert time.monotonic() - started < 10


def test_run_honours_timeout():
    ctx, _lines = _ctx()
    started = time.monotonic()
    ctx.run(["sh", "-c", "sleep 30"], env={}, timeout=1)
    assert time.monotonic() - started < 10


def test_wine_env_keeps_cuda_out_of_zwift(monkeypatch):
    # GStreamer's nvcodec opened a CUDA context in Zwift's process when the clip recording started,
    # which crashed the NVIDIA driver (report 2026-11-28, reproduced on tinytin 2026-11-29).
    monkeypatch.delenv("GST_PLUGIN_FEATURE_RANK", raising=False)
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    env = setup.Context().wine_env
    assert env["CUDA_VISIBLE_DEVICES"] == "-1"
    ranks = env["GST_PLUGIN_FEATURE_RANK"].split(",")
    assert "nvh264enc:NONE" in ranks and "nvh264dec:NONE" in ranks


def test_wine_env_cuda_user_value_wins(monkeypatch):
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    assert setup.Context().wine_env["CUDA_VISIBLE_DEVICES"] == "0"


def test_gst_feature_rank_user_value_wins():
    # GStreamer applies the entries in order, so the user's own value has to come last.
    assert setup.gst_feature_rank("nvh264enc:257") == "nvh264enc:NONE,nvh264dec:NONE,nvh264enc:257"
    assert setup.gst_feature_rank("") == setup.GST_RANKS


def test_refresh_gst_registry_runs_with_wine_env(monkeypatch, tmp_path):
    tool = tmp_path / "gst-inspect-1.0"
    tool.write_text("#!/bin/sh\nexit 0\n")
    tool.chmod(0o755)
    calls = []

    def fake_run(cmd, env, **kw):
        calls.append((cmd, env))
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(setup.subprocess, "run", fake_run)
    env = {"PATH": str(tmp_path), "CUDA_VISIBLE_DEVICES": "-1"}
    assert setup.refresh_gst_registry(env)
    assert calls == [([str(tool), "coreelements"], env)]


def test_refresh_gst_registry_without_tool(tmp_path):
    assert not setup.refresh_gst_registry({"PATH": str(tmp_path)})


def test_refresh_gst_registry_timeout_is_harmless(monkeypatch, tmp_path):
    tool = tmp_path / "gst-inspect-1.0"
    tool.write_text("#!/bin/sh\n")
    tool.chmod(0o755)

    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 60)
    monkeypatch.setattr(setup.subprocess, "run", slow)
    assert not setup.refresh_gst_registry({"PATH": str(tmp_path)})
