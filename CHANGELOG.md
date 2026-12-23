# Changelog

## [0.18.2](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.18.1...v0.18.2) (2026-12-23)


### Bug Fixes

* set device info fields instead of calling update() ([#177](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/177)) ([7ff38c4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/7ff38c47ddceb722f592597651dc2dc47acb3a88))

## [0.18.1](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.18.0...v0.18.1) (2026-12-05)


### Bug Fixes

* cut charge history API load and back off on failed requests ([#172](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/172)) ([ef3df02](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/ef3df0246377261abad881489ed3098b52055117))
* only ask to sign in again when the credentials are wrong ([#174](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/174)) ([5a3476b](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/5a3476ba4d4b38d847266d7f25962d43b8adc8ad))

## [0.18.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.17.0...v0.18.0) (2026-12-01)


### Features

* count Lifetime Energy from charge sessions, from a start you choose ([#168](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/168)) ([b5fadff](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/b5fadffa73a139a0d55aac041a266288460b60d2))

## [0.17.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.16.1...v0.17.0) (2026-11-11)


### Features

* add lifetime and daily energy sensors ([#161](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/161)) ([f7dfac3](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/f7dfac3edf52831163199f2635d267d133914263))

## [0.16.1](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.16.0...v0.16.1) (2026-11-04)


### Bug Fixes

* show unplugged when no car is connected ([#157](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/157)) ([e5cbc72](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/e5cbc729b84d11ca6994554b06f3afbec273218a))

## [0.16.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.15.0...v0.16.0) (2026-10-25)


### Features

* add a charge status sensor matching the app's status badge ([#146](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/146)) ([2c3726d](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/2c3726dc299ba335e009647f0733a440fc40c241))


### Bug Fixes

* restart charging when Charge now is pressed after Stop charging ([cb21161](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/cb21161e24ff1fd3cc7583025b3300e2642e271c))
* schedule switches failing since Andersen's setSchedules API change ([cb21161](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/cb21161e24ff1fd3cc7583025b3300e2642e271c))
* show the two government default slots as one Government Schedule switch ([cb21161](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/cb21161e24ff1fd3cc7583025b3300e2642e271c))
* use 5 schedule slots on firmware below 500, as the app does ([00ecebb](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/00ecebbf898d4b7b15cbd505f663252be7e32012))
* user max power snapping back on firmware that doesn't update sysUserMaxChargeAmpSet ([00ecebb](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/00ecebbf898d4b7b15cbd505f663252be7e32012))

## [0.15.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.12.2...v0.15.0) (2026-10-24)


### Features

* add charge now and stop charging buttons ([#124](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/124)) ([2339da9](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/2339da9d0a73a30accc675eacdf3a51b7dea24d6))
* Add solar charge controls- [#121](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/121) ([106234e](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/106234e9b170d910cd3a8527d71db6d5390d3c15))
* add user max charge current and power controls ([#133](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/133)) ([84c89a9](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/84c89a950d579ffd71c367ea327c311618f0c2e0))
* receive live charger status from the deviceStatusUpdated subscription instead of polling ([c56a3c4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/c56a3c43502ceee529690962504259feba96dfda))


### Bug Fixes

* Downgrade to gql 4.0.0 for Home Assistant 2026.10.1 compatibility ([#131](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/131)) ([43ae4f1](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/43ae4f164eb10b270dadcb16c0b3bd0ef7664317))
* let Home Assistant add the device name to entity names ([#125](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/125)) ([ec3d688](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/ec3d6883fc8109f4cb0fc59363594179eb910cf2))
* remove the grid power sensor, which never had a value ([c56a3c4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/c56a3c43502ceee529690962504259feba96dfda))
* report the solar CT reading in the solar power sensor ([c56a3c4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/c56a3c43502ceee529690962504259feba96dfda))
* show charge outside schedule correctly during a Charge now session ([c56a3c4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/c56a3c43502ceee529690962504259feba96dfda))
* upgrade gql to 4.4.0 and enable boost switch by default ([#123](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/123)) ([db43039](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/db43039c87b4c0cbcaa74b75dac7f6b07ca23f90))


### Miscellaneous Chores

* release 0.15.0 ([#140](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/140)) ([18194ab](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/18194ab8a56eb6a104b6ea61d5f1c7a4f2388de7))

## [0.12.2](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.12.1...v0.12.2) (2026-10-07)


### Bug Fixes

* Updates minimum Home Assistant version to 2026.9.3. For earlier versions, stay on 12.0 or earlier. ([4b36f25](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/4b36f254615380cbc4b29dabb73b3235ed6d08ac))

## [0.12.1](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.12.0...v0.12.1) (2026-10-04)


### Bug Fixes

* give the lock more time to confirm a lock or unlock command ([#114](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/114)) ([38d54a7](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/38d54a7c9e77de754d8f364ab90224cb2eb7a3b0))
* record charging sessions correctly in energy statistics ([#104](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/104)) ([fe77f1a](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/fe77f1ab7a21c7bc4d883827f06b511024b455b8))
* show lock and unlock as pending until the charger confirms ([#112](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/112)) ([3821047](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/38210471d654eb541ef66bbfc9ac9f0052b5c021))
* show the real charger model, firmware and serial number ([#106](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/106)) ([ff6e3aa](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/ff6e3aa1cd235cededac6a7fc029553f8f1aaf82))
* stop live charge energy sensors subtracting finished sessions from statistics ([#113](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/113)) ([bf122f4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/bf122f4a2b208b06b740bbf43d8743623de0709d))

## [0.12.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.11.0...v0.12.0) (2026-09-19)


### Features

* allow reconfiguring the integration without removing it ([#91](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/91)) ([3efe22b](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/3efe22ba209207fdaa7dfb0ba093096280a8face))
* classify schedule switches and diagnostic sensors ([#88](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/88)) ([3daeea9](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/3daeea954061e373cd668d7497c0d1dfa71327c7))
* surface a repair notification if Andersen's API changes unexpectedly ([#92](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/92)) ([0c8d5b8](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/0c8d5b86092743e4b26492588fd85f97b01fe473))
* translatable entity names, icons, and error messages ([#90](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/90)) ([7dfb000](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/7dfb0001eb5464f3038d4468aad48f1f2fda65bb))


### Bug Fixes

* clean up type checking errors and enforce the Typecheck CI check ([#95](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/95)) ([04a190b](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/04a190b04e739c48e1857ce2212b2f4adf0d43c9))
* correct cost sensor currency and keep energy data live ([#99](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/99)) ([bf68e7b](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/bf68e7bb92c911a93d62e2f7bab66ceaeee461ff))

## [0.11.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.10.0...v0.11.0) (2026-09-05)


### Features

* downloadable diagnostics with redacted credentials ([#77](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/77)) ([14c18b4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/14c18b413db9ce81fba772f32d523c8211bbd466))
* keep charger devices in sync automatically ([#78](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/78)) ([9338af4](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/9338af4e9c7f66f5836aa199aeddaec6ea18f77a))


### Bug Fixes

* resolve a Home Assistant deprecation warning and update test tooling ([#75](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/75)) ([612c9c8](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/612c9c869fc9fd63b07251f618e4bf5f4270086b))
* stop PR title check from getting stuck on rapid rebases ([#87](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/87)) ([1fbb69f](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/1fbb69fedce140c6fe781597f82e0bc2da1493c0))

## [0.10.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.9.0...v0.10.0) (2026-07-19)


### Features

* allow concurrent entity updates per platform ([#64](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/64)) ([b020f8f](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/b020f8f9703cd6cb8f3e0d9ccba32035bf2b9356))
* clearer error reporting during sign-in ([#58](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/58)) ([5a1dcdb](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/5a1dcdbff8c7b0aacdd12a9567f796ab9be4ecb4))
* mark charger unavailable when the API is unreachable ([#63](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/63)) ([b7524a8](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/b7524a8138c7398333097bf6377e582b59229d90))
* prompt to re-enter password when credentials expire ([#60](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/60)) ([bad9aef](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/bad9aef4615e7347980929375f81885756bf62b0))
* raise errors to the user when service actions fail ([#62](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/62)) ([26926e6](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/26926e686385f5bb69d6b3215b64b100766e5d67))

## [0.9.0](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.8.1...v0.9.0) (2026-07-18)


### Features

* promote hassfest + HACS to blocking and declare Bronze ([#57](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/57)) ([54a3985](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/54a3985d1fc3cc59df0312781114a0088b71f5d4))


### Bug Fixes

* set unique id and prevent duplicate config entries ([#52](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/52)) ([7ad3def](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/7ad3def128232c9b2b3aab863308f1b77509d25f))

## [0.8.1](https://github.com/HA-AndersenEV/hassio-andersen-ev/compare/v0.8.0...v0.8.1) (2026-07-14)


### Bug Fixes

* Add UNAUTHENTICATED TransportQueryError retry with token refresh ([#35](https://github.com/HA-AndersenEV/hassio-andersen-ev/issues/35)) ([f32c117](https://github.com/HA-AndersenEV/hassio-andersen-ev/commit/f32c117fc12bdcecfa5122b498b700d10b65c2a3))

## Changelog
