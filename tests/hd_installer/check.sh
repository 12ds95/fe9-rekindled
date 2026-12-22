#!/bin/sh
# Same synthetic pixels in both installers, independent of device UI and image codecs.
set -eu
test -s "$1"
case "$1" in /*) ;; *) set -- "$PWD/$1";; esac
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if test -d ../../android; then
    android=../../android
    windows=../../windows
else
    android=../../tools/android_helper
    windows=../../tools/windows_helper
fi
javac --release 8 -encoding UTF-8 -d "$tmp" "$android/Hd.java" Probe.java
java -cp "$tmp" org.fe9rekindled.installer.Probe "$1" >"$tmp/java"
cp Probe.cs "$windows/Hd.cs" "$tmp/"
cat >"$tmp/Probe.csproj" <<'PROJECT'
<Project Sdk="Microsoft.NET.Sdk">
<PropertyGroup><TargetFramework>net10.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup>
</Project>
PROJECT
dotnet build "$tmp/Probe.csproj" -c Release -p:NuGetAudit=false
dotnet "$tmp/bin/Release/net10.0/Probe.dll" "$1" >"$tmp/windows"
diff -u "$tmp/java" "$tmp/windows"
cat "$tmp/java"
diff -u expected.txt "$tmp/java"
