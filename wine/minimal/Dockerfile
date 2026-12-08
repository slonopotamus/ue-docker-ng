# syntax=docker/dockerfile:1

FROM autosdk

COPY --from=builder --chown=ue:ue $WINEPREFIX/drive_c/UnrealEngine/LocalBuilds/Engine/Windows $WINEPREFIX/drive_c/UnrealEngine
WORKDIR $WINEPREFIX/drive_c/UnrealEngine
RUN ue_version="$(cat Engine/Build/InstalledBuild.txt)" && \
    wine reg add "HKCU\\SOFTWARE\\Epic Games\\Unreal Engine\\Builds" /v "$ue_version" /t REG_SZ /d "C:\\UnrealEngine" && \
    wineserver --wait
