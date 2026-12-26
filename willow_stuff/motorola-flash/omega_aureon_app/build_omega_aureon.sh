#!/usr/bin/env bash
# Build and sign the Omega Aureon one-carrier Moto app.
# Usage:
#   ./build_omega_aureon.sh             # build APK only
#   ./build_omega_aureon.sh --install   # build, install, become HOME, disable old apps
set -euo pipefail

APP="$(cd "$(dirname "$0")" && pwd)"
R1FLASH="$(cd "$APP/.." && pwd)"
ROOT="$(cd "$APP/../../.." && pwd)"
HTML="${OMEGA_AUREON_HTML:-$ROOT/omega_aureon.html}"
TOOLCHAIN="${ULTIMA_TOOLCHAIN:-$HOME/.ultima-build-tools}"
OUT="$TOOLCHAIN/out_omega_aureon"
OUT_APK="$R1FLASH/omega_aureon.apk"

KEYSTORE="$APP/omega_aureon.keystore"
KEY_ALIAS="omegaaureon"
KS_PASS="omega-aureon-phi-2026"
KEY_PASS="omega-aureon-phi-2026"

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
        -validity 10000 -dname "CN=Omega Aureon Motorola,O=Tyree,C=US" -noprompt
fi

mkdir -p "$APP/assets" "$OUT"
cp "$HTML" "$APP/assets/index.html"
cp "$ROOT/phi_intent_gate.js" "$APP/assets/phi_intent_gate.js"
if [ -f "$ROOT/phi_geometric_shell.js" ]; then
    cp "$ROOT/phi_geometric_shell.js" "$APP/assets/phi_geometric_shell.js"
fi
if [ -f "$ROOT/omega_aureon_alive.js" ]; then
    cp "$ROOT/omega_aureon_alive.js" "$APP/assets/omega_aureon_alive.js"
fi
rm -rf "$OUT/classes" "$OUT/dex"
mkdir -p "$OUT/classes" "$OUT/dex"
cd "$OUT"

RES_ARGS=()
if [ -d "$APP/res" ]; then
    echo "Compiling resources..."
    "$AAPT2" compile --dir "$APP/res" -o "$OUT/res.zip"
    RES_ARGS=("$OUT/res.zip")
fi

echo "Linking resources and assets..."
"$AAPT2" link -o base.apk -I "$ANDROID_JAR" \
    --manifest "$APP/AndroidManifest.xml" -A "$APP/assets" "${RES_ARGS[@]}" \
    --min-sdk-version 23 --target-sdk-version 33

echo "Compiling Java..."
"$JAVAC" -source 8 -target 8 -classpath "$ANDROID_JAR" -d classes \
    "$APP/OmegaAureonActivity.java" "$APP/OmegaAureonVoiceService.java" "$APP/BargeInDetector.java" "$APP/DiamondNVState.java"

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
    ADB="${ADB:-$ROOT/willow_stuff/r1-flash/platform-tools/adb.exe}"
    echo "Installing hybrid over the existing Omega Aureon package (lane data preserved)..."
    MSYS2_ARG_CONV_EXCL='*' "$ADB" install -r "$(cygpath -w "$OUT_APK" 2>/dev/null || echo "$OUT_APK")"
    echo "Merging old Omega home into the hybrid app..."
    MSYS2_ARG_CONV_EXCL='*' "$ADB" shell cmd role add-role-holder --user 0 android.app.role.HOME com.tyree.omega.aureon || true
    MSYS2_ARG_CONV_EXCL='*' "$ADB" shell cmd package set-home-activity --user 0 com.tyree.omega.aureon/.OmegaAureonActivity || true
    MSYS2_ARG_CONV_EXCL='*' "$ADB" shell pm disable-user --user 0 com.tyree.omega || true
    MSYS2_ARG_CONV_EXCL='*' "$ADB" shell pm disable-user --user 0 com.tyree.aureon || true
    MSYS2_ARG_CONV_EXCL='*' "$ADB" shell am start -a android.intent.action.MAIN -c android.intent.category.HOME || true
    echo "Hybrid Omega Aureon is now HOME. Old packages are disabled; their data stayed in place."
fi
