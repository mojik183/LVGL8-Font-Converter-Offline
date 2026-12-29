import os
import shlex
import sys
from pathlib import Path


def project_root():
    # Works from source tree and from a PyInstaller one-folder build.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def find_node():
    root = project_root()
    candidates = [
        root / "runtime" / "node.exe",
        root / "node.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    env_node = os.environ.get("LVFC_NODE")
    if env_node and Path(env_node).exists():
        return env_node
    from shutil import which
    return which("node.exe") or which("node")


def find_engine():
    root = project_root()
    candidates = [
        root / "engine" / "node_modules" / "lv_font_conv" / "lv_font_conv.js",
        root / "engine" / "lv_font_conv.js",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def build_command(sources, options, validate=True):
    if validate:
        if not sources:
            raise ValueError("Add at least one font source.")
        if not options.get("output"):
            raise ValueError("Choose an output file.")
        for source in sources:
            if not Path(source["path"]).is_file():
                raise ValueError(f"Font file does not exist: {source['path']}")
            if not source.get("ranges"):
                raise ValueError(f"No character ranges selected for {source['path']}.")

    args = []
    for source in sources:
        args.extend(["--font", source["path"]])
        for selected_range in source.get("ranges", []):
            args.extend(["--range", selected_range])

    args.extend(["--size", str(options.get("size", 16))])
    args.extend(["--bpp", str(options.get("bpp", 4))])
    output_format = options.get("format", "lvgl")
    if output_format not in ("lvgl", "bin", "dump"):
        raise ValueError(f"Unsupported output format: {output_format}")
    args.extend(["--format", output_format])
    # args.extend(["--align", str(options.get("align", 1))])

    output = options.get("output", "").strip()
    if output:
        args.extend(["--output", output])

    scalar_flags = [
        ("font_name", "--lv-font-name"),
        ("lv_include", "--lv-include"),
        ("fallback", "--lv-fallback"),
    ]
    for key, flag in scalar_flags:
        value = options.get(key, "").strip()
        if value:
            args.extend([flag, value])

    symbols = options.get("symbols", "")
    if symbols:
        args.extend(["--symbols", symbols])

    flag_options = [
        ("no_compress", "--no-compress"),
        ("no_prefilter", "--no-prefilter"),
        ("no_kerning", "--no-kerning"),
        ("fast_kern", "--force-fast-kern-format"),
        ("autohint_off", "--autohint-off"),
        ("autohint_strong", "--autohint-strong"),
        ("lcd", "--lcd"),
        ("lcd_v", "--lcd-v"),
        ("color_info", "--use-color-info"),
        ("full_info", "--full-info"),
    ]
    for key, flag in flag_options:
        if options.get(key):
            args.append(flag)

    if options.get("relative_path"):
        args.extend(["--relative-project-path", str(project_root())])

    return args


def describe_command(node, script, args):
    # Display a Windows-friendly command line for copy/paste and audit.
    def quote(value):
        value = str(value)
        if not value or any(ch in value for ch in ' \t"'):
            return '"' + value.replace('"', '\\"') + '"'
        return value
    return " ".join(quote(x) for x in [node, script] + list(args))
