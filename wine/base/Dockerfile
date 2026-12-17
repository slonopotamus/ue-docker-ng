# syntax=docker/dockerfile:1

FROM base

# Disable interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Install Wine from the WineHQ apt repository
# Note: the archive key is de-armed, since recent apt ignores ASCII-armored keyring files
RUN rm -f /etc/apt/apt.conf.d/docker-clean; echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked --mount=type=cache,target=/var/lib/apt,sharing=locked \
	apt-get update && apt-get install -y curl gnupg && \
	mkdir -pm755 /etc/apt/keyrings && \
	curl -fsSL https://dl.winehq.org/wine-builds/winehq.key | gpg --dearmor -o /etc/apt/keyrings/winehq-archive.key && \
	curl -fsSL -o /etc/apt/sources.list.d/winehq-resolute.sources https://dl.winehq.org/wine-builds/ubuntu/dists/resolute/winehq-resolute.sources && \
	apt-get update && \
	apt-get install -y wine-devel=11.21~resolute-1 && \
	apt-mark hold wine-devel

# The Ubuntu `winetricks` package depends on the Ubuntu `wine` package, which would pull the
# Ubuntu Wine alongside the pinned WineHQ one, so fetch the upstream script directly instead
ADD --chmod=0755 'https://raw.githubusercontent.com/Winetricks/winetricks/20260125/src/winetricks' /usr/local/bin/winetricks

# The 11.x packages install everything under /opt/wine-devel, so expose the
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

# Create the non-root `ue` user with no password and allow it to run commands using sudo
# (same user as in linux/base/Dockerfile; uid/gid 1000 is already taken by the `ubuntu`
# user that ships with the official Ubuntu base image, so use 1001)
RUN useradd --create-home --home /home/ue --shell /bin/bash --uid 1001 ue && \
  passwd -d ue && \
  usermod -a -G audio,video,sudo ue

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
