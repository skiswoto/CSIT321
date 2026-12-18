# Code guide

How the code works, written for team members who did not write it. Each section covers one part of the system: what it does, how data moves through it, and why it was built that way.

## Frontend prototype (`frontend/`)

Owner for walkthroughs: Yarzar (frontend flow and user journey). Yee Ren should also know the findings part, since findings and recommendations are their code area.

### What it does

The frontend is the website a developer uses to submit their app and read the results. It runs in one of two modes: demonstration data (`npm run dev`), with a banner on every page saying so, or the real backend (`npm run dev:real`).

Its pages (Nicholas's redesign, merged in PR #19):

| Page | Address | File |
|---|---|---|
| Overview | `/` | `src/pages/DashboardPage.tsx` |
| New assessment (upload) | `/new` | `src/pages/UploadPage.tsx` |
| Assessments | `/assessments` | `src/pages/AssessmentsPage.tsx` |
| Findings across assessments | `/findings` | `src/pages/FindingsPage.tsx` |
| Reports | `/reports` | `src/pages/ReportsPage.tsx` |
| Guide | `/guide` | `src/pages/GuidePage.tsx` |
| Job (progress, then report) | `/jobs/<job id>` | `src/pages/JobPage.tsx` |

`src/App.tsx` connects each address to its page; `src/components/Shell.tsx` draws the navigation around them, and `src/context/Workspace.tsx` holds the job list the pages share. Each job has its own address, so a report can be bookmarked or shared. The steps below describe the upload and job pages, which carry the main flow.

### The user journey

1. On the upload page the user picks an APK, can add a source .zip, and ticks "I own this app or am authorised to test it". The page states the accepted formats and the size limit before anything is chosen (FR-SUB-07). "Start analysis" stays greyed out until an APK is chosen and the box is ticked (FR-SUB-02). Pressing it calls `createJob`. If the file is rejected, the page shows the specific reason and the user can try again; no job is created (FR-SUB-08).
2. If the file is accepted, the app opens the job page. While the job runs, the page asks for its status every two seconds (this is called polling, PRD 6.2) and shows the seven stages: Submit and validate, Static inspection, Environment setup, Runtime tests, Timing analysis, Findings and recommendations, Report. Each stage shows its state, how long it has been running or how long it took, and any reason (FR-RPT-01). In the prototype each stage takes two seconds.
3. When the job reaches a final state (SUCCESS, PARTIAL or FAILED), the same page loads the report and shows it instead of the progress view. Stages 6 and 7 always run (PRD 5.1.5), so even a failed job has a report that says what went wrong.

Three demonstration jobs always exist, one for each final state (PRD 8.6). The upload page links to them:

| Job | Final state | What it shows |
|---|---|---|
| `job_0001` | SUCCESS | Every stage ran: static findings plus a timing finding (T-02) |
| `job_0002` | PARTIAL | Stages 3 to 5 not performed because no emulator was available. Only static findings; SB-11 stays as needing dynamic confirmation |
| `job_0003` | FAILED | Stage 2 failed because the APK could not be parsed. Stages 3 to 5 not performed. Every static rule is INCONCLUSIVE, never NOT_DETECTED (FR-FND-02) |

### Where the data comes from

The pages import their data functions from `src/api/index.ts` and never build data themselves. That file picks one of two modules with the same functions:

- `src/api/mockApi.ts`: demonstration data, kept in the browser. Used by `npm run dev`.
- `src/api/realApi.ts`: `fetch()` calls to the backend. Used by `npm run dev:real`, which loads `.env.real` (`VITE_API_MODE=real`).

| Function | Endpoint |
|---|---|
| `createJob` | `POST /api/jobs` |
| `getJob` | `GET /api/jobs/{job_id}` |
| `getReport` | `GET /api/jobs/{job_id}/report` |
| `listJobs` | `GET /api/jobs` |
| `deleteJob` | `DELETE /api/jobs/{job_id}` |

The Vite dev server forwards every `/api` request to the backend on port 8000 (`vite.config.ts`), so the page and the API look like one site to the browser and no CORS set-up is needed. Start the backend first.

The rest of this section describes the mock module, which still drives the demonstration mode.

`createJob` makes the first checks the real API will make, each with its own message: the authorisation box must be ticked, an `.aab` bundle or a split APK set is turned away with a message saying what to upload instead, the file must be an `.apk` under the size limit (100 MB, provisional), and the source must be a `.zip`. The request carries only the APK, the optional source and the authorisation, as PRD 6.3 lists. The real API also checks the file's content and archive safety (PRD 5.1.1).

`getJob` returns a demonstration job's stored stages, or works out an uploaded job's stages from how long ago it was created. `getReport` refuses while a job is still running.

### The data shape

`src/api/types.ts` describes every piece of data. The findings part follows PRD 5.1.4 field for field. TypeScript checks the code against these types, so if a page reads a field that does not exist, the build fails.

**Jobs and stages.** A job and each of its seven stages have one of the six states in PRD 5.1.5: PENDING, RUNNING, SUCCESS, PARTIAL, FAILED, SKIPPED. A stage can also carry a `reason` (why it was skipped, failed or partial) and `started_at` and `ended_at` times (PRD 6.3). Skipped stages have no times.

**The report** holds:

- `status`: the job's final state.
- `apk`: the APK hash, the source hash when source was uploaded, the input type (APK only, or APK and source), and the package name, version and SDK levels. Those last four are `null` when the APK could not be read.
- `environment`: the emulator details, or `null` when stage 3 did not run.
- `stages`: the seven stages, in the same shape as `getJob` returns.
- `analysis_limits`: obfuscation, native libraries and code loaded at runtime, or `null` when the APK could not be read.
- `findings`, `summary` and `remediations` (below).

**Each finding** has:

- `rule_id` and `title`: which check produced it, for example SB-02.
- `status`: what the check concluded. DETECTED (found it), NOT_DETECTED (ran fully, found nothing), INCONCLUSIVE (could not finish, with a reason), NEEDS_DYNAMIC_CONFIRMATION (a static candidate that only a runtime test can settle) or NOT_APPLICABLE (does not apply to this app).
- `validation_level`: how far the evidence has been verified (Potential, Needs validation, Confirmed, Not assessed).
- `severity` (only when DETECTED) and `confidence`, kept separate on purpose: severity is how bad the issue would be if real, confidence is how strong the evidence is.
- `technique`: static, dynamic or inferred, so a static guess is never shown as a measurement.
- `evidence`, `affected_component`, `impact`, and `reason` with `next_step` when a check could not conclude.
- `remediation_id`, which points to a fix template, and the tool and rule-set versions so a result can be reproduced.

Evidence has two shapes: code evidence (file, method, snippet) for static rules, and timing evidence (interval, samples, mean difference, effect size, p-value, test) for timing tests. `isTimingEvidence` tells them apart. The timing fields are a placeholder; see open points below.

Two parts of a report are added when the report is built, not stored with the findings (decisions T15 and T16, PRD 5.1.4 "Report-level fields"):

- `summary`: counts of findings by severity (DETECTED only), by status and by technique. The backend works these out, so the screen and the JSON export always show the same numbers. The page only displays them.
- `remediations`: the fix templates that this report's findings point to, keyed by `remediation_id`. A finding carries only the ID, for example `REM-02`; the page looks the text up in the report. A report is therefore complete on its own, including when exported.

In the prototype, `getReport` in `mockApi.ts` adds both, standing in for the backend.

**Fix templates** (`src/api/remediations.ts`) have the four parts FR-FND-11 asks for: an explanation, a secure pattern (a short code sketch), a documentation reference and a re-test step. The OWASP MASVS reference lives in the template, not on the finding (PRD 7.5). The re-test steps come from the PRD 5.1.4 remediation table. The explanations and secure patterns were drafted with AI assistance, so each template has `ai_assisted: true` and `reviewed: false`, and the page labels them "Draft written with AI assistance. Not yet reviewed by the team." When a team member has checked a template, set `reviewed` to `true`.

**Mock data** lives in `src/api/mockReports.ts`. The SUCCESS report is written out in full, with nine findings chosen so the UI has to handle every status and several severities. The PARTIAL and FAILED reports are built from it: the PARTIAL one keeps only the static findings, and the FAILED one turns every static rule into an INCONCLUSIVE "could not run" finding. A small `timeline` helper turns a list of stages and durations into stages with start and end times.

### The report (`src/components/report/`)

The report has the four tabs named in PRD 6.2 and 7.5.

- `ReportView.tsx`: the title, the Export JSON and Print buttons, a notice for PARTIAL and FAILED jobs naming what did not run and why, the severity summary row and the tabs. Export JSON saves the same report object the page shows (FR-RPT-10). All four tab panels are drawn; the inactive ones are hidden on screen but shown when printing, so "Save as PDF" gives the whole report.
- `SummaryTab.tsx`: report sections A, C, D, G and H from PRD 5.1.5. Assessment information (job, date, app and version, input type, hashes, status); the findings summary by status and technique; coverage, as a table of every static rule with its result plus the state and reason of stages 3 to 5 (FR-RPT-03); the limitations; and the conclusion.
- `reportText.ts`: writes the limitations and conclusion from the report data. Limitations list any stage that was skipped, failed or partial (neighbouring stages with the same reason are grouped into one line), the app's analysis limits, the emulator timing warning when timing ran, and the fixed limits from CONTEXT. The conclusion says what was assessed, what was found and what is still uncertain. A failed job's conclusion says the report says nothing about how secure the app is. It never says an app is secure (FR-FND-12).
- `FindingsTab.tsx`: the findings list with filters for severity, status and technique and a choice of sort order (FR-RPT-07). Clicking a finding's title opens its full detail below the list (FR-FND-01 to 08). When printing, the list and filters are hidden and every finding is shown in full instead.
- `TimingTab.tsx`: each timing test with its measured interval and numbers, under a statement that emulator timing is not hardware timing and that a difference is not proof of a vulnerability. When no timing ran, it says why, using the timing stage's reason.
- `RunDetailsTab.tsx`: the test environment (report section B), tool and rule-set versions, the limits found in the app and the seven stages with their times.

### Reusable pieces (`src/components/`)

- `DemoBanner.tsx`: the banner on every page and the "Demonstration data" label on the report title (FR-RPT-06).
- `StageList.tsx`: the seven stages with their state, worded as PRD 5.1.5 and 8.3 say to show them (for example SKIPPED is shown as "Not performed"), plus each stage's time and reason. A running stage shows how long it has run so far; this updates on each poll.
- `SeverityBadge.tsx`: the filled severity badge and the outlined status badge.
- `FindingCard.tsx`: one finding with its evidence, impact, reason, the four-part fix and the AI-assisted label. Timing findings carry the same warning as the Timing tab.
- `labels.ts`: readable names and sort orders for stages, states, statuses, techniques and severities, kept in one place so every screen uses the same words.

### Design choices

- **One data module.** Swapping demonstration data for the real backend touches one file.
- **Types match PRD 5.1.4 exactly.** The mock data is shaped like the real backend's future output, so the pages can be reused rather than rebuilt.
- **The backend counts, the page displays.** Counts and fix templates arrive in the report, so the frontend holds no analysis logic (PRD 6.2) and exports match the screen (FR-RPT-10). The limitations and conclusion text is worded on the page from report data only; it never decides a finding.
- **A failed job still gets a report.** Stages 6 and 7 always run, so the developer always learns what was and was not tested (PRD 5.1.5, 7.6).
- **The job page is keyed by job ID.** `JobPage` gives each job its own copy of the view, so opening another job's address starts clean.
- **React Router and plain CSS, no UI library** (decision T11). Fewer things to learn and explain.

### Open points

- **Summary shape.** `summary` counts by severity, status and technique, as FR-FND-10 asks and PRD 5.1.4 "Report-level fields" now shows. Yi Hong still has to confirm it (TODO in `types.ts`).
- **Report fields not yet in the PRD example.** The code adds `status`, `apk.version_name`, `apk.input_type`, `apk.source_sha256` and stage `started_at`/`ended_at` to the report, and uses the same list of seven stages (with `state`) as `GET /api/jobs/{id}`. The PRD 5.1.4 example still keys stages by name with a `status` field. Shawn is to update the example.
- **Limitations and conclusion wording.** Worked out on the page for now. If the backend should own this text, so that the JSON export carries it too, it moves into the report.
- **Timing evidence fields.** The current fields are a placeholder. They cover less than FR-DYN-08 and FR-DYN-09 ask for (per-condition summaries, a confidence interval, a multiple-comparison correction), and FR-RPT-08's distribution chart, kept-trial count and detection floor are not shown yet. To be settled with Nicholas after the runtime spike.
- **Template text review.** The explanations and secure patterns in `remediations.ts` need a team member's review (FR-FND-11).
- **Job IDs.** Mock IDs are sequential (`job_0001`). The real API needs unguessable IDs (NFR-SEC-04).

### Limits of the prototype

- Jobs you create disappear when the page is refreshed, because they are only held in memory.
- Every uploaded job ends as SUCCESS and shows the demonstration report.
- The upload checks look only at file names and size, not file content.

## Static spike (`analysis/spikes/`) and Bio-V (`testapps/bio-v/`)

Owner for walkthroughs: Yi Hong (static analysis module). This is spike code: it answers a feasibility question for PRD 7.2 and 12.7, and the real static module in Increment 1 reuses what worked.

### What it does

`find_prompt.py` takes an APK and prints JSON listing every call to a biometric `authenticate()` method made by the app's own code. For each call it gives the calling method, whether a CryptoObject is passed (SB-02 fires if not), the screen it belongs to (an Activity, or a Fragment and the Activity that hosts it), and the chains of calls that lead to it from something Android runs: a lifecycle method such as `onCreate` or `onViewCreated`, or a user action such as a click or a settings toggle. It also lists each Activity's launcher, exported and deep-link facts from the manifest. Layer 1 of reaching the prompt (PRD 7.3) needs exactly these facts.

Bio-V is the controlled test app that gives the right answers to check against. Its README lists which screen plants which weakness.

### How data flows

1. androguard loads the APK and builds a cross-reference graph: for every method, who calls it.
2. `read_activities` reads the manifest.
3. `find_prompt_calls` looks up the `authenticate` methods on four known classes (androidx and framework BiometricPrompt, and the two deprecated FingerprintManager classes) and lists their callers. Callers inside library packages (`androidx/`, `android/`, `kotlin/` and so on) are the libraries calling each other and are skipped.
4. The method's descriptor (its parameter list) shows whether a CryptoObject is passed.
5. `trace_callers` walks backwards from the caller, breadth first, up to 16 steps. `callers_of` decides each step back:
   - normally, the methods that call this one, including calls made through a parent class (`parent_versions`), since `slide.onNotFinishedError()` on a base class is recorded against the base class;
   - if nothing calls it and it belongs to a lambda, listener or coroutine class (its name has a `$`), Android or a library runs it, so the trace jumps to where that object is created (`creators_of`).

   A chain stops at a known lifecycle or user-action method. A chain that ends anywhere else is reported as `other`, so nothing is hidden.
6. `find_screen` takes the classes along the chains, nearest to the call first, and returns the first that is a manifest Activity or extends a Fragment class. For a Fragment it also looks for the Activity that creates it.

### Key design choices

- **Matching on names, not guesses.** Every result comes from the call graph and the manifest, so the same APK always gives the same output.
- **No special cases for Kotlin.** Click lambdas, coroutines and ViewModel flows all compile to small classes whose methods Android or a library calls. One rule, "jump to where the object was created", handles all of them.
- **Unknown endings are shown, not dropped.** A chain the script cannot classify is reported as `other` with its full path, so a reviewer can see where it stopped.
- **Two builds of Bio-V.** `debug` is the normal input. `minified` is non-debuggable and R8-renamed, to see where name matching breaks.
- **A fixed Bio-V.** The `fixed/` module is the same app with the recommended fixes for SB-02, SB-04 and SB-08 applied, so a re-scan shows those findings clear. Its README has the table of what changed.

### Results (4 November)

Run on Bio-V and on debug builds of two open-source apps built from source (details in `analysis/spikes/README.md`). The expected answers came from reading each app's source.

| App | Call | CryptoObject | Screen | Trigger | Matches source |
|---|---|---|---|---|---|
| Bio-V | `LaunchPromptActivity.showPrompt` | no (SB-02) | `LaunchPromptActivity` | `onCreate` | yes |
| Bio-V | `CryptoPromptActivity.showPrompt` | yes | `CryptoPromptActivity` | button click | yes |
| Aegis 3.4.3 | `AuthActivity.showBiometricPrompt` | yes | `AuthActivity` | `onResume`, two button clicks | yes |
| Aegis 3.4.3 | `BiometricSlotInitializer.authenticate` (helper) | yes | `SecurityPreferencesFragment` | settings toggle; intro Next button | yes; host Activity not found |
| KeePassDX 4.5.8 | `CheckDeviceCredentialDialogFragment.onCreate` | no (SB-02) | that dialog Fragment | `onCreate` | yes; host Activity not found |
| KeePassDX 4.5.8 | `DeviceUnlockFragment.openPrompt` (coroutine) | yes | `DeviceUnlockFragment` in `MainCredentialActivity` | `onViewCreated`, through a ViewModel flow | yes |

- Time and memory: Bio-V 4 s; Aegis 17 s and about 2.3 GB; KeePassDX 12 s and about 1.8 GB. Memory matters for how many jobs a worker can run at once.
- Obfuscated Bio-V: androidx's `BiometricPrompt` is renamed (`y5`), so the app's calls are missed, and the library's own calls to the framework API look like app calls, including a spurious FingerprintManager hit. This needs SB-12 to detect renaming and mark rules INCONCLUSIVE.

### Open points

- **Fragment hosts.** Fragments created from a settings XML file or a helper class have no host Activity in the output. Reading preference and navigation XML would close most of this.
- **SB-02 needs context.** KeePassDX's dialog asks for a fingerprint only to confirm the user before a passkey is used; no key is unlocked, so a missing CryptoObject may be acceptable there. To raise with Yi Hong for the rule's wording and severity.
- **The library filter uses package prefixes.** It fails once libraries are renamed, and it does not know third-party biometric libraries (SB-10's list could feed it).
- **Cross-platform apps** (Flutter, React Native, .NET) keep their logic outside the Java bytecode, so only the bridge code is visible. Not yet tried.

## Static checks (`backend/rules/`) and fix advice (`remediation/`)

Owners for walkthroughs: Yi Hong (the checks), Yee Ren (the fix advice). Shawn owns `registry.py` and `common.py`; teammates add check files and template entries through pull requests.

### What it does

Each file in `backend/rules/` is one static check. A check takes androguard's two objects for an APK, `apk` (the manifest and permissions) and `dx` (the call graph), and returns a list of results, each `{rule_id, status, location, evidence}`. `backend/rules/README.md` is the full contract. `remediation/templates.yaml` holds the fix advice for each rule ID: title, severity, explanation, fix, code example and source.

### How data flows

1. The engine (not written yet) loads the APK with androguard once.
2. `registry.run_checks(apk, dx)` calls `check` on every module in `CHECKS`, in order, and joins their results into one list. A check that raises an error gets one INCONCLUSIVE result instead of stopping the others, and the count of errors comes back with the results.
3. The engine will turn each result into a PRD 5.1.4 finding: it adds the title and severity from `templates.yaml`, and sets NOT_APPLICABLE on SB-02 onwards when SB-01 finds no biometrics.

So a check only decides what it saw; how serious it is and what to do about it live in the template. Severity can then change without touching code.

### SB-01 (`biometric_used.py`), the worked example

- Looks up the `authenticate` methods of the four classes in `common.PROMPT_CLASSES` (androidx and framework BiometricPrompt, FingerprintManager and FingerprintManagerCompat) and lists the app methods that call them. `common.app_calls_to` drops callers in library packages, since androidx's BiometricPrompt calls the framework one itself.
- One DETECTED result per call, located at the calling method.
- No call, but the manifest asks for USE_BIOMETRIC or USE_FINGERPRINT: INCONCLUSIVE, because the call may be obfuscated, native or in a third-party SDK. Saying NOT_DETECTED there would claim more than the check saw (FR-FND-02).
- Neither: one NOT_DETECTED result.

### Helpers for the manifest and the screen behind the prompt (`common.py`)

- `read_activities(apk)` lists every Activity in the manifest with `launcher` and `exported`. An Activity with an intent filter and no `android:exported` attribute counts as exported, as it is before Android 12. Moved from the spike, without the deep-link field.
- `opened_after_success(dx)` finds the screens the app opens once biometric authentication succeeds. It looks inside each `onAuthenticationSucceeded` in the app's own code for class references (`const-class`), which is how `Intent(this, SecretActivity::class.java)` compiles. It returns each class with the callback that refers to it. A screen opened through a helper method, or by a class name in a string, is missed, so the exported-screen check reports INCONCLUSIVE when nothing is found rather than claiming the app is safe.

### SB-02 (`crypto_object.py`) and SB-04 (`weak_authenticator.py`)

- **SB-02, No CryptoObject binding.** For each `authenticate()` call, the method's descriptor (its parameter list) shows whether a CryptoObject is passed. A BiometricPrompt call without one is DETECTED at its calling method. FingerprintManager's `authenticate()` always has a CryptoObject parameter, which may be `null`; telling a null apart needs the argument's value, so those calls are INCONCLUSIVE rather than wrongly passed. No call at all is INCONCLUSIVE too (when SB-01 found no biometrics, stage 6 makes it NOT_APPLICABLE instead).
- **SB-04, Weak authenticator or fallback.** Finds calls to `setAllowedAuthenticators` and the deprecated `setDeviceCredentialAllowed` on both PromptInfo builders, and reads the value passed with `common.constant_arguments`. A value with all the BIOMETRIC_WEAK bits (0x00FF) or the DEVICE_CREDENTIAL bit (0x8000) is DETECTED; `setDeviceCredentialAllowed(true)` is DETECTED; a value that is not a readable constant is INCONCLUSIVE.
- **`constant_arguments` (common.py)** splits the call's register list and walks back from the call to the last instruction that wrote the argument's register. If that is a `const` instruction, its number is the value; anything else (a method result, a field) gives None. It steps over instructions that only read the register, such as `if-eqz`, but does not follow jumps, so a constant set on another branch is reported as unknown, never guessed.

Results on 5 December, matching each app's source: Bio-V debug, SB-02 DETECTED at `LaunchPromptActivity.showPrompt`, SB-04 not detected. Aegis 3.4.3, both not detected (both calls bind a CryptoObject). KeePassDX 4.5.8, SB-02 DETECTED at the passkey dialog (the open context question, T44) and SB-04 DETECTED twice (0x80FF and 0x8000).

Open points: when an app sets no authenticators and passes no CryptoObject, androidx defaults to BIOMETRIC_WEAK; SB-04 reports only explicit settings, as PRD 5.1.2 specifies, so this case is not flagged (raise with Yi Hong). FingerprintManager's null CryptoObject could be found the same way as SB-04's constants.

### Teammate stubs

- `exported_screen.py` (SB-08, Post-authentication component reachable without authentication): combines the two helpers above: it reports DETECTED for each exported screen that a success callback opens. Written by Yarzar and registered.
- `old_fingerprint_api.py` (SB-13, Old fingerprint API in use): reports DETECTED for each call from the app's code to FingerprintManager or FingerprintManagerCompat `authenticate()`, NOT_DETECTED when the app only uses BiometricPrompt or has no biometric code at all, and INCONCLUSIVE when no `authenticate()` call of either kind is found but the manifest declares `USE_FINGERPRINT`. A BiometricPrompt call settles it as NOT_DETECTED even when that permission is present, because the androidx biometric library adds it to every app's merged manifest. SB-13 is a new ID; see Open points.

Both sets of skipped tests were checked against throwaway implementations, so they can be made to pass as written.

### Tests (`tests/`)

- `tests/fakes.py` has small stand-ins for androguard's objects (`FakeApk`, `FakeAnalysis`). `FakeAnalysis.add_call(caller_class, caller_method, target_class, target_method)` records one call; `add_success_callback(callback_class, opens=[...])` records a success callback that opens screens. `FakeApk(activities=[(".Main", True), ...])` builds a real manifest element (with lxml, as androguard uses), the first Activity being the launcher.
- `test_common.py` tests the shared helpers, including on the real Bio-V APK when it is built. This lets the check tests run on GitHub, where no APKs are stored.
- `test_biometric_used.py` also runs SB-01 on the real Bio-V debug APK when it has been built locally; on GitHub that test is skipped.
- `test_templates.py` fails if any template is missing a field, has an unknown severity, has a key that is not a rule ID, or contains an em dash.
- `.github/workflows/tests.yml` runs `pytest` on every pull request; `main` accepts a merge only when it passes.

### Key design choices

- **Plug-in checks.** A teammate adds a file and a test; Shawn adds one line to `registry.py`. Nobody else edits the engine, and a half-written check cannot run by accident.
- **Checks never set severity.** It belongs in the template, so changing a severity (for example SB-02 when no key is guarded, an open question) is a one-line YAML edit.
- **Fakes rather than stored APKs.** APKs are never committed, so unit tests describe the call graph directly. The real-APK test guards against the fakes drifting from androguard.

### Open points

- SB-13 is not in the PRD catalogue. PRD 5.1.2 covers the deprecated fingerprint API inside SB-01; the separate check and its ID are logged as a change (DECISIONS T46).
- `FingerprintManager.authenticate()` always has a CryptoObject parameter, even when the app passes `null`, so a CryptoObject check that reads only the parameter list (as the spike does) wrongly passes these calls. The Bio-V legacy variant will expose this.
- The template fields differ from the frontend's `Remediation` shape (`explanation`, `secure_pattern`, `reference`, `retest`, `ai_assisted`, `reviewed`; `frontend/src/api/types.ts`). The engine will need a mapping, and `retest` and the AI-assisted flags (FR-FND-11) have no field yet.

## Backend: API, orchestrator and stages (`backend/`)

Owner: Shawn. This is the December demo path: upload, validate, static inspection, findings and report, with stages 3 to 5 returning Not performed.

### What it does

The developer uploads an APK through `POST /api/jobs`. If the upload passes the checks, a job is created and runs in the background through the seven stages. The frontend polls `GET /api/jobs/{id}` for progress and, once the job has a final state, fetches `GET /api/jobs/{id}/report`. Shapes are in `docs/api_contract.md`.

### How data flows

1. `app.py` checks the form fields (`validation.check_names`), saves the APK into `data/jobs/<job_id>/` while counting its size, and checks the zip without extracting it (`validation.check_apk`: entry count, expanded size, compression ratio, paths, a manifest and a `classes.dex`). Any failure returns 400 with a plain reason and deletes the folder, so a rejected upload creates no job.
2. `store.create_job` adds the job and seven PENDING stages to SQLite, and `runner.submit` hands the job to a single background worker thread.
3. `pipeline.run_job` runs the stages in order. Each stage is `run(job) -> StageResult(state, reason, output)` and talks to the others only through JSON files in the job folder (`job.py` names them):
   - **1 `stages/submit.py`**: hashes, package, version, SDK levels and build type from the manifest → `apk_info.json`. FAILED if androguard cannot read the manifest.
   - **2 `stages/static.py`**: loads the APK once with androguard, runs the registry, and works out the analysis limits (native libraries, dynamic class loading, and a provisional obfuscation measure: the share of one- or two-letter class names) → `static_result.json`.
   - **3 to 5 `stages/runtime.py`**: SKIPPED with the most specific reason: no biometric API, a release-like build, or runtime tests not available in this version.
   - **6 `stages/findings.py`**: one finding per rule in the PRD 5.1.4 shape, with title, severity, impact and fix taken from `remediation/templates.yaml` → `findings.json`, also saved in the `findings` table.
   - **7 `stages/report.py`**: app details, analysis limits, findings, summary counts and the fix templates used → `report.json`.
4. The report endpoint adds the job's live status and stage list to `report.json`, so the report and the progress view never disagree.
5. `DELETE /api/jobs/{id}` removes a finished job's rows (`store.delete_job`) and its folder, uploads included. A job that is still PENDING or RUNNING returns 409, because the worker may still be writing to its folder.

### Key design choices

- **Every job gets a report.** A stage runs only if the stages it needs succeeded; otherwise it is SKIPPED with a reason. Stages 6 and 7 need nothing, so they always run (DECISIONS T17). A stage after a skipped one takes the same reason, which lets the report show stages 3 to 5 as one limitation.
- **One finding per rule.** SB-01 can match several calls; they become one finding whose evidence lists every location. The frontend keys findings by rule ID, and PRD UC-32 asks for one record per rule.
- **SB-01 is the gate.** When it is NOT_DETECTED, every other rule is NOT_APPLICABLE (FR-STA-05). When SB-01 is INCONCLUSIVE the other rules keep their own results, because "no biometrics" was not established.
- **Template fields map onto the frontend's shape.** `explanation` (why it matters) becomes the finding's `impact`; `fix`, `code_example` and `source` become the remediation's `explanation`, `secure_pattern` and `reference`; `retest` is a standard sentence. The optional `ai_assisted` and `reviewed` flags drive the FR-FND-11 label.
- **Swappable parts are isolated.** SQLite is only touched in `store.py`, and the background worker is only in `runner.py`, so Increment 2's PostgreSQL and Redis/RQ change those two files.
- **One job at a time.** Static inspection can use about 2.3 GB per app, so the worker runs jobs one after another and the rest wait as PENDING.
- **A restart does not leave jobs hanging.** On start-up, jobs still PENDING or RUNNING end as FAILED with a reason.

### Tests

- `test_validation.py`: each rejection reason, including a zip bomb and a `../` path.
- `test_pipeline.py`: the orchestrator rules with stand-in stages.
- `test_findings.py`: grouping, templates, the SB-01 gate and inconclusive results.
- `test_api.py`: rejected uploads, a fake APK that fails stage 1 and still gets a report, deleting a job (and refusing while it runs), and Bio-V end to end when its APK is built locally.
- `conftest.py` gives each test an empty data folder and database.

### Open points

- No user accounts: job IDs are unguessable, which PRD A7 allows for the prototype; SEC-04's per-user access is not built.
- The obfuscation measure is provisional until SB-12; on obfuscated builds SB-01 still reports library internals as app calls (T31).
- SB-01's severity is Info; the PRD's "Medium if only the deprecated API is used" is not applied yet.
- The frontend reaches the backend through the Vite dev server's proxy, which suits the local demonstration. A deployed build would need the backend to serve the built frontend, or a CORS set-up.
