# iOS — ajustes após `flutter create`

`ios/Runner/Info.plist`, dentro do `<dict>` principal:
```xml
<key>NSCameraUsageDescription</key>
<string>A câmara é usada para fotografar o seu documento e o seu rosto na verificação de identidade.</string>
<key>NSPhotoLibraryUsageDescription</key>
<string>Permite escolher uma fotografia do seu documento.</string>
```
Só para desenvolvimento no simulador com backend HTTP local (remover em produção; ATS exige HTTPS):
```xml
<key>NSAppTransportSecurity</key>
<dict><key>NSAllowsLocalNetworking</key><true/></dict>
```
`ios/Podfile`: `platform :ios, '13.0'`. Para o Keychain funcionar no simulador pode ser preciso ativar a capability *Keychain Sharing*.
