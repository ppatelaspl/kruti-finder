"""Check that a built Windows app can load on Windows 8.1 / Server 2012 R2.

    python packaging/windows/check_win81.py dist/KrutiFinder

Scans every .exe/.dll/.pyd for Windows DLLs and functions it needs at load time. A
program that statically imports something the OS lacks does not start at all ("entry
point not found", or Qt's "could not load the platform plugin"). No CI runner has
Windows 8.1, so this is our guard; the final check is a real 2012 R2 machine.

Fails on: DLLs that only exist on Windows 10+, functions added in Windows 10, and any
system DLL this script does not know (review it, then add it to the right list).
Needs: pip install pefile
"""
import sys
from pathlib import Path

import pefile

# System DLLs present on Windows 8.1 / Server 2012 R2.
KNOWN_81 = {
    "kernel32.dll", "user32.dll", "gdi32.dll", "advapi32.dll", "shell32.dll", "ole32.dll",
    "oleaut32.dll", "comdlg32.dll", "comctl32.dll", "ws2_32.dll", "winmm.dll", "version.dll",
    "mpr.dll", "userenv.dll", "netapi32.dll", "authz.dll", "imm32.dll", "setupapi.dll",
    "shlwapi.dll", "wtsapi32.dll", "dwmapi.dll", "uxtheme.dll", "d3d9.dll", "d3d11.dll",
    "dxgi.dll", "dwrite.dll", "d2d1.dll", "crypt32.dll", "bcrypt.dll", "ncrypt.dll",
    "secur32.dll", "iphlpapi.dll", "psapi.dll", "dbghelp.dll", "rpcrt4.dll", "msimg32.dll",
    "winspool.drv", "opengl32.dll", "glu32.dll", "msvcrt.dll", "ntdll.dll", "shcore.dll",
    "wintrust.dll", "propsys.dll", "oleacc.dll", "usp10.dll", "cfgmgr32.dll", "powrprof.dll",
    "normaliz.dll", "wldap32.dll", "dnsapi.dll", "winhttp.dll", "wininet.dll", "urlmon.dll",
    "hid.dll", "credui.dll", "avrt.dll", "d3dcompiler_47.dll", "msvfw32.dll",
    "avicap32.dll", "mswsock.dll", "kernelbase.dll", "cabinet.dll", "wsock32.dll",
    "dinput8.dll", "xinput1_4.dll", "uiautomationcore.dll", "comsvcs.dll", "msi.dll",
    "rasapi32.dll", "sspicli.dll", "srvcli.dll", "fltlib.dll", "winscard.dll", "pdh.dll",
    "wevtapi.dll", "mfplat.dll", "mf.dll", "mfreadwrite.dll", "evr.dll", "dhcpcsvc.dll",
    "imagehlp.dll", "mmdevapi.dll", "dxva2.dll", "dcomp.dll", "odbc32.dll",
    "api-ms-win-shcore-scaling-l1-1-1.dll",          # GetDpiForMonitor & co. (8.1)
}
# Microsoft C++ runtime: not part of Windows 8.1, so it must ship inside the app.
VC_RUNTIME = {"msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "vcruntime140.dll",
              "vcruntime140_1.dll", "concrt140.dll"}
# API sets that exist on Windows 8.1 (Windows 8 added most of these).
API_SETS_81 = {
    "api-ms-win-core-synch-l1-2-0.dll", "api-ms-win-core-path-l1-1-0.dll",
    "api-ms-win-core-winrt-l1-1-0.dll", "api-ms-win-core-winrt-string-l1-1-0.dll",
    "api-ms-win-core-winrt-error-l1-1-0.dll", "api-ms-win-core-handle-l1-1-0.dll",
    "api-ms-win-core-file-l1-2-0.dll", "api-ms-win-core-file-l2-1-0.dll",
    "api-ms-win-core-localization-l1-2-0.dll", "api-ms-win-core-processthreads-l1-1-1.dll",
    "api-ms-win-core-sysinfo-l1-2-0.dll", "api-ms-win-core-libraryloader-l1-1-0.dll",
}
# DLLs that only exist on Windows 10+.
WIN10_DLLS = {"d3d12.dll", "dxcore.dll", "api-ms-win-core-sysinfo-l1-2-3.dll",
              "api-ms-win-core-memory-l1-1-6.dll", "api-ms-win-core-memory-l1-1-7.dll"}
# Functions added in Windows 10 to DLLs that do exist on 8.1.
WIN10_FUNCS = {
    "GetDpiForWindow", "GetDpiForSystem", "SetProcessDpiAwarenessContext",
    "SetThreadDpiAwarenessContext", "GetThreadDpiAwarenessContext",
    "GetWindowDpiAwarenessContext", "AreDpiAwarenessContextsEqual",
    "IsValidDpiAwarenessContext", "GetAwarenessFromDpiAwarenessContext",
    "AdjustWindowRectExForDpi", "GetSystemMetricsForDpi", "SystemParametersInfoForDpi",
    "EnableNonClientDpiScaling", "GetDpiFromDpiAwarenessContext", "GetDpiForShellUIComponent",
    "SetThreadDescription", "GetThreadDescription", "GetSystemCpuSetInformation",
    "SetThreadSelectedCpuSets", "SetProcessDefaultCpuSets", "VirtualAlloc2",
    "MapViewOfFile3", "MapViewOfFileNuma2", "CreateFileMapping2", "UnmapViewOfFile2",
    "CompareObjectHandles", "IsWow64Process2", "GetMachineTypeAttributes",
    "GetFileInformationByName", "GetIntegratedDisplaySize", "SetProcessDpiAwarenessInternal",
    "GetProcessDpiAwarenessInternal", "LogicalToPhysicalPointForPerMonitorDPI",
    "PhysicalToLogicalPointForPerMonitorDPI",
}
UCRT_PREFIX = "api-ms-win-crt-"


def _win7_api_set(dll: str) -> bool:
    """api-ms-win-core-<x>-l1-1-0 sets are the Windows 7 baseline."""
    return dll.startswith("api-ms-win-core-") and dll.endswith("-l1-1-0.dll")


def scan(root: Path):
    files = [p for p in root.rglob("*") if p.suffix.lower() in {".exe", ".dll", ".pyd"}]
    bundled = {p.name.lower() for p in files}
    problems = []
    for f in files:
        try:
            pe = pefile.PE(str(f), fast_load=True)
            pe.parse_data_directories(directories=[
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        except pefile.PEFormatError:
            continue
        rel = f.relative_to(root)
        for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            dll = entry.dll.decode(errors="replace").lower()
            names = {i.name.decode(errors="replace") for i in entry.imports if i.name}
            if dll in bundled:
                continue
            if dll.startswith(UCRT_PREFIX) or dll == "ucrtbase.dll":
                problems.append(f"{rel}: {dll} is not bundled (Universal C Runtime; 2012 R2 "
                                "servers without update KB2999226 do not have it)")
            elif dll in VC_RUNTIME:
                problems.append(f"{rel}: {dll} is not bundled (Visual C++ runtime)")
            elif dll in WIN10_DLLS:
                problems.append(f"{rel}: needs {dll} (Windows 10+ only)")
            elif dll in KNOWN_81 or dll in API_SETS_81 or _win7_api_set(dll):
                bad = sorted(names & WIN10_FUNCS)
                if bad:
                    problems.append(f"{rel}: {dll} -> {', '.join(bad)} (Windows 10+ only)")
            else:
                problems.append(f"{rel}: unknown system DLL {dll} - check it exists on 8.1")
    problems = sorted(set(problems))
    return len(files), problems


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/KrutiFinder")
    n, problems = scan(root)
    for p in problems:
        print("PROBLEM:", p)
    print(f"Scanned {n} binaries in {root}: "
          f"{'OK for Windows 8.1 / Server 2012 R2' if not problems else f'{len(problems)} problem(s)'}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
