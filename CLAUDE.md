# CLAUDE.md — bfg-watchfaces

BFG Watch Faces (`com.bfg.watchfaces`): the phone app (`:mobile`) designs watch
faces and the Wear OS app (`:wear`) installs them through Watch Face Push. There
is **no default face**. Presets are starting points; the name a face is saved
under becomes its carousel label, its `watchfacepush.<slug>` package and its APK
filename. Never reintroduce a hardcoded face identity.

`docs/SPEC.md` is the architecture and `DECISIONS.md` is the why. Read it before
changing the file format, the build or the renderer: several obvious
improvements are recorded there as tried and rejected. Record a decision there,
dated, with the reasoning and what was rejected — it is not a changelog.

`docs/project-notes.md` holds the state of play, the Play Console measurements
and the commands. **Check it before deriving a repo fact by hand.**

## Modules

- **`:generator`** — pure Kotlin/JVM, no Android, tests in seconds. It is the
  definition of the stored file format: geometry, params, WFF emission. Work
  here whenever you can. Run `scripts/bootstrap.sh` first: Google's WFF schemas
  and the Xerces jars are fetched into gitignored directories, not committed.
- **`:workbench`** — pure JVM, depends on `:generator` and never the reverse,
  never shipped. `./gradlew :workbench:workbench` serves the design loop at
  `http://localhost:7777` with schema validation on every change; use it instead
  of building an APK for geometry, colour, layout or ambient.
- **`:appcore`** — rules both shipped apps share: `Presets`, `FaceCodec`,
  `FaceLibrary` and its slug rule, `ActivationConsent`, `InstallPlan`,
  `CatalogService`. The slug is the Push package suffix; a second implementation
  that disagreed would install under a different package and silently stop
  replacing faces.
- **`:mobile`, `:wear`** — only when the task needs Android APIs.

## One definition of each thing

- **One rasterizer: `DialRenderer`.** The browser preview, `bake` and the
  shipped `dial_bg.png` are the same call. Do not "speed up" the preview by
  redrawing the pattern in JavaScript (`DECISIONS.md` 2026-08-27).
- **The engraved look is `EngravedStroke`** in `:generator`: three passes,
  described once as data. Never recompute its colours or offsets in a renderer;
  `EngravedStrokeTest` pins the ARGB because a change restyles every saved face.
- **Controls come from `ControlInventory`, slot boxes from `SlotGeometry`.**
  Both UIs and the emitter build from them. Never hardcode a control list or
  compute a slot box yourself: two copies once agreed while overlapping the
  clock.
- **The app icon is generated** by `BrandMark`: `./gradlew :workbench:brand`
  writes both apps' adaptive icons, the Play PNG and the `docs/brand` SVGs, all
  checked in. Judge a change with `--args="--sheet=<png>"`: a launcher shows
  only the middle 72dp of the 108dp layer.
- **The catalog Worker's contract is generated.** `params-contract.json` comes
  from `CatalogContract` via `./gradlew :workbench:contract`; never write the
  ranges out in TypeScript.

## The file format and the watch

- **Never change engine geometry in place.** Community faces are stored as
  parameters, so `PatternEngines` IS the renderer for the stored format. Add a
  branch keyed on `generatorVersion` and leave older branches alone;
  `GeneratorVersionTest` fails loudly on a bump. **After a bump, redeploy the
  catalog Worker** — it bundles the contract at build time and rejects any face
  above its `currentGeneratorVersion`; `curl <worker>/config` shows which.
- **`WffSchemaTest` is the device gate; never skip it.** A schema-invalid face
  compiles, signs and installs, then silently never appears in the carousel.
  The on-device check `FaceBuilder.validate` runs is nothing but XSD 1.1
  (`google/watchface`, `third_party/wff/specification/validator`), so what the
  test misses it missed for lack of INPUTS. When you add a branch keyed on a
  parameter, sweep that parameter to its edges (`DECISIONS.md` 2026-09-18).
- **Nothing checks an expression.** `arithmeticExpressionType` admits plain
  `xs:string`, so a misspelled function or a stray bracket validates, installs
  and renders wrong. Anything inside `[...]` or a `<Transform value=>` needs a
  real watch; a green build says nothing about it (`DECISIONS.md` 2026-09-19).
- **No AGP in the watch face APK build.** Gradle injects `kotlin/` and
  `DebugProbesKt.bin`, which Watch Face Push rejects;
  `watchface-template/build.sh` drives aapt2 directly and asserts the APK
  contents.
- Params store colours as `#RRGGBB`; the emitter writes WFF's `#AARRGGBB`, alpha
  first. Dial space is 456×456, origin top-left. Quantize the dial PNG to ≤64
  colours before packing: it crosses to the watch over Bluetooth.

## Devices

- **This box builds and cannot run anything** — `/dev/kvm` is unreachable. The
  emulators and the real watch are on the operator's Windows laptop, reached
  over an SSH reverse forward; `scripts/remote-adb.sh` checks the bridge.
  `ANDROID_HOME` must be set for aapt2 or adb.
- **An emulator result does not generalise.** A Pixel Watch 5 never shows a
  sideloaded `watchfacepush.*` package — a face is a face only once the DWF
  receiver installs it into a slot — and its slot limit is 1, so the update path
  is load-bearing.
- Watch Face Push needs v1 APK signing, the `PUSH_WATCH_FACES` permission (its
  failure names `bindService`, never "permission") and a context that can bind
  services. `ChannelClient.sendFile(Uri.fromFile(...))` sends nothing and
  reports success; `receiveFile` completes when the transfer is set up, not
  finished (`DECISIONS.md` 2026-08-30).

## Google Play

Upload keystore `~/.keystores/bfg-watchfaces-upload.jks`, outside the repo; its
password is in 1Password vault `BFG`, item "BFG Watch Faces — Play upload
keystore", read from `BFG_KEYSTORE_PASSWORD` at build time. The Publisher API
key is the `BFG` document `bfg-watchfaces-play-publisher`. Testing tracks:
`scripts/play-release.py`. Production: `scripts/play-production.py` only — it
puts phone and watch in ONE edit and ONE commit; `play-release.py` refuses
production on purpose.

- **Phone and Wear OS are two production tracks behind one listing**, reviewed
  together. A Wear bundle cannot go on the phone track.
- **A change while a review runs CANCELS and restarts it.** Testing tracks are
  exempt; production, the store listing and App content are not. Check
  Submission activity before and after, and the tracks too: a refused commit
  can leave a draft release behind.
- **`play-listing.py` commits, and with managed publishing off a commit
  SUBMITS.** A Console Save only stages; the Publishing overview submits. So the
  last action before an intended pause is a Console save, never an API commit.
- **`--dry-run` proves the upload parsed, nothing more.** Policy gates run at
  commit.
- **The health 403** ("You must let us know whether your app includes any
  health features") refuses an API commit to a track while the app carries
  health features and the approved Health apps declaration does not cover the
  bundle's health permissions; a NEW permission brings it back. The Console is
  exempt, and the gate is on the track, not the upload: an edit that only adds
  bundles to the library commits, then the Console's "Add from library" rolls it
  out. The declaration is Console-only — the API has no health endpoint and no
  review-state field. Never write `dataSafety` instead: it is POST with no GET
  and replaces the whole declaration blind.
- **The Wear splash cost three rejections.** Follow
  `developer.android.com/training/wearables/apps/splash-screen` exactly. A
  policy fix is not verified by looking right on a wrist; first check which
  version code the rejection names.
- Target age is 18+, and the "restrict users Google determines to be minors"
  box is deliberately OFF (it blocks installs). The internal tester list is
  individual emails the API cannot see, and each form factor has its own opt-in
  link.

## Community catalog

- Cloudflare Worker `bfg-catalog` with D1 `bfg-catalog`, on the BFG Solutions
  account, at `https://bfg-catalog.bfg-solutions.workers.dev`. Source in
  `catalog-service/`, contract in `docs/specs/catalog-service.md`. **CI tests it
  and nothing deploys it**: `npm run deploy` (wrangler) by hand, applying a new
  `migrations/` file first. `CatalogService` is the only file with the URL.
- **Only the JVM runs Google's XSD**, so moderation is `:workbench`'s
  `Moderate` (`./gradlew :workbench:moderate`). The `bfg-moderation.timer`
  runner on BGS Dev runs it every two minutes from its own checkout,
  `~/projects/personal/bfg-moderation-env-runner`, so a change there is live
  only once that checkout is updated (`docs/moderation-runner.md`). The
  `moderation-previews` workflow is the manual recovery path.

## Validation

`/verify` validates the change. The `:generator`, `:appcore` and `:workbench`
tests need no Android SDK. CI on the pull request runs those, a headless bake,
both debug APKs with `:mobile:lintDebug` and checks on their contents, the
Worker's tests, and `make docs-check` (markdownlint + cspell; project words go
in `cspell.json`). Nothing in CI runs on a device.
