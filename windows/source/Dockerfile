# syntax=docker/dockerfile:1

FROM vs

COPY --from=source-prep C:\\UnrealEngine C:\\UnrealEngine

WORKDIR C:\\UnrealEngine

COPY --from=shared patch-setup-win.py C:\\patch-setup-win.py
RUN python C:/patch-setup-win.py Setup.bat

ARG setup_args=""
RUN --mount=type=cache,sharing=locked,target=C:/UnrealEngine/.git/ue-gitdeps Setup.bat %setup_args%
