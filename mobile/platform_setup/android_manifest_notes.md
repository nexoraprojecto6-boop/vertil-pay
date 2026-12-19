# Android — ajustes após `flutter create`

1. `android/app/src/main/AndroidManifest.xml`
   - Antes de `<application>`:
     ```xml
     <uses-permission android:name="android.permission.INTERNET"/>
     <uses-permission android:name="android.permission.CAMERA"/>
     ```
   - No elemento `<application ...>` acrescentar: `android:allowBackup="false"` e `android:usesCleartextTraffic="false"`.
2. `android/app/src/debug/AndroidManifest.xml` (só debug, para falar com o backend local em `http://10.0.2.2:8000`):
   ```xml
   <application android:usesCleartextTraffic="true"/>
   ```
3. `android/app/build.gradle`: `minSdkVersion 23` (exigido por `flutter_secure_storage`).
4. Release: assinar com keystore próprio (nunca no Git — já está no `.gitignore`), `--obfuscate --split-debug-info=build/symbols`.
