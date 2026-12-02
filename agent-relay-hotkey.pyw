#!/usr/bin/env python3
"""Windows global hotkey listener for Agent Relay."""
import argparse
import ctypes
from ctypes import wintypes
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
ERROR_ALREADY_EXISTS = 183

MODIFIERS = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "super": MOD_WIN,
}


def parse_hotkey(spec):
    parts = [part.strip().lower() for part in spec.split("+") if part.strip()]
    if len(parts) < 2:
        raise ValueError(f"无效快捷键格式：{spec}（示例：ctrl+alt+7）")
    mods = MOD_NOREPEAT
    for mod in parts[:-1]:
        if mod not in MODIFIERS:
            raise ValueError(f"不支持的修饰键：{mod}")
        mods |= MODIFIERS[mod]
    key = parts[-1]
    if len(key) == 1 and ("0" <= key <= "9" or "a" <= key <= "z"):
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError(f"不支持的按键：{key}（支持 0-9、a-z、f1-f24）")
    return mods, vk


def load_relay_module():
    script = Path(__file__).resolve().with_name("agent-relay")
    loader = SourceFileLoader("agent_relay_cli", str(script))
    spec = spec_from_loader(loader.name, loader, origin=str(script))
    module = module_from_spec(spec)
    module.__file__ = str(script)
    loader.exec_module(module)
    return module


def show_error(message):
    print(f"Agent Relay Hotkey: {message}", file=sys.stderr)
    if IS_WINDOWS:
        ctypes.windll.user32.MessageBoxW(None, message, "Agent Relay", 0x10)


def pythonw_executable():
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe" and (exe.parent / "pythonw.exe").is_file():
        return str(exe.parent / "pythonw.exe")
    return str(exe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Target project directory")
    parser.add_argument("--codex-hotkey", default="ctrl+alt+7",
                        help="Global hotkey for Codex -> Antigravity (default: ctrl+alt+7)")
    parser.add_argument("--antigravity-hotkey", default="ctrl+alt+8",
                        help="Global hotkey for Antigravity -> Codex (default: ctrl+alt+8)")
    args = parser.parse_args()

    if not IS_WINDOWS:
        show_error("agent-relay-hotkey.pyw 仅用于 Windows。")
        return 1

    if not args.project.is_dir():
        show_error("项目目录不存在。")
        return 1

    try:
        codex_mods, codex_vk = parse_hotkey(args.codex_hotkey)
        ag_mods, ag_vk = parse_hotkey(args.antigravity_hotkey)
    except ValueError as error:
        show_error(str(error))
        return 1

    relay = load_relay_module()
    project = relay.workspace(args.project.resolve())
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    mutex = kernel32.CreateMutexW(None, False, "Local\\AgentRelayHotkeyListener")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        show_error("Agent Relay 快捷键监听已经在后台运行。")
        return 1

    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.UnregisterHotKey.restype = wintypes.BOOL

    if not user32.RegisterHotKey(None, 1, codex_mods, codex_vk):
        show_error(f"无法注册快捷键 {args.codex_hotkey.upper()}，可能已被其他程序占用。")
        return 1
    if not user32.RegisterHotKey(None, 2, ag_mods, ag_vk):
        user32.UnregisterHotKey(None, 1)
        show_error(f"无法注册快捷键 {args.antigravity_hotkey.upper()}，可能已被其他程序占用。")
        return 1

    relay.notify(
        f"快捷键已启动：{args.codex_hotkey.upper()} (Codex→Antigravity)，"
        f"{args.antigravity_hotkey.upper()} (Antigravity→Codex)"
    )

    launcher = str(Path(__file__).resolve().with_name("agent-relay.pyw"))
    pythonw = pythonw_executable()
    active_proc = None
    msg = wintypes.MSG()
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                if active_proc is not None and active_proc.poll() is None:
                    active_proc.terminate()
                    try:
                        active_proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        active_proc.kill()
                source = "codex" if msg.wParam == 1 else "antigravity"
                active_proc = subprocess.Popen(
                    [pythonw, launcher, str(project), "--source", source, "--pick", "--notify"],
                    creationflags=create_no_window,
                )
    finally:
        user32.UnregisterHotKey(None, 1)
        user32.UnregisterHotKey(None, 2)
        if mutex:
            kernel32.CloseHandle(mutex)
    return 0


if __name__ == "__main__":
    sys.exit(main())
