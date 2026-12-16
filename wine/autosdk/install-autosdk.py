#!/usr/bin/env python3
"""Download the Windows compiler toolchain with msvc-wine and assemble it into the AutoSDK directory
structure that Unreal Engine expects.

Adapted from the WineResources project by Epic Games (MIT licensed):
https://github.com/EpicGames/WineResources/blob/main/examples/quickstart/autosdk/context/Dockerfile

Run by `wine/autosdk/Dockerfile` from a single `RUN` step, with the packages that msvc-wine downloads
kept in a BuildKit cache mount.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from vs import VisualStudio

# Components/workloads that are not required when assembling the AutoSDK directory structure
# (e.g. IDE workloads)
ignored = ["Component.Unreal", "Microsoft.VisualStudio.Workload"]

# The directories that the toolchain is downloaded into and assembled in
# (Note: the download cache lives outside of the msvc-wine checkout, so that the checkout stays clean
# and the cache can be mounted by the Dockerfile)
msvc_wine_dir = Path("/tmp/msvc-wine")
downloaded_dir = Path("/tmp/downloaded")
cache_dir = Path("/tmp/msvc-wine-cache")
autosdk_dir = Path("/tmp/AutoSDK/HostWin64/Win64")
work_dir = Path("/tmp/work")


def run(*argv, cwd: Path | None = None) -> None:
    """Run a command, inheriting the standard streams, and fail if it does not succeed."""
    print(f"+ {' '.join(str(argument) for argument in argv)}", flush=True)
    subprocess.run([str(argument) for argument in argv], check=True, cwd=cwd)


def main() -> None:
    windows_sdk_json = Path(sys.argv[1])
    vs = VisualStudio.from_windows_sdk_file(windows_sdk_json)

    # Filter out any components/workloads that we know are not required (e.g. IDE workloads)
    components = [
        component
        for component in vs.components
        if len([phrase for phrase in ignored if phrase in component]) == 0
    ]
    if len(components) == 0:
        sys.exit("no suggested components found in Windows_SDK.json")

    # Although the suggested components may list a .NET Framework targeting pack, we actually need the SDK
    is_targeting_pack = lambda c: c.startswith(
        "Microsoft.Net.Component"
    ) and c.endswith("TargetingPack")
    components = [
        (
            component.replace("TargetingPack", "SDK")
            if is_targeting_pack(component)
            else component
        )
        for component in components
    ]

    # Install the requested Visual Studio components and workloads
    # (Note: `vsdownload.py` downloads the packages into the cache directory, which is a cache mount, and
    # unpacks them into the download directory, which is not, so that the msvc-wine checkout stays clean)
    run(
        "python3",
        "vsdownload.py",
        "--accept-license",
        "--skip-patch",
        "--cache",
        cache_dir,
        "--dest",
        downloaded_dir,
        "--major",
        vs.major,
        *components,
        cwd=msvc_wine_dir,
    )

    # Create the AutoSDK directory structure
    (autosdk_dir / "DIA SDK").mkdir(parents=True, exist_ok=True)
    (autosdk_dir / "LLVM").mkdir(parents=True, exist_ok=True)

    # Move the files for the DIA SDK, MSVC and the Windows SDK into the AutoSDK structure
    shutil.move(downloaded_dir / "DIA SDK", autosdk_dir / "DIA SDK" / vs.identifier)
    shutil.move(downloaded_dir / "VC" / "Tools" / "MSVC", autosdk_dir / vs.identifier)
    shutil.move(downloaded_dir / "Windows Kits", autosdk_dir / "Windows Kits")

    # Query the LLVM version and move the files for LLVM into the AutoSDK structure
    # (Note that we create a copy of the LLVM files before running clang, in case any first-run logic
    # modifies the on-disk files)
    llvm_arch = "ARM64" if os.environ.get("TARGETARCH") == "arm64" else "x64"
    llvm_copy_dir = work_dir / "llvm"
    shutil.copytree(downloaded_dir / "VC" / "Tools" / "Llvm" / llvm_arch, llvm_copy_dir)
    clang_cl = subprocess.run(
        ["wine", str(llvm_copy_dir / "bin" / "clang-cl.exe"), "--version"],
        check=True,
        capture_output=True,
        text=True,
    )
    llvm_version = re.search(r"clang version (\d+(?:\.\d+)+)", clang_cl.stdout).group(1)
    shutil.move(
        downloaded_dir / "VC" / "Tools" / "Llvm" / llvm_arch,
        autosdk_dir / "LLVM" / llvm_version,
    )

    # Extract the files for the .NET Framework SDK (if required) and move them into the AutoSDK structure
    if vs.dotnet_sdk:
        netfxsdk_directory = next(
            directory
            for directory in cache_dir.glob(f"Microsoft.Net.{vs.dotnet_sdk}.SDK-4.*")
            if directory.is_dir()
        )
        for installer in netfxsdk_directory.glob("sdk_tools*.msi"):
            run("msiextract", installer, cwd=netfxsdk_directory)
        shutil.move(
            netfxsdk_directory / "Program Files" / "Windows Kits" / "NETFXSDK",
            autosdk_dir / "Windows Kits" / "NETFXSDK",
        )

    # Extract the files for the Debugging Tools for Windows out of the Windows SDK installer
    # (Note: the installer is downloaded by `vsdownload.py` as part of the Windows SDK packages, so it is
    # looked up in the download cache rather than downloaded separately)
    winsdk_installer = next(
        file for file in cache_dir.rglob("winsdksetup.exe") if file.is_file()
    )
    # (Note: the layout directory has to live in `/tmp`, next to the bootstrapper, since that is where
    # the bootstrapper expects to be run from)
    shutil.copy(winsdk_installer, Path("/tmp") / winsdk_installer.name)
    run(
        "wine",
        winsdk_installer.name,
        "/layout",
        "./winsdk_extracted",
        "/quiet",
        "/ceip",
        "off",
        "/features",
        "OptionID.WindowsDesktopDebuggers",
        cwd="/tmp",
    )
    shutil.move(
        Path("/tmp") / "winsdk_extracted" / "Installers", work_dir / "DebugTools"
    )

    # Extract the files for the Debugging Tools for Windows and copy them into the AutoSDK structure
    # (Note that we copy here rather than move, so we can merge the directory trees)
    debug_tools_dir = work_dir / "DebugTools"
    run("msiextract", "X64 Debuggers And Tools-x64_en-us.msi", cwd=debug_tools_dir)
    for file in (debug_tools_dir / "Windows Kits").iterdir():
        if file.is_dir():
            shutil.copytree(
                file, autosdk_dir / "Windows Kits" / file.name, dirs_exist_ok=True
            )
        else:
            shutil.copy(file, autosdk_dir / "Windows Kits" / file.name)

    # Remove the unpacked packages, which are not part of the AutoSDK structure, so that only the
    # toolchain files end up in the image layer
    # (Note: the downloaded packages are kept in the cache mount, so they survive the build and are
    # reused by the next one)
    shutil.rmtree(work_dir, ignore_errors=True)
    shutil.rmtree(downloaded_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
