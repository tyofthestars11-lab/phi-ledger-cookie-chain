#!/usr/bin/env bash
# Build and sign the Ultima Prima Atlas Sky R1 home app.
# Usage:
#   ./build_ultima.sh             # build APK only
#   ./build_ultima.sh --install   # build, install, and set as HOME
set -euo pipefail

APP="$(cd "$(dirname "$0")" && pwd)"
R1FLASH="$(cd "$APP/.." && pwd)"
ROOT="$(cd "$APP/../../.." && pwd)"
HTML="${ULTIMA_HTML:-$ROOT/ultima_prima_atlas_sky.html}"
TOOLCHAIN="${ULTIMA_TOOLCHAIN:-$HOME/.ultima-build-tools}"
OUT="$TOOLCHAIN/out"
OUT_APK="$R1FLASH/ultima_prima_atlas_sky.apk"

KEYSTORE="$APP/ultima.keystore"
KEY_ALIAS="ultima"
KS_PASS="ultima-phi-2026"
KEY_PASS="ultima-phi-2026"

JDK_URL="https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse"
BT_URL="https://dl.google.com/android/repository/build-tools_r33.0.2-windows.zip"
PLATFORM_URL="https://dl.google.com/android/repository/platform-33_r02.zip"

mkdir -p "$TOOLCHAIN"

if [ -z "$(find "$TOOLCHAIN/jdk" -name javac.exe 2>/dev/null | head -1)" ]; then
    echo "Downloading JDK..."
    curl -sSL --max-time 300 -o "$TOOLCHAIN/jdk.zip" "$JDK_URL"
    rm -rf "$TOOLCHAIN/jdk"
    mkdir -p "$TOOLCHAIN/jdk"
    unzip -q -o "$TOOLCHAIN/jdk.zip" -d "$TOOLCHAIN/jdk"
fi

if [ -z "$(find "$TOOLCHAIN/build-tools" -name aapt2.exe 2>/dev/null | head -1)" ]; then
    echo "Downloading Android build-tools..."
    curl -sSL --max-time 240 -o "$TOOLCHAIN/build-tools.zip" "$BT_URL"
    rm -rf "$TOOLCHAIN/build-tools"
    mkdir -p "$TOOLCHAIN/build-tools"
    unzip -q -o "$TOOLCHAIN/build-tools.zip" -d "$TOOLCHAIN/build-tools"
fi

if [ -z "$(find "$TOOLCHAIN/platform" -name android.jar 2>/dev/null | head -1)" ]; then
    echo "Downloading Android platform 33..."
    curl -sSL --max-time 240 -o "$TOOLCHAIN/platform.zip" "$PLATFORM_URL"
    rm -rf "$TOOLCHAIN/platform"
    mkdir -p "$TOOLCHAIN/platform"
    unzip -q -o "$TOOLCHAIN/platform.zip" -d "$TOOLCHAIN/platform"
fi

JAVAC="$(find "$TOOLCHAIN/jdk" -name javac.exe | head -1)"
JAVA_BIN="$(dirname "$JAVAC")"
JAVA="$JAVA_BIN/java.exe"
BT="$(dirname "$(find "$TOOLCHAIN/build-tools" -name aapt2.exe | head -1)")"
AAPT2="$BT/aapt2.exe"
ZIPALIGN="$BT/zipalign.exe"
D8_JAR="$BT/lib/d8.jar"
APKSIGNER_JAR="$BT/lib/apksigner.jar"
ANDROID_JAR="$(find "$TOOLCHAIN/platform" -name android.jar | head -1)"

if [ ! -f "$KEYSTORE" ]; then
    echo "Creating project signing key..."
    "$JAVA_BIN/keytool.exe" -genkeypair -keystore "$KEYSTORE" -alias "$KEY_ALIAS" \
        -storepass "$KS_PASS" -keypass "$KEY_PASS" -keyalg RSA -keysize 2048 \
        -validity 10000 -dname "CN=Ultima Prima Atlas Sky,O=Tyree,C=US" -noprompt
fi

mkdir -p "$APP/assets" "$OUT/classes" "$OUT/dex"
cp "$HTML" "$APP/assets/index.html"
if [ -f "$ROOT/phi4d.css" ]; then
    cp "$ROOT/phi4d.css" "$APP/assets/phi4d.css"
fi
if [ -f "$ROOT/skydive_nv.js" ]; then
    cp "$ROOT/skydive_nv.js" "$APP/assets/skydive_nv.js"
fi
if [ -f "$ROOT/phi_intent_gate.js" ]; then
    cp "$ROOT/phi_intent_gate.js" "$APP/assets/phi_intent_gate.js"
fi
if [ -f "$ROOT/phi_geometric_shell.js" ]; then
    cp "$ROOT/phi_geometric_shell.js" "$APP/assets/phi_geometric_shell.js"
fi
rm -rf "$OUT/classes" "$OUT/dex"
mkdir -p "$OUT/classes" "$OUT/dex"
cd "$OUT"

echo "Linking resources and assets..."
"$AAPT2" link -o base.apk -I "$ANDROID_JAR" \
    --manifest "$APP/AndroidManifest.xml" -A "$APP/assets" \
    --min-sdk-version 23 --target-sdk-version 33

echo "Compiling Java..."
"$JAVAC" -source 8 -target 8 -classpath "$ANDROID_JAR" -d classes "$APP/MainActivity.java"

echo "Dexing..."
"$JAVA" -cp "$D8_JAR" com.android.tools.r8.D8 --lib "$ANDROID_JAR" \
    --min-api 23 --output dex $(find classes -name '*.class' | tr '\n' ' ')

echo "Packaging..."
"$JAVA_BIN/jar.exe" ufM base.apk -C dex classes.dex
"$ZIPALIGN" -f 4 base.apk aligned.apk

echo "Signing with project key..."
"$JAVA" -jar "$APKSIGNER_JAR" sign --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
    --ks-pass "pass:$KS_PASS" --key-pass "pass:$KEY_PASS" \
    --out "$OUT_APK" aligned.apk
"$JAVA" -jar "$APKSIGNER_JAR" verify "$OUT_APK"

echo "Built: $OUT_APK"
echo "Signing key: $KEYSTORE (alias $KEY_ALIAS)"

if [ "${1:-}" = "--install" ]; then
    ADB="${ADB:-$R1FLASH/platform-tools/adb.exe}"
    SERIAL="${ANDROID_SERIAL:-919109A4T1600300281F}"
    echo "Installing on $SERIAL..."
    ADB_APK="$OUT_APK"
    if command -v cygpath >/dev/null 2>&1; then
        ADB_APK="$(cygpath -w "$OUT_APK")"
    fi
    MSYS2_ARG_CONV_EXCL='*' "$ADB" -s "$SERIAL" install -r "$ADB_APK"
    MSYS2_ARG_CONV_EXCL='*' "$ADB" -s "$SERIAL" shell \
        cmd package set-home-activity --user 0 com.tyree.ultima/.MainActivity
fi
