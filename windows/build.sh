#!/bin/sh
# Run the shared implementation under the host runtime, then publish the Windows GUI.
set -eu
: "${WORK:?directory containing full.ini, plus.ini, ops/}" "${ROM:?V1.2 GCZ}"
cd "$(dirname "$0")"
dotnet build Check.csproj --artifacts-path "$WORK/obj" -p:Recipes="$WORK/ops" -c Release
dotnet "$WORK/obj/bin/Check/release/Check.dll" "$ROM" "$WORK/plus.ini" "$WORK/full.ini"
dotnet publish Installer.csproj --artifacts-path "$WORK/obj" -p:Recipes="$WORK/ops" -c Release -o "$WORK/windows"
