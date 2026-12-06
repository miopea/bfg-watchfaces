# bfg-watchfaces — project notes

Repo facts moved out of `CLAUDE.md` on 2026-12-05 so they are read when relevant
rather than loaded into every session. `CLAUDE.md` keeps the rules; this keeps
the measurements and the state of play behind them.

## Commands

```bash
./gradlew :generator:test --tests '*WffSchema*'
./gradlew :workbench:workbench          # design loop at http://localhost:7777
./gradlew :workbench:bake               # dial_bg.png + preview.png + watchface.xml
./gradlew :workbench:bake --args="--preset=Rosette Noir"
./gradlew :workbench:catalog            # validate catalog + rewrite index.json
./gradlew :workbench:brand              # launcher icons, Play icon, docs/brand SVGs
./gradlew :workbench:brand --args="--sheet=/tmp/i.png"   # icon as a launcher masks it
./gradlew :workbench:contract           # params-contract.json for the Worker

./gradlew :wear:assembleDebug           # needs ANDROID_HOME + platform 36
./gradlew :mobile:assembleDebug
cd watchface-template && ./build.sh     # validates + builds build/$FACE_SLUG.apk

scripts/setup-emulators.sh              # create + pair phone and Wear AVDs
scripts/remote-adb.sh                   # check the bridge to a watch on ANOTHER machine
scripts/deploy.sh                       # build and install to whatever adb sees
make docs-check                         # markdownlint + cspell over the docs
```

On Windows, run the shell scripts from WSL or Git Bash.

## State of play

Verified by building and running, not assumed:

- `:appcore` holds `ActivationConsent`, whose one-shot rule guards the only
  unrecoverable action in the system, and `InstallPlan`, which holds the install
  decisions — which route, whether a failed update may remove the worn face,
  whether to spend an activation — so branches once reachable only on a wrist
  run here in milliseconds (`DECISIONS.md` 2026-09-03).
- `:workbench` bakes `dial_bg.png`, `preview.png`, `watchface.xml`,
  `strings.xml` and the manifest package from parameters; quantization at 64
  colours measured a mean error of 0.51/255. Designs save to `faces/<slug>.json`,
  the catalog format.
- `watchface-template` builds a signed APK holding exactly the four paths Watch
  Face Push permits, named and packaged after the design (checked with
  `unzip -l`, `apksigner verify` and `aapt2 dump badging`, 2026-08-27).
- `reskin.sh` was deleted 2026-09-03: a reskinned face carried the template's
  package and label, which is fatal when a face's name IS its package.
- The phone builds a face on the device: `google/pack` runs through
  `PackBridge`, `ApkSigning` signs it and the validator issues the token —
  2.7s for a 520KB APK. Sharing to the catalog works (`DECISIONS.md`
  2026-08-31), and so do photo dials: `PickVisualMedia`, `TextureStore` (SHA-1
  content addressing), baked through the same path. A photo face is local only;
  Share is hidden on it and no photo reaches the catalog.
- First real-hardware install, 2026-08-30: a face designed on a Pixel 11 Pro XL
  reached a Pixel Watch 5 over `ChannelClient` and was installed by
  `FaceInstaller`.
- The clean install by a human with no adb has been done by the operator many
  times (reported 2026-09-03); `docs/specs/launch-checklist.md`.

### Native `pack` library

```bash
scripts/build-pack.sh          # clones + patches pack, builds the desktop CLI
scripts/build-pack-android.sh  # libpack_java.so for four ABIs, into jniLibs/
```

Needs rustup, `cargo install cargo-ndk`, protoc and an NDK; the script names the
install lines. The `.so` files are gitignored build output, and deliberately not
Androidify's prebuilt ones (`docs/THIRD-PARTY.md`).

### Emulators

- Wear OS 6 emulator `sdk_gwear_x86_64`, release 16, SDK 36: a face from this
  repo appears in the carousel, selects and renders live complications;
  `dumpsys wallpaper` shows `DeclarativeWatchFaceRuntime0` rendering it. This
  does not carry to a real watch (see `CLAUDE.md`, Devices).
- `addWatchFace` works with a token from Google's validator; run twice it takes
  the `updateWatchFace` branch. `wear/src/debug`'s `DebugInstallReceiver` calls
  the same `FaceInstaller` the channel calls — it proves the Push half only.
  `WatchFacePushManager` cannot use a `BroadcastReceiver`'s context.

## Google Play

- **Published** 2026-09-24 (submission 17), after 15 and 16 were rejected (Wear
  branded launch, then the health declaration and privacy policy). Read what
  each track serves from `edits.tracks.list`, never from a copy.
- Production tracks: `tracks/4698091721647438032` (Phones, Tablets, Chrome OS,
  Android XR) and `tracks/4698552052103227019` (Wear OS), reached through the
  form-factor switcher at the top right of Test and release. The Wear track
  inherits the phone track's countries.
- Two advisory warnings are accepted on both bundles: no R8 mapping file and no
  native debug symbols. Both only affect crash-report readability.
- **A testing track is exempt from the review-cancel rule** — measured
  2026-09-03: phone 1.76 (77) went to `internal` while a production review ran
  and Submission activity was byte-identical either side.
- **`play-listing.py` submits** — measured 2026-09-03: uploading screenshots
  created a submission and swept a production release that had only been saved
  into review. `--dry-run` stages and deletes the edit. Testing tracks' Console
  button is "Save and publish", live at once.
- **Health 403, the measurements.** Watch 1043 committed on 2026-09-20 and 1044
  was refused hours later: phone 97 had gone live through the Console in
  between and made the app a health app, so the gate reads the app's state,
  not the bundle in hand. Submission 17's approval on 2026-09-24 let phone 99
  and watch 1045 commit first try. On 2026-10-27 phone 105, adding
  `READ_HEALTH_DATA_IN_BACKGROUND`, was refused on `internal` with the
  declaration approved; an edit that added 105 and 1050 to the library and set
  no track committed, and the Console's "Add from library" then rolled 105 out.
  That route also gets round the file-upload tool's 10 MB limit. The Console
  gates production until the declaration is SAVED (not approved). Three earlier
  statements of this rule were each written from one measurement; take a new
  one before restating it.
- The v3 discovery document (revision 20260922, 145 methods, enumerated
  2026-09-23) has no health, declaration or app-content endpoint for your own
  package. `POST /applications/{package}/dataSafety` writes Safety Labels, a
  different form; `policyDeclarationFiles:upload` belongs to alternative app
  stores. A rejection is readable only in the Console or the developer email.
- A refused commit leaves no submission row and disturbs no running review, so
  attempting one is the only way to learn whether the gate lifted. It can still
  leave a `draft` release on a track, populated asynchronously (2026-09-20).
- **Wear splash recipe**: `androidx.core:core-splashscreen` 1.0.1+, a
  `Theme.SplashScreen` child as the launch theme on the launcher activity,
  `postSplashScreenTheme` back to the running theme, the icon wrapped in a
  `layer-list` at `@dimen/splash_screen_icon_size`, and `installSplashScreen()`
  before `super.onCreate()`. The guideline is a 48x48dp circular icon on black
  that matches the launcher icon. `@drawable/ic_launcher_foreground` is not it:
  that layer is `#80475C` line art for a blush ground, about 3:1 on black.
  Version 1030 looked right on a real Pixel Watch 5 and was rejected anyway.
- On 2026-09-13 the rejection email's version code plus `edits.tracks.list`
  refuted two theories in one call, before any code was read.
- Target age 18+ keeps the app out of the Families programme while the
  community catalog accepts user-submitted faces.
- **Internal testing opt-in links**, one per form factor — a tester who takes
  only the first gets no watch app: phone
  `https://play.google.com/apps/internaltest/4701563329381059441`, Wear OS
  `https://play.google.com/apps/internaltest/4699700513310768751` (the
  `wear:internal` track id).
- The tester list is the account-level **Internal Testers** email list, ticked
  on both internal tracks, so adding someone once covers phone and watch.
  `edits.testers.get` returns `{}` because it only carries Google Groups; adding
  a tester is a Console action and "is this person a tester?" cannot be
  answered from the API.
- The Publisher API service account is
  `play-publisher@budgetbug-495002.iam.gserviceaccount.com`, deliberately not
  the billing one. While the app was a Draft (until 2026-09-24) it could upload
  but not commit listing changes (bare `403 PERMISSION_DENIED`): the missing
  permission was "Edit and delete draft apps", not "Manage store presence". It
  holds 13 permissions on BudgetBug and Sculpt Studio and 9 here, the fastest
  way to spot a gap.
- The upload key is only the upload key: Play App Signing holds the real one, so
  losing the keystore is recoverable through Play support.

## Community catalog

- Anonymous submit, anonymous report, pre-moderation, and an export endpoint so
  the catalog survives the service. Publishing needs a Google sign-in; reporting
  never does.
- The report loop closes end to end (live, 2026-08-31).
  `POST /admin/reports/:id/resolve` exists; it is easy to miss because the
  route regex escapes its slashes.
- v10 once shipped in the app while the Worker still said 9, which would have
  refused every submission — hence the redeploy rule in `CLAUDE.md`.
- The ops console's watch moderation is specified in bfg-ops-console
  `docs/specs/watch-ai-moderation.md`; a human still gives final approval.
