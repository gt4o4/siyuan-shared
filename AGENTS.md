# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Project Overview

**siyuan-shared** is our consolidated fork of [SiYuan Note](https://github.com/siyuan-note/siyuan) combining upstream desktop/mobile releases with [appdev/siyuan-unlock](https://github.com/appdev/siyuan-unlock), embedded in-process Tailscale (`tsnet`) and Cloudflare (`cflib`) tunnels, unlocked local/S3/WebDAV sync, real desktop cloud accounts, and self-hosted Docker deployment:

- **In-process desktop kernel (`cshared` → `libkernel.a` → N-API `kernel.node`):** Desktop runs the Go kernel inside the Electron main process via `app/native/kernel_napi.c` (`util.InProcess = true`, no standalone `SiYuan-Kernel` subprocess); the cobra CLI (`kernel/cli/cmd`) runs through `ELECTRON_RUN_AS_NODE=1` on `app/electron/cli.js` (`siyuan-cli`).
- **Desktop real cloud accounts vs Docker mock VIP:** `IsPaidUser()` returns `true` and `needSubscribe()` returns `false` everywhere, while `getCloudUser()` (`kernel/api/setting.go`) returns a mock VIP account **only** when `util.ContainerDocker == util.Container`, preserving real SiYuan cloud account login on desktop.
- **NixOS fleet checkout:** Lives at `/home/wenri/.config/nix-configs/submodules/siyuan-shared/` (gitignored in `nix-configs` so `inputs.self.submodules = true` does not copy it into every flake evaluation), packaged by `common/overlays/siyuan.nix` and tracked in `docs/bumping/siyuan.md`.

## Repository Remotes & Merge Strategy

| Remote | URL | Purpose |
|--------|-----|---------|
| `origin` | github.com/gt4o4/siyuan-shared | Fork (`master`) |
| `upstream` | github.com/appdev/siyuan-unlock | Upstream unlock project (`master`) |
| `siyuan` | github.com/siyuan-note/siyuan | Official SiYuan (`master` / `vX.Y.Z`) |
| `siyuan-android` | github.com/siyuan-note/siyuan-android | Official Android app (`main`) |
| `siyuan-ios` | github.com/siyuan-note/siyuan-ios | Official iOS app (`main`) |

- **`third_party/cloudflared` (`gt4o4/cloudflared` `cflib`):** Sync `gt4o4/cloudflared` (`main` → `cflib`) **first**, then advance `third_party/cloudflared` to `origin/cflib` (`git -C third_party/cloudflared remote set-url origin https://github.com/gt4o4/cloudflared.git` if needed).
- **`upstream` (`appdev/siyuan-unlock`):** Merge with `git merge upstream/master`, keeping our desktop cloud-account behavior (`getCloudUser` Docker-only mock VIP) and CI workflows.
- **`siyuan-ios` & `siyuan-android`:** Subtree merges into `ios/` and `android/` (`git subtree merge --prefix=ios siyuan-ios/main`, `git subtree merge --prefix=android siyuan-android/main`, no `--squash`).
- **`siyuan` (`siyuan-note/siyuan`):** Full-repo merge at root (`kernel/`, `app/`, `scripts/`).
- **Tag collision & push note:** `upstream` and `siyuan` share tag names (`v3.x.y`) pointing to different commits — fetch branch refs or clean colliding tags first. Push `master` with `git push --recurse-submodules=no origin master` (`third_party/cloudflared` sits on `cflib`, not `master`).
- **Release tags / Nix version:** `v<upstream>-gbc<N>` (e.g. `v3.8.10-gbc1`).

## Architecture

```
kernel/              Go backend (HTTP server, API, data model, search, sync)
  cshared/             C-archive entrypoints (`startKernel`, `runCLI`) linked into N-API `kernel.node`
  apicontract/         Typed API contracts (`contracts.go` AST + `tunnel.go`; generates schema & TS types)
  server/tunnel/       Cloudflared (`cflib`) + Tailscale (`tsnet`) in-process tunnel support
  api/tunnel.go        Tunnel management API endpoints (`setTunnel`, `getTunnel`, `getTunnelStatus`)
  conf/tunnel.go       Tunnel configuration structs
app/                 TypeScript/Electron frontend (editor, UI, themes, i18n)
  native/              N-API C shim (`kernel_napi.c` → `native/build/Release/kernel.node`)
  electron/            Electron main process (`startup/startupSwitches.ts`, `kernel/kernelBoot.ts`, `cli.js`)
android/             Android app (git subtree from siyuan-android)
ios/                 iOS app (git subtree from siyuan-ios)
third_party/
  cloudflared/         Submodule: gt4o4/cloudflared (`cflib` branch for in-process embedding)
patches/             Reference unified diffs for CI/upstream auditing
scripts/             Build & contract scripts (`api-contracts.mjs`, `linux-build.sh`, `darwin-build.sh`)
.github/workflows/   CI pipelines (desktop, android, iOS, docker, cron)
```

### Cloudflared / Tailscale Tunnel Embedding & `go.mod` Replaces

The fork embeds cloudflared (`cflib`) and tailscale (`tsnet`) in-process (no external binaries). Key `replace` directives in `kernel/go.mod`:

| Replace | Target | Reason |
|---------|--------|--------|
| `cloudflare/cloudflared` | `../third_party/cloudflared` | Patched fork (`cflib` branch, currently `2026.12.2` / `124b14718`) with `cmd/cloudflared` API |
| `quic-go/quic-go` | `cloudflare/quic-go v0.0.0-20261201204347-3d60640f24e2` | Cloudflared fork based on `quic-go v0.66.0` |
| `imroc/req/v3` | `ViktorBystrov72/req/v3 c94a39b00202` | [imroc/req#551](https://github.com/imroc/req/pull/551) for the quic-go HTTP/3 logging API. Drop once upstream supports it. |
| `urfave/cli/v2` | `ipostelnik/cli/v2` | Cloudflared needs `ApplyInputSource` not in upstream `urfave/cli` |
| `prometheus/golang_client` | `v1.12.1` | Cloudflared pin to avoid CVE-2022-21698 |
| `disintegration/imaging` | `stephenfire/imaging v1.0.1-0.20241104183903-9bfd34d9107f` | Upstream `master` plus a palette-index bounds check in `scanner.go` (CVE-2023-36308; `imaging` has no fixed release, and the forks that rename the module break `go mod tidy`) |

## Build & Verification Commands

### Kernel (`c-archive` + contract/proxy tests)
```bash
cd kernel
go build --tags "fts5 sqlcipher" ./...
go build -buildmode=c-archive --tags "fts5 sqlcipher" -ldflags "-s -w -X github.com/siyuan-note/siyuan/kernel/util.Mode=prod" -o /tmp/libkernel.a ./cshared/
go test --tags "fts5 sqlcipher" ./apicontract/...
go test --tags "fts5 sqlcipher" ./api -run "TestAPIContractRouterCoverage|TestSettingContractFieldsMatchConf|TestForwardProxyResponseSizeLimit"
```

Both `fts5` and `sqlcipher` build tags are required on desktop.

### Frontend & API contracts
```bash
cd app
pnpm install --frozen-lockfile
pnpm run api:generate   # updates kernel/apicontract/schema.json & app/src/types/api/index.d.ts
pnpm run api:check
pnpm run typecheck
pnpm run build:electron
pnpm run test:focused electron/architecture.test.ts electron/kernel/kernelBoot.test.ts
```

### Full Desktop / Mobile / Docker Builds
```bash
./scripts/linux-build.sh [--target=amd64|arm64|all]
./scripts/darwin-build.sh [--target=amd64|arm64|all]
gomobile bind --tags fts5 -androidapi 21 -target='android/arm64' ./kernel/mobile
docker build -t siyuan-shared .
```

## Fork Invariants Across Upstream Merges

When merging `siyuan/master` (`vX.Y.Z`) and `upstream/master` (`appdev/siyuan-unlock`):

1. **Desktop real cloud accounts vs Docker mock VIP:** `model.IsPaidUser()` returns `true` and `needSubscribe()` returns `false`, while `getCloudUser` (`kernel/api/setting.go`) returns the mock VIP user **only** when `util.ContainerDocker == util.Container`; desktop UI retains account login and `refreshUser()`.
2. **Typed API contracts (`kernel/apicontract/`):** `routes.go` parses `kernel/apicontract/contracts.go` via `go/parser` AST, so `var SetTunnel`, `var GetTunnel`, and `var GetTunnelStatus` must stay in `contracts.go` (payload structs in `tunnel.go`, `Tunnel *SettingTunnel` on `SystemAppConf` in `system_conf.go`, and the 3 routes in `kernel/api/router.go`). Run `pnpm run api:generate` and `pnpm run api:check` after any API merge.
3. **Local HTTPS origin:** Keep `app/electron/kernel/kernelEndpoint.ts` on `https://127.0.0.1` (`bootstrap.ts` trusts the self-signed local kernel cert only on `127.0.0.1`/`localhost`).
4. **In-process exit & updater guards:** `model.ExitKernel()` returns early instead of `os.Exit` when `util.InProcess || util.ContainerCShared == util.Container || util.IsMobileContainer()`; `checkUpdate()` is stubbed and `skipNewVerInstallPkg()` forces `DownloadInstallPkg = false`.
5. **Security overrides:** Keep `app/pnpm-workspace.yaml`'s `overrides` (the cross-major ones: `tar` 8 with `node-gyp` 13, `minimatch` 11, `@electron/asar` 4 with `glob` 14, `css-what` 8) and the `disintegration/imaging` replace; drop one only once upstream's consumers reach the fixed line, and re-check the consumers when `electron-builder` moves.

## Upstream Sync Workflow

1. Advance `third_party/cloudflared` to `gt4o4/cloudflared` `cflib` (`git -C third_party/cloudflared fetch origin cflib && git -C third_party/cloudflared checkout --detach origin/cflib`).
2. Merge `upstream/master` (`appdev/siyuan-unlock`), `git subtree merge --prefix=ios siyuan-ios/main`, and `git subtree merge --prefix=android siyuan-android/main`.
3. Merge `siyuan/master` (`vX.Y.Z`), preserving the fork invariants above, aligning `kernel/go.mod` (`GOTOOLCHAIN=local`), regenerating `pnpm run api:generate`, and running the kernel + Electron verification commands.
4. Clean temporary `app/node_modules` and `app/electron-dist`, commit, push via `git push --recurse-submodules=no origin master`, and bump `common/overlays/siyuan.nix` in `nix-configs` (`docs/bumping/siyuan.md`).

## Version Convention

Both `kernel/util/working.go` and `app/package.json` track the unified upstream `3.x.y` version (e.g., `3.8.10`); fork release tags use `v<upstream>-gbc<N>`.

## Key Technologies

- **Go 1.27+** with SQLite `fts5` + `sqlcipher` tags for the kernel (`cshared` c-archive / N-API `kernel.node`, `util.InProcess = true`)
- **pnpm 12** / Node 24 / Electron / Webpack 5 + esbuild (`electron-dist/main.js`) / TypeScript for the frontend
- **Gradle / Android SDK 36** for Android builds
- **goreleaser-cross** container for cross-compiling kernel (linux/amd64, linux/arm64, darwin/amd64, darwin/arm64, windows/amd64)

## Submodules

| Submodule | Path | URL |
|-----------|------|-----|
| cloudflared | `third_party/cloudflared` | github.com/gt4o4/cloudflared |

After cloning, run `git submodule update --init --recursive` to fetch submodules.

---

# Upstream SiYuan guide (siyuan-note/siyuan)

> Upstream's AGENTS.md follows verbatim, kept in sync via siyuan merges. Where it conflicts with the fork guide above, the fork guide wins.

Read the relevant [code and product conventions](#code-and-product-conventions) before running shell commands, writing scripts or changing code.

## Worktrees and Git

- Verify the repository, branch, worktree, commit and local changes. Honor pinned revisions or fetch relevant tips. Respect reservations, avoid checkout conflicts and preserve staged, unstaged and untracked work. Keep read-only tasks non-mutating.
- Base development and ordinary PRs on `dev`. Verify the task branch as the PR head. Fork contributors branch from upstream `dev` and push to their fork. Reserve `master` for [authorized releases](docs/RELEASE-VERIFICATION.zh-CN.md).
- For maintainers, authorized implementation includes review, validation, signed commit, local `dev` integration, push, remote verification and cleanup within the user's scope. PR or head-push permission covers only that action. Merge commits need separate authorization.
- Check the branch before committing. Preserve identity, signing and published history. Commit only task changes. Append full URLs for related issues or PRs to the English gitmoji subject.
- Coordinate and serialize shared writes. Re-fetch before integration, reconcile advances and prefer fast-forward. Verify the signature and destination before pushing, then check local `dev` and the pushed remote separately.
- After saving work, clean up only this task's processes and unused resources. Delete remote branches only if their verified tips are unchanged.

## Implementation and compatibility

- Check existing behavior against the user's goal. Prefer the smallest compatible solution, including existing settings, extensions or documentation. Consult the user on scope changes and consequential product or compatibility decisions. Flag material blockers.
- Follow the [development setup](.github/CONTRIBUTING.md). Build frontend and kernel outside main and user-active checkouts. Use test data, isolate mutable resources as needed and protect the developer instance and shared caches.
- Preserve access to existing encrypted data and recovery paths. Test format changes against supported older data and align the English and Chinese [compatibility policies](docs/ENCRYPTED-NOTEBOOK.md#existing-data-compatibility-policy).

## Verification

- Test the actual diff even in isolated checkouts. Match coverage to impact, expanding for shared or uncertain dependencies. Use integration or end-to-end tests across components. Maintain tests, fixtures and mocks.
- Reuse passing checks for unchanged inputs and scope. Rerun affected checks after edits, integration or destination advances.
- Run `gofmt` after Go edits.
- For docs-only changes, check the diff, accuracy, links and relevant translations.

### Frontend verification

- Never share `app/node_modules` across checkouts or temporary copies, even via symlinks or junctions. After cleanup, verify webpack still resolves in any affected checkout.
- After frontend code changes, run `pnpm run lint` in `app/` and review auto-fixes. Isolate lint if unrelated edits are at risk.
- Use `pnpm run test:focused <files>` for direct coverage and the full `pnpm test` suite for widespread or shared setup changes.
- Before `pnpm run test:affected`, review counts and dependency chains with `pnpm run test:changed --explain`. Both default to `HEAD`. For committed changes pass the same `--base <revision>` to both.
- Cover source-reading and dynamic dependencies. Verify type-only dependencies with `pnpm run typecheck`, included in lint and triggered by `test:affected` when detected.
- Open `/stage/build/desktop/` in plain browsers. An Electron User-Agent at `/` selects the Electron-only build.

## Code and product conventions

### Scripting and source style

- Match commands to the shell and working directory. Preserve UTF-8 input and output, using files if quoting or encoding is uncertain.
- Write Chinese comments wrapped at 120 characters. Explain non-obvious current behavior and cite issues only when needed. Identify historical data formats in migration and deprecation comments.
- Use semicolons, double quotes and spaces in TypeScript and JavaScript. After moving symbols, update imports and remove forwarding re-exports.

### UI, CSS and icons

- Prefer self-explanatory controls with specific action labels, clear selection states and sensible defaults. Do not add persistent helper text by default or repeat information already conveyed by a control. Make secondary details available in context while keeping consequences for data, privacy, cost, or operation scope visible before the action.
- Keep `:has()` out of stylesheets for performance. Expand selector groups with commas. Use `:where()` only to reduce a single selector's specificity.
- Reuse [shared styles](app/src/assets/scss/component/) and existing menu, dialog, tooltip and drag APIs. Use checked submenu items for single choices with a parent arrow, desktop hover and mobile tap.
- Keep layout in feature CSS and control styling in shared components or modifiers. Use the standard theme radius for controls and inner form sections; use larger radii for enclosing panels or deliberately rounded shapes. Avoid specificity overrides, inline styles and `!important` for restyling. Use theme variables for narrow exceptions and preserve theme hooks, keyboard focus and disabled states.
- Check changed controls alongside adjacent controls. Keep persistent help only when it prevents a misunderstanding or improves a decision. Verify access to secondary help by keyboard and touch whenever applicable.
- Check light and dark themes, narrow layouts, large fonts and touch targets as applicable. For shared positioning, transforms, containment or overflow, check descendant frames, overlays and clipping. For settings dialogs check detail overlays, drag areas and scrollbars across widths.
- Prefer paths from `app/appearance/icons/litheness/icon.js`, then official [Lucide](https://lucide.dev/icons/) paths. Adapt only attributes and add previews to `app/appearance/icons/index.html` in matching order.
- Identify affected platforms. For shared behavior, inspect and update desktop and `app/src/mobile/` together. Verify both and their interactions.

### Configurable menus and docks

- Migrate visibility and order when renaming or reusing persisted menu `data-id` or dock keys. Resolve docks with `getDockEntryKey` in [the catalog](app/src/config/entryVisibility/catalog.ts) and use the six [dock order scopes](app/src/config/entryVisibility/dockOrder.ts).
- Update the catalog and tests with entry or mapping changes. Check type, hierarchy, label, Simple default and position. Preserve hidden entries, unavailable plugin slots and profiles without dock orders. `ignore` affects only rendering.
- Give configurable separators stable `data-id` values, type `separator` and catalog order matching declarations. Test built-in and custom ordering, migration and separators. Allow at most one separator between entries and none at either end.

### Configuration, attributes and storage

- Set defaults in constructors and fill missing values through shared normalization. Reserve `InitConf` for runtime projection and versioned migrations.
- Resolve legacy `conf.json` defaults at load time based on whether the file existed. Allow missing sections and treat sections missing the decisive field as absent.
- Use `bool` for default-false, `*bool` for default-true and `*int` for non-zero enum defaults. Preserve explicit `false` and distinguish `nil`. Use a default-true plain `bool` only when existing workspaces should keep `false`.
- For `POST /api/setting/set<Section>`, declare `Merge` on `SettingWrite`. Omission keeps current values and `null` restores constructor defaults. Use `*bool` in requests and responses where `null` matters.
- Use `data-` for DOM attributes and `custom-sy-` for built-in persisted notebook, document and block attributes. Preserve persisted names during DOM renames. Group constants in `app/src/constants.ts`.
- Default user settings and preferences to namespaced `conf.json` with kernel normalization and `createConfigNamespaceApi().patch`. Use `local.json` for growing ID maps, session state, usage or reading history and plugin runtime data. Neither syncs. Config export includes `conf.json`.
- Read `window.siyuan.storage` and persist changes with `setStorageVal` in [compatibility.ts](app/src/protyle/util/compatibility.ts). Never use `localStorage` directly or rely on browser storage events.

### Platform identification

- Use `applyPlatformClasses()` for frontend OS classes. Reserve `body--win32` and `body--win32-browser` for existing third-party themes.
- Use root `data-frontend` for UI form in CSS. Reserve `data-backend` for third-party JavaScript. Identify the frontend OS independently of the kernel host.

### Generated artifacts and companion repositories

- Regenerate artifacts from source, including bundled binaries, build outputs and generated declarations. Build `lute.min.js` with GopherJS in the verified `88250/lute` checkout and copy it to `app/stage/protyle/js/lute/`.
- Verify companion repositories, paths, branches, baselines and local changes under their own rules. Get authorization before creating or downloading missing checkouts. Complete independent work when blocked.
- Exclude temporary `kernel/go.mod` replacements for local testing from commits. Preserve permanent replacements.
- Sync `app/src/types/` and other plugin-public TypeScript declarations or constants with Petal in the same task. Add an unreleased `petal/CHANGELOG.md` entry before committing Petal changes.
- Keep Petal's README to its title and `plugin-sample` link. Document API behavior and lifecycle in declarations and put examples in `plugin-sample`.

### API contracts

- Follow [API contracts](docs/API-CONTRACTS.md). Bind each kernel HTTP API route to a typed `kernel/apicontract/` contract via `contractHandler`. Remove both together. Never bypass typing with `any` or assertions. Preserve compatibility, response variants, authorization and encrypted notebook leases.
- Document behavior, defaults, constraints and compatibility in contract and Petal comments. Update affected English, Chinese and Japanese API reference entries. Add entries only on explicit request.
- For contracts and attribute-view capabilities, follow [generation and verification](docs/API-CONTRACTS.md#generation-and-verification), including Petal sync, frontend lint, `go test ./apicontract/...` in `kernel/` and applicable route and compatibility tests. Cover affected behavior with regression tests and verify discovery.

### Source headers

Follow [the header definitions and scope](scripts/license-header.mjs) for adding and removing SiYuan headers. Preserve third-party licenses and separate Go build constraints with blank lines. Run `node scripts/check-license-headers.mjs` before committing header changes.

## Language, guides and changelogs

### Localization and writing

- Use complete phrase keys and one translatable template per composed phrase. Translate UI text and punctuation together. Verify word order, spacing, punctuation and placeholders in every locale.
- Preserve the spelling and capitalization of the release labels `Alpha`, `Beta` and `RC` in all locales, including UI text and documentation, so they match GitHub releases and tags.
- In `app/appearance/langs/*.json`, follow `en.json`. Add keys at the top of each object, append `_kernel` entries with the next numeric key and indent with one tab per level. Translate all locales and run `python scripts/check-lang-keys.py`.
- Preserve `_kernel` Go argument positions, format verbs and literal `%%` from `en.json`. When reordering arguments, use explicit indexes like `%[4]s` and `%[3]d`.
- Use locale-appropriate punctuation and three ASCII periods for ellipses. Omit final periods and their equivalents in setting descriptions and user-facing errors. Keep punctuation between sentences. Use `ld246.com` in `zh-CN.json` and `liuyun.io` in other locales.
- In every locale, start switch descriptions with localized “when enabled” (`启用后` in Simplified Chinese, `啟用後` in Traditional Chinese) followed directly by the effect without a comma.
- In Traditional Chinese use `區塊`, `個區塊`, `區塊引用` and `引述區塊`. Preserve unrelated terms such as `分塊` and `覈取方塊`.
- Separate navigation levels with ` - `. Keep Markdown paragraphs, list items and table rows on single lines. Preserve relevant warnings and place instructions by their control or guide section. See the [documentation index and writing conventions](docs/README.md) for developer docs.

### Bundled guides

- For feature changes, update guides only for outdated instructions or new workflows needing explanation. When editing, enumerate `app/guide/` and align English, Simplified Chinese, Traditional Chinese, Japanese and Russian using [`Constants.HELP_PATH`](app/src/constants.ts).
- Explain tasks plainly in the relevant section's tone. Include prerequisites, non-obvious steps, limitations and relevant platform differences. Preserve warnings about irreversible actions and data loss. Skip obvious details, implementation notes and changelog prose.
- Follow the [`.sy` format](docs/SY-FORMAT.md). Preserve existing IDs, give new blocks fresh IDs and validate edited JSON.
- Omit final periods from list items. Punctuate prose, headings, labels, standalone links and technical syntax naturally.
- Use one `NodeTextMark` with `TextMarkType: "kbd"` per UI path level and `NodeText` for separators. Separate paths from prose with one ASCII space except at block boundaries, after full-width punctuation or before punctuation.

### Changelogs

Generate issue and PR lists with tooling and align unreleased prose with the code. Revise released notes only on explicit request, updating translations and published copies together.

## External communication

Use the user's language in chat. Make published messages stand alone with verified links and references.

### GitHub

- Security reviews and vulnerability reports must follow the scope, exclusions, exceptions, and disclosure process in the [security policy](.github/SECURITY.md).
- Verify issue and PR destinations independently. Follow other repositories' own templates. Fork contributors use the [issue forms](.github/ISSUE_TEMPLATE), choosing Feature Request for documentation or workflow suggestions.
- File issues for SiYuan-maintained dependencies in `siyuan-note/siyuan`. Implement and test changes in the dependency repository and link commits or PRs back. Obtain authorization before moving an issue.
- Use plain English issue and PR titles. State bug symptoms objectively. Describe the final change in PR titles. Prefer `Improve ...` for improvements and `Support ...` for new capabilities.
- For SiYuan maintainer issues, write a Chinese body starting with a Chinese title. Cover the problem, evidence, compatibility decisions and acceptance criteria. When renaming an issue, prepend its old title and a blank line to the body.
- Reply in Chinese and the discussion language if different. Put English first in English–Chinese replies. Include relevant conclusions and evidence.
- Apply authorized labels where supported.
