# No "# syntax" directive here: the dockerfile frontend image has no
# windows variant, so on a Windows-only daemon BuildKit cannot resolve it
# (https://github.com/moby/buildkit/issues/5173). The built-in frontend
# covers everything this test uses.
FROM base AS intermediate
RUN mkdir C:\stuff && fsutil file createnew C:\stuff\bigfile.txt 22548578304

FROM base
COPY --from=intermediate C:\stuff C:\stuff
