# syntax=docker/dockerfile:1

FROM base AS autosdk-prep

ADD "https://github.com/mstorsjo/msvc-wine.git" /tmp/msvc-wine
COPY --from=shared vs.py /tmp/
COPY install-autosdk.py /tmp/
COPY --from=source-prep $WINEPREFIX/drive_c/UnrealEngine/Engine/Config/Windows/Windows_SDK.json /tmp/Windows_SDK.json
RUN --mount=type=cache,sharing=locked,target=/tmp/msvc-wine-cache,uid=1001,gid=1001 \
  python3 /tmp/install-autosdk.py /tmp/Windows_SDK.json

FROM base
COPY --from=autosdk-prep --chown=ue:ue /tmp/AutoSDK ${WINEPREFIX}/drive_c/AutoSDK

# Set the environment variable to configure Unreal Engine to use our AutoSDK files
ENV UE_SDKS_ROOT=C:/AutoSDK
