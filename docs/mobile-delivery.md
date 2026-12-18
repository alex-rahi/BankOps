# Mobile delivery

The client is an Expo app in `mobile/`. `npx expo prebuild` generates the native iOS and Android projects on the runner. Those generated trees are not committed, and certificates are not committed.

iOS jobs, tagged for a Mac with Xcode:

1. `npm ci`
2. `npx expo prebuild --platform ios`
3. `xcodebuild test` on a simulator
4. Fastlane `ios build_local` for a local IPA preparation

Android jobs:

1. `npm ci`
2. `npx expo prebuild --platform android`
3. Gradle unit tests, APK, and app bundle

Fastlane lanes `ios beta` and `android internal` exit unless `ENABLE_STORE_DISTRIBUTION=true` and the corresponding API key is present. That flag is false in `.env.example` and in CI variables. Do not turn it on for a portfolio demo.

Signing:

- iOS distribution certificate and provisioning profile are protected GitLab file variables.
- Android upload key is a protected file variable.
- Nothing in `mobile/` should match a private-key header. `make security-scan` checks for that.

The bundle id is `test.example.securebank` so it is obviously not a store listing.
