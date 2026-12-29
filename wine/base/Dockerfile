# syntax=docker/dockerfile:1

# Build our wine-devel from WineHQ's source package with the local patches applied.
#
# This is a separate stage so that the build tools never land in the base image:
# the base only mounts the finished .deb files.
FROM base AS wine-patched

# The Wine version this image ships
ARG wine_version=12.0~rc3~resolute-1

ENV DEBIAN_FRONTEND=noninteractive

# Wine's C++ modules need a PE C++ compiler, and nothing else in this build
# supplies one: gcc-mingw-w64 is C-only, and WineHQ's wine source package -- the
# one apt-get source below pulls -- declares no mingw or g++ build dependency at
# all, so `apt-get build-dep` does not supply one either. Without it, configure
# leaves CXX_PE_ARCHS at its `none` default and silently skips dlls/icu and
# dlls/dmsynth, the only two modules gated on it.
#
# That is not merely two missing modules: icuuc.dll and icuin.dll are spec-only
# DLLs whose entire content is forwards to icu.dll, so with icu.dll unbuilt none
# of them resolve. Unreal's Setup.bat exits 3 on an unresolved
# u_charsToUChars. Debian sid declares g++-mingw-w64-i686/-x86-64 for this wine
# version; Ubuntu's own wine is 10.0~repack, which predates dlls/icu entirely.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked --mount=type=cache,target=/var/lib/apt,sharing=locked \
	apt-get update && apt-get install -y --no-install-recommends \
		curl gnupg devscripts build-essential fakeroot debhelper \
		gcc-mingw-w64-i686 gcc-mingw-w64-x86-64 \
		g++-mingw-w64-i686 g++-mingw-w64-x86-64 && \
	mkdir -pm755 /etc/apt/keyrings && \
	curl -fsSL https://dl.winehq.org/wine-builds/winehq.key | gpg --dearmor -o /etc/apt/keyrings/winehq-archive.key && \
	curl -fsSL -o /etc/apt/sources.list.d/winehq-resolute.sources https://dl.winehq.org/wine-builds/ubuntu/dists/resolute/winehq-resolute.sources && \
	sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/winehq-resolute.sources && \
	apt-get update && \
	apt-get build-dep -y wine=${wine_version} && \
	cd /tmp && apt-get source wine=${wine_version}

# apt-get source extracts a single tree into /tmp; glob it rather than recomputing
# its name from $wine_version, whose spelling differs from the directory's.
COPY patches/ /patches/
RUN cd /tmp/wine-*/ && \
	for p in /patches/*.patch; do patch -p1 < "$p"; done && \
	dpkg-buildpackage -us -uc -b -j"$(nproc)"

FROM base

# Disable interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Installing the .deb by path lets apt resolve its runtime dependencies from the
# Ubuntu archive, so wine's own dependencies need no separate list. The wildcard
# matches the single package built above: the other packages from the same source
# tree are named wine-devel-dbg_ and wine-devel-amd64_, which the hyphen right
# after wine-devel keeps out of the pattern.
#
# curl is still needed here at runtime, not just to add the archive key: the
# winetricks step below shells out to it to download the .NET installer, and
# fails with "Please install wget or aria2c (or, if those aren't available, curl)"
# if it is missing.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked --mount=type=cache,target=/var/lib/apt,sharing=locked \
	--mount=from=wine-patched,source=/tmp,target=/wine-debs,ro \
	apt-get update && \
	apt-get install -y curl && \
	apt-get install -y /wine-debs/wine-devel_*.deb && \
	apt-mark hold wine-devel

# Fetch the upstream winetricks script directly: the Ubuntu `winetricks` package
# depends on the Ubuntu `wine` package, which we do not want pulled in.
ADD --chmod=0755 'https://raw.githubusercontent.com/Winetricks/winetricks/20260125/src/winetricks' /usr/local/bin/winetricks

# The WineHQ packages install everything under /opt/wine-devel, so expose the
# binaries on the PATH (`wine` is the 64-bit launcher)
ENV PATH=/opt/wine-devel/bin:$PATH

# Install the runtime dependencies that are not pulled in by the `wine-devel`
# package itself:
# - `gstreamer1.0-plugins-base` provides the actual plugins (the `wine-devel`
#   package only pulls in the GStreamer libraries)
# - `libvulkan1` provides the Vulkan loader/ICD needed by the engine
# - `git`, `git-lfs`, `msitools`, `python3`, `sudo`, `unzip`, `tzdata` and
#   `xvfb` are used by the build pipeline and by Windows apps running under Wine
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked --mount=type=cache,target=/var/lib/apt,sharing=locked \
	apt-get update && apt-get install -y \
		ca-certificates \
		git \
		git-lfs \
		gstreamer1.0-plugins-base \
		libgnutls-openssl27t64 \
		libvulkan1 \
		msitools \
		python3 \
		sudo \
		tzdata \
		unzip \
		winbind \
		xvfb

# Configure the container's locale settings
# (Note: without this, the locale will default to ANSI_X3.4-1968 / US-ASCII, which interferes with Wine's Unicode character handling)
ENV LANG=en_US.UTF-8
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked --mount=type=cache,target=/var/lib/apt,sharing=locked \
	apt-get update && apt-get install -y locales && \
	sed -i -e 's/# en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen && \
	locale-gen && \
	update-locale LANG="${LANG}"

# Create the non-root `ue` user with no password and allow it to run commands using sudo.
RUN useradd --create-home --home /home/ue --shell /bin/bash --uid 1001 ue && \
  passwd -d ue && \
  usermod -a -G audio,video,sudo ue && \
  echo 'ue ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/ue && \
  chmod 0440 /etc/sudoers.d/ue

# Add the Microsoft root certificate trust lists for code signing and timestamping used by .NET
# for NuGet signing and validation
# (Without these, NuGet cannot verify the signatures of the engine's packages and the build fails
# with NU3018/NU3028/NU3037 "certificate is not trusted by the trust provider")
ADD 'https://raw.githubusercontent.com/dotnet/sdk/bdbc1e8e8db13bcba0b3f9e9e26573c2a4b0f5bd/src/Layout/redist/trustedroots/codesignctl.pem' /usr/local/share/ca-certificates/codesignctl.crt
ADD 'https://raw.githubusercontent.com/dotnet/sdk/bdbc1e8e8db13bcba0b3f9e9e26573c2a4b0f5bd/src/Layout/redist/trustedroots/timestampctl.pem' /usr/local/share/ca-certificates/timestampctl.crt
RUN update-ca-certificates

# Create a new 64-bit Wine prefix for our non-root user
ENV WINEARCH=win64
ENV WINEPREFIX=/home/ue/.local/share/wineprefixes/prefix
USER ue
RUN mkdir -p "$WINEPREFIX"
RUN wineboot && wineserver --wait

# Enable Git Large File Storage (LFS) support
RUN git lfs install

# Install the .NET Framework 4.8 runtime that the engine's tools (UnrealBuildTool, .NET SDK
# projects in the engine source) expect in the Wine prefix
RUN --mount=type=cache,sharing=locked,target=/home/ue/.cache/winetricks,uid=1001,gid=1001 \
	winetricks --force -q dotnet48 && \
	wineserver --wait

# Report Windows 11 to applications. This must come *after* winetricks: the
# dotnet48 install switches the emulated version to winxp64, then win10, then
# win7, and leaves it at win7 -- which makes every later step see Windows 7
# (6.1), so MSI launch conditions gating on VersionNT64 >= 603 fail with 1603.
RUN winecfg /v win11 && wineserver --wait

# Prevent Wine from attempting to display a dialog box in the event of a crash
# (Without this, execution may hang when running with Xvfb in a headless environment)
RUN wine reg add "HKCU\\Software\\Wine\\WineDbg" /f /v ShowCrashDialog /t REG_DWORD /d 0 && wineserver --wait

# Disable the Wine debugger
# Setting this option to "false" will prevent the debugger from starting
# https://gitlab.winehq.org/wine/wine/-/wikis/Useful-Registry-Keys
RUN wine reg add "HKLM\\Software\\Microsoft\\Windows NT\\CurrentVersion\\AeDebug" /f /v Debugger /t REG_SZ /d "false" && wineserver --wait

# Set the Visual Studio telemetry opt-out value for 64-bit applications
RUN wine reg add "HKLM\\SOFTWARE\\Microsoft\\VSCommon\\17.0\\SQM" /f /v OptIn /t REG_DWORD /d 0 && wineserver --wait

# Set the Visual Studio telemetry opt-out value for 32-bit applications
RUN wine reg add "HKLM\\SOFTWARE\\Wow6432Node\\Microsoft\\VSCommon\\17.0\\SQM" /f /v OptIn /t REG_DWORD /d 0 && wineserver --wait

ENV WINEDEBUG=fixme-all,err+all
