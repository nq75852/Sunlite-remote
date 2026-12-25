#!/usr/bin/env python3
"""
Customize an upstream RustDesk source tree into SunLite (轻葵).

Applies:
1. Brand name & Windows executable metadata (APP_NAME, Runner.rc)
2. Android app label, strings, applicationId, and mipmap launcher icons
3. Custom SunLite icons (app icon, tray icon, Flutter UI icon, MSI icon)
4. Minimalist UI trimming via RustDesk's native BUILTIN_SETTINGS
5. Optional hardcoded self-hosted ID/Relay server & Ed25519 public key
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path


def rust_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def format_rust_hashmap_init(entries: list[tuple[str, str]]) -> str:
    if not entries:
        return "Default::default()"
    pairs = ", ".join(
        f'("{rust_escape(k)}".to_owned(), "{rust_escape(v)}".to_owned())'
        for k, v in entries
    )
    return f"RwLock::new(HashMap::from([{pairs}]))"


def replace_exact(content: str, old: str, new: str, label: str) -> str:
    if old not in content:
        raise RuntimeError(f"Expected pattern not found for [{label}]: {old!r}")
    return content.replace(old, new, 1)


def patch_config_rs(
    config_rs: Path,
    app_name: str,
    id_server: str,
    relay_server: str,
    pub_key: str,
    minimal_ui: bool,
    lock_server_settings: bool,
) -> None:
    text = config_rs.read_text(encoding="utf-8")

    # 1. Brand name -> automatically sets is_custom_client() = true,
    #    disables upstream rustdesk.com update checks, and isolates app config dirs.
    text = replace_exact(
        text,
        'pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
        f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{rust_escape(app_name)}".to_owned());',
        "APP_NAME",
    )

    # 2. Optional self-hosted server & public key
    if id_server:
        text = replace_exact(
            text,
            'pub static ref PROD_RENDEZVOUS_SERVER: RwLock<String> = RwLock::new("".to_owned());',
            f'pub static ref PROD_RENDEZVOUS_SERVER: RwLock<String> = RwLock::new("{rust_escape(id_server)}".to_owned());',
            "PROD_RENDEZVOUS_SERVER",
        )
        text = re.sub(
            r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^\]]*\];',
            f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{rust_escape(id_server)}"];',
            text,
            count=1,
        )

    if pub_key:
        m = re.search(r'pub const RS_PUB_KEY: &str = "[^"]*";', text)
        if not m:
            raise RuntimeError("Expected RS_PUB_KEY constant not found in config.rs")
        text = re.sub(
            r'pub const RS_PUB_KEY: &str = "[^"]*";',
            f'pub const RS_PUB_KEY: &str = "{rust_escape(pub_key)}";',
            text,
            count=1,
        )

    # 3. Minimalist UI flags via native BUILTIN_SETTINGS
    builtin_entries: list[tuple[str, str]] = [
        ("hide-powered-by-me", "Y"),
        ("hide-help-cards", "Y"),
    ]
    if minimal_ui:
        builtin_entries.extend(
            [
                ("hide-remote-printer-settings", "Y"),
                ("hide-view-camera-menu", "Y"),
                ("hide-terminal-menu", "Y"),
                ("hide-tcp-tunneling-menu", "Y"),
                ("hide-toolbar-view-camera", "Y"),
                ("hide-toolbar-terminal", "Y"),
                ("hide-toolbar-tcp-tunneling", "Y"),
                ("hide-toolbar-voice-call", "Y"),
                ("hide-recording-button", "Y"),
            ]
        )

    if lock_server_settings and id_server:
        builtin_entries.append(("hide-server-settings", "Y"))

    text = replace_exact(
        text,
        "pub static ref BUILTIN_SETTINGS: RwLock<HashMap<String, String>> = Default::default();",
        f"pub static ref BUILTIN_SETTINGS: RwLock<HashMap<String, String>> = {format_rust_hashmap_init(builtin_entries)};",
        "BUILTIN_SETTINGS",
    )

    # 4. Default / Overwrite network settings (LAN discovery enabled by default)
    default_entries: list[tuple[str, str]] = [
        ("enable-lan-discovery", "Y"),
    ]
    overwrite_entries: list[tuple[str, str]] = []

    if id_server:
        target = overwrite_entries if lock_server_settings else default_entries
        target.append(("custom-rendezvous-server", id_server))
    if relay_server:
        target = overwrite_entries if lock_server_settings else default_entries
        target.append(("relay-server", relay_server))
    if pub_key:
        target = overwrite_entries if lock_server_settings else default_entries
        target.append(("key", pub_key))

    text = replace_exact(
        text,
        "pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = Default::default();",
        f"pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = {format_rust_hashmap_init(default_entries)};",
        "DEFAULT_SETTINGS",
    )

    if overwrite_entries:
        text = replace_exact(
            text,
            "pub static ref OVERWRITE_SETTINGS: RwLock<HashMap<String, String>> = Default::default();",
            f"pub static ref OVERWRITE_SETTINGS: RwLock<HashMap<String, String>> = {format_rust_hashmap_init(overwrite_entries)};",
            "OVERWRITE_SETTINGS",
        )

    config_rs.write_text(text, encoding="utf-8")
    print(f"[OK] Patched {config_rs}")


def patch_runner_rc(runner_rc: Path, app_name: str, company_name: str) -> None:
    if not runner_rc.exists():
        print(f"[SKIP] Runner.rc not found: {runner_rc}")
        return
    text = runner_rc.read_text(encoding="utf-8")
    replacements = [
        ('"CompanyName", "Purslane Tech Pte. Ltd."', f'"CompanyName", "{company_name}"'),
        ('"FileDescription", "RustDesk Remote Desktop"', f'"FileDescription", "{app_name} Remote Desktop"'),
        ('"InternalName", "rustdesk"', f'"InternalName", "{app_name}"'),
        (
            '"LegalCopyright", "Copyright © 2026 Purslane Tech Pte. Ltd. All rights reserved."',
            f'"LegalCopyright", "Copyright © 2026 {company_name} (Based on RustDesk, AGPL-3.0)"',
        ),
        ('"OriginalFilename", "rustdesk.exe"', f'"OriginalFilename", "{app_name}.exe"'),
        ('"ProductName", "RustDesk"', f'"ProductName", "{app_name}"'),
    ]
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new, 1)
        else:
            print(f"[WARN] Optional Runner.rc pattern not matched: {old}")
    runner_rc.write_text(text, encoding="utf-8")
    print(f"[OK] Patched {runner_rc}")


def patch_android(rustdesk_dir: Path, assets_dir: Path, app_name: str) -> None:
    android_app = rustdesk_dir / "flutter" / "android" / "app"
    if not android_app.exists():
        print(f"[SKIP] Android project dir not found: {android_app}")
        return

    # 1. AndroidManifest.xml labels (keep package/namespace as com.carriez.flutter_hbb for JNI compatibility)
    manifest = android_app / "src" / "main" / "AndroidManifest.xml"
    if manifest.exists():
        text = manifest.read_text(encoding="utf-8")
        text = text.replace('android:label="RustDesk Input"', f'android:label="{app_name} Input"')
        text = text.replace('android:label="RustDesk"', f'android:label="{app_name}"')
        manifest.write_text(text, encoding="utf-8")
        print(f"[OK] Patched {manifest}")

    # 2. strings.xml
    strings_xml = android_app / "src" / "main" / "res" / "values" / "strings.xml"
    if strings_xml.exists():
        text = strings_xml.read_text(encoding="utf-8")
        text = text.replace("RustDesk", app_name)
        strings_xml.write_text(text, encoding="utf-8")
        print(f"[OK] Patched {strings_xml}")

    # 3. applicationId in build.gradle (allows installing alongside official RustDesk)
    #    Keep `namespace "com.carriez.flutter_hbb"` unchanged!
    build_gradle = android_app / "build.gradle"
    if build_gradle.exists():
        slug = re.sub(r"[^a-z0-9]", "", app_name.lower()) or "sunlite"
        app_id = f"com.{slug}.remote"
        text = build_gradle.read_text(encoding="utf-8")
        old_id = 'applicationId "com.carriez.flutter_hbb"'
        if old_id in text:
            text = text.replace(old_id, f'applicationId "{app_id}"', 1)
            build_gradle.write_text(text, encoding="utf-8")
            print(f"[OK] Patched Android applicationId -> {app_id}")
        else:
            print(f"[WARN] applicationId pattern not matched in {build_gradle}")

    # 4. Android launcher icons from assets/icon.png (requires Pillow)
    icon_src = assets_dir / "icon.png"
    res_dir = android_app / "src" / "main" / "res"
    if icon_src.exists() and res_dir.exists():
        try:
            from PIL import Image
        except ImportError:
            print("[WARN] Pillow not installed; skipping Android mipmap icon generation.")
            return

        src_img = Image.open(icon_src).convert("RGBA")
        # Standard legacy launcher icon sizes
        legacy_sizes = {
            "mipmap-mdpi": 48,
            "mipmap-hdpi": 72,
            "mipmap-xhdpi": 96,
            "mipmap-xxhdpi": 144,
            "mipmap-xxxhdpi": 192,
        }
        # Adaptive icon foreground canvas sizes (108dp)
        fg_sizes = {
            "mipmap-mdpi": 108,
            "mipmap-hdpi": 162,
            "mipmap-xhdpi": 216,
            "mipmap-xxhdpi": 324,
            "mipmap-xxxhdpi": 432,
        }
        updated = 0
        for folder, sz in legacy_sizes.items():
            d = res_dir / folder
            if not d.exists():
                continue
            resized = src_img.resize((sz, sz), Image.Resampling.LANCZOS)
            for name in ("ic_launcher.png", "ic_launcher_round.png"):
                target = d / name
                if target.exists():
                    resized.save(target)
                    updated += 1
            fg_sz = fg_sizes[folder]
            fg_target = d / "ic_launcher_foreground.png"
            if fg_target.exists():
                canvas = Image.new("RGBA", (fg_sz, fg_sz), (0, 0, 0, 0))
                inner = int(round(fg_sz * 0.72))
                fg_icon = src_img.resize((inner, inner), Image.Resampling.LANCZOS)
                offset = (fg_sz - inner) // 2
                canvas.paste(fg_icon, (offset, offset), fg_icon)
                canvas.save(fg_target)
                updated += 1
        print(f"[OK] Updated {updated} Android mipmap icon files")


def copy_icons(rustdesk_dir: Path, assets_dir: Path) -> None:
    icon_map = {
        "icon.ico": [
            "res/icon.ico",
            "flutter/windows/runner/resources/app_icon.ico",
        ],
        "tray-icon.ico": ["res/tray-icon.ico"],
        "icon.png": ["res/icon.png"],
        "32x32.png": ["res/32x32.png"],
        "64x64.png": ["res/64x64.png"],
        "128x128.png": ["res/128x128.png"],
        "128x128@2x.png": ["res/128x128@2x.png"],
        "icon.svg": ["flutter/assets/icon.svg"],
        "logo.svg": ["res/logo.svg"],
        "logo-header.svg": ["res/logo-header.svg"],
    }
    copied = 0
    for src_name, targets in icon_map.items():
        src = assets_dir / src_name
        if not src.exists():
            raise FileNotFoundError(f"Missing brand asset: {src}")
        for rel_dst in targets:
            dst = rustdesk_dir / rel_dst
            if dst.parent.exists():
                shutil.copy2(src, dst)
                copied += 1
    print(f"[OK] Copied {copied} brand icon/logo files into {rustdesk_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Customize RustDesk source tree for SunLite.")
    parser.add_argument("--rustdesk-dir", required=True, help="Path to checked-out rustdesk repository")
    parser.add_argument("--overlay-dir", required=True, help="Path to sunlite-remote overlay repository")
    parser.add_argument("--app-name", default="SunLite", help="Application brand name (ASCII letters/digits)")
    parser.add_argument("--company-name", default="SunLite Team", help="Publisher/company name for Windows metadata")
    parser.add_argument("--id-server", default="", help="Optional self-hosted hbbs ID server host or host:port")
    parser.add_argument("--relay-server", default="", help="Optional self-hosted hbbr relay server host or host:port")
    parser.add_argument("--pub-key", default="", help="Optional base64 Ed25519 public key from hbbs id_ed25519.pub")
    parser.add_argument(
        "--minimal-ui",
        default="true",
        help="Hide non-essential menus/buttons (printer, camera, terminal, tunnel, voice, record) [true/false]",
    )
    parser.add_argument(
        "--lock-server-settings",
        default="false",
        help="Lock and hide network server settings when id-server is provided [true/false]",
    )
    args = parser.parse_args()

    app_name = args.app_name.strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,31}", app_name):
        raise ValueError(
            f"Invalid --app-name {app_name!r}: must start with an ASCII letter and contain only A-Z, a-z, 0-9, _ or -"
        )

    id_server = args.id_server.strip()
    relay_server = args.relay_server.strip()
    pub_key = args.pub_key.strip()
    minimal_ui = args.minimal_ui.strip().lower() in ("1", "true", "yes", "y")
    lock_server = args.lock_server_settings.strip().lower() in ("1", "true", "yes", "y")

    rustdesk_dir = Path(args.rustdesk_dir).resolve()
    overlay_dir = Path(args.overlay_dir).resolve()

    print("=== SunLite Customization Summary ===")
    print(f"  App Name             : {app_name}")
    print(f"  Company Name         : {args.company_name}")
    print(f"  ID Server            : {id_server or '(default / configurable in UI)'}")
    print(f"  Relay Server         : {relay_server or '(same as ID server / default)'}")
    print(f"  Public Key           : {'(configured)' if pub_key else '(default)'}")
    print(f"  Minimalist UI        : {minimal_ui}")
    print(f"  Lock Server Settings : {lock_server and bool(id_server)}")

    config_rs = rustdesk_dir / "libs" / "hbb_common" / "src" / "config.rs"
    runner_rc = rustdesk_dir / "flutter" / "windows" / "runner" / "Runner.rc"

    patch_config_rs(
        config_rs=config_rs,
        app_name=app_name,
        id_server=id_server,
        relay_server=relay_server,
        pub_key=pub_key,
        minimal_ui=minimal_ui,
        lock_server_settings=lock_server,
    )
    patch_runner_rc(
        runner_rc=runner_rc,
        app_name=app_name,
        company_name=args.company_name.strip() or f"{app_name} Team",
    )
    copy_icons(rustdesk_dir=rustdesk_dir, assets_dir=overlay_dir / "assets")
    patch_android(rustdesk_dir=rustdesk_dir, assets_dir=overlay_dir / "assets", app_name=app_name)
    print("[DONE] SunLite customization applied successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
