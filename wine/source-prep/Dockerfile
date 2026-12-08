# syntax=docker/dockerfile:1

FROM base

ARG repository
ADD --chown=ue:ue --keep-git-dir=true $repository $WINEPREFIX/drive_c/UnrealEngine
