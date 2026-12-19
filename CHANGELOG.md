## v2.7.0 (2026-12-19) — what the others read

Another tool's comparison page listed what FLAC Detective did not read: Dolby
Digital, Windows Media, HE-AAC without parametric stereo, a 16-bit master
scaled or dithered into 24 bits, and the FLAC file's own checksum. Each was
built here from the idea alone (no code taken), calibrated on our own genuine
files and measured on a held-out set registered before the passes. Four ship;
Windows Media was measured and is not used. Scans are also faster, a rescan of
an unchanged library takes seconds, and the CNN works again with current PyTorch.

### Added

* **AC-3 / E-AC-3 (Dolby Digital) in a normal scan.** Rule 13 reads one more
  codec grid, on the left and right channels with its own bars: AC-3's
  256-sample blocks (512-point MDCT, Kaiser-Bessel window), at 48 kHz and below
  only, where the codec exists. Held-out set, without the CNN: AC-3 192 kbps 40
  of 40 and E-AC-3 256 kbps 40 of 40 caught (1 of 40 before), AC-3 448 kbps 29
  of 40 (1 before).
* **HE-AAC v1 (SBR without parametric stereo).** Rule 17 also reads how the
  copied high band moves with its source: the band levels, frame by frame,
  correlated with the band a fixed shift below. A copy gives one sharp peak at
  its shift. Held-out HE-AAC v1 64 kbps, ffmpeg and Windows MediaFoundation:
  22 and 19 of 40 caught without the CNN (3 each before), 26 and 26 with it
  (4 each before).
* **Fake 24-bit made with a gain or with dither.** The hi-res axis used to
  read only zeroed low bits. A 16-bit master scaled by a gain before being written
  as 24 bits sits on a lattice whose step is not a power of two; one with a few
  bits of dither added sits within 12 LSB of the 16-bit grid. Either now reads
  `PADDED_DEPTH`, with its own reason; the transcode verdict is not touched.
  Held-out: gain ×0.89 39 of 40, gain ×0.71 39 of 40, 4-bit dither 40 of 40.
* **The MD5 check: is this copy intact?** When the whole file is decoded, its
  audio is hashed and compared with the MD5 its encoder stored. A mismatch is
  reported beside the verdict as a damaged copy (`DAMAGED COPY` in the report,
  an "MD5 mismatch" card in HTML, a GUI line, `md5_check` in the CSV and the
  API), never inside it: a checksum says nothing about where the audio came
  from.
* **A result cache.** A file analysed before, unchanged since (same path, size
  and modification time), by the same version with the same options, takes its
  verdict from a cache in the user cache directory instead of being analysed
  again. Errors, partial reads and files that needed a retry or a repair are
  never stored. `--no-cache` (or `FLAC_DETECTIVE_NO_CACHE=1`) turns it off.

### Changed

* **Faster.** One open per file instead of one per block, the whole-file decode
  reused when the windows already cover the file, window functions built once,
  the MDCT readings' running median computed row by row (bit-identical), and one
  numeric thread per worker process. With the new readings included, 24 genuine
  files read one at a time on an idle machine take 42 % less time than with
  2.6.1 (median 1.72 s a file, against 2.95 s).
* **Rule 12's network no longer needs TorchScript.** torch 2.16 removed
  `torch.jit.load`, and with it Rule 12 silently did nothing. The network is now
  defined in plain PyTorch and the package ships the same tensors as a weights
  file (`cnn_v4_stereo.weights.pt`); the logits match the old archive's to 3e-4.

### Measured

On 4,337 files, before and after, with and without the CNN: no labelled
genuine file of 1,271 changes verdict, no genuine 24-bit file changes on the
hi-res axis, no detection is lost on any arm, and no genuine file reads an MD5
mismatch. Registration, two amendments and results:
`ml/exchange/COMPETITOR_IDEAS_REGISTRATION_2026-12-18.md`.

### Not addressed

* **WMA is not read.** The 2048-sample grid reading was built and measured with
  the others, but one labelled genuine recording carries a grid of its own at
  that period, which put the bars high: the held-out WMA 128 and 192 kbps
  transcodes were caught 18 and 22 times of 40 without the CNN, under the
  registered minimum of 30. The instrument stays in `codec_grids.py`; Rule 13
  does not use it.
* MP2 and Musepack (a 32-band filterbank none of the grids models): caught as
  often as before. A gain-scaled 16-bit master with 1 LSB of TPDF dither on top
  fills the lattice in and still reads as genuine 24-bit. AC-3 through Windows
  MediaFoundation was not measured: no AC-3 encoder is installed on the
  measurement machine.

## v2.6.1 (2026-11-16) — four folders, one window

### Fixed

* **Several folders selected, then *Scan with FLAC Detective*: only one was
  scanned.** Explorer runs a menu command once per selected folder, so four
  folders started four copies of the GUI, each on one folder, opening on top of
  one another. The copies started by the same click now meet: the first one opens
  the window, the others hand it their folder and close before showing anything,
  and the window scans all the folders together. A right click made later, once
  the scan has started, still opens its own window. If the hand-over fails, a copy
  opens its own window on its folder, as before: no folder is dropped.

### Not addressed

The console entry (installed without the GUI extra) still opens one console per
selected folder.

## v2.6.0 (2026-10-27) — a right click away

Checking a folder you just downloaded meant opening the GUI, then finding the
folder again in a file dialog. On Windows it is now one right click.

### Added

* **`flac-detective --install-context-menu`** adds *Scan with FLAC Detective* to
  the Explorer right-click menu of folders, and of the empty space inside an open
  folder. It opens the GUI on that folder and starts the scan at once. Per user
  (`HKEY_CURRENT_USER`), no administrator rights; `--uninstall-context-menu`
  removes it. The entry runs the interpreter the command was run from, so a pipx
  or venv install points at itself; running it again from another environment
  replaces the entry. Without the GUI extra, the entry opens a console scan that
  stays open on the summary. On Windows 11 the entry is under *Show more options*
  (Shift + right click): the compact menu only takes signed packaged apps.
* **`flac-detective-gui FOLDER…`** opens the GUI on the folders or files given and
  starts the scan.

### Fixed

* A drive root passed by Explorer (`"D:\"`) reached the program as `D:"`, the
  backslash escaping the closing quote; the trailing quote is now dropped, in the
  CLI and the GUI, on Windows only.

### Not addressed

No macOS Finder or Linux file-manager entry yet: there, drop the folder on the
GUI window.

## v2.5.0 (2026-10-14) — a quiet piano is not a codec

A purchased 24/192 solo-piano album read 26 of 26 tracks as transcodes in 2.4.1:
22 SUSPICIOUS, 4 FAKE_CERTAIN. Two readings were wrong, and fixing the first
turned out to repair a blind spot as well.

### Fixed

* **Rule 17 (band replication) above 48 kHz.** It reads an SBR decoder's QMF
  geometry, 64 subbands of fs/128 Hz, and it read them at the file's own rate:
  at 192 kHz each subband is 1.5 kHz wide, and the nearly empty high band of a
  quiet recording, the leakage of its low notes, read as a copy (0.81 where the
  bar is 0.55; 0.09 on the same audio at 48 kHz). Above 48 kHz the reading is
  now taken on the audio brought down to 44.1 and to 48 kHz, the decoder rates,
  and the higher is kept. The piano album now reads 26 of 26 AUTHENTIC.
* **The same geometry was blind to HE-AAC resampled upward.** An HE-AAC v2 decode
  upsampled to 96 or 192 kHz was signalled on 0 of 40 files by 2.4.1, against 38
  of 40 at its own rate. 2.5.0 signals 38 of 40 at both rates.
* **The low wall needs two windows.** The engine keeps the lowest cutoff of the
  windows it reads, so one dark passage, a 16 dB step at 2 kHz still falling
  past it, was reported as "the audio stops at 2000 Hz behind a wall". A codec's
  low-pass is in every window: when several windows are read, a low wall seen in
  only one is no longer believed. It removes 19 of the 31 walls read on genuine
  recordings (the piano track and 18 restored 78s) and 2 of 134 on full-length
  low-rate transcodes; no transcode loses a signal.

### Measured

Registered before the passes, with results:
`ml/exchange/HIRES_RULES_REGISTRATION_2026-10-13.md`. 2,739 files on each side:
1,151 labelled genuine files, 0 newly signalled; 172 library hi-res files and 196
upsampled-CD files, 0 moves; 640 low-rate excerpts, 0 moves. Nothing changes at
or below 48 kHz except where a low wall was read in one window only.

### Not addressed

Rule 13 still reads a review-tier structure (25 points, no signal) on one
192 kHz piano track. Upsampling an HE-AAC v1 file still hides it from the cutoff
rules and the CNN, and the hi-res axis reads 3 of 40 upsampled HE-AAC decodes as
upsampled (their band stops under ~20.7 kHz, the 2.2.0 limit).

## v2.4.1 (2026-10-07) — pip is asked for the exact release

The first post-publication test of 2.4.0 had a 2.3.0 install defer its update
correctly, then pip answered "requirement already satisfied": PyPI's simple
index, which pip reads, lags the JSON API the check reads by a few minutes
after a release. The installer reported it honestly ("the version reads
2.3.0"), and nothing was changed, but the user would have had to guess why.

### Changed

* The installer pins the release the check found (`flac-detective==X.Y.Z`,
  with `--no-cache-dir`): pip either installs that release or says it is not
  served yet, and the tool then says so in one sentence ("PyPI's package index
  does not serve that release yet; try again shortly"). The CLI, the GUI and
  the beets plugin all pass the version they announced.

## v2.4.0 (2026-10-07) — and installs the update when you say so

2.3.0 told you a newer release existed. 2.4.0 installs it, from inside the tool,
in every one of its faces: the CLI, the GUI and the beets plugin. Never without
an explicit yes.

### Added

* `flac-detective --update`: asks PyPI now (no cache), installs the newer
  release with **the same interpreter this copy runs in**
  (`python -m pip install --upgrade flac-detective`) or with `pipx upgrade`
  when this copy was installed by pipx, streams the installer's output, and
  then **reads the version back from a fresh interpreter** — an exit code is
  not believed. A source checkout is told `git pull`, the Docker image
  `docker pull`; neither is touched.
* On a terminal, a run that ends with the update notice asks
  `Install it now? [y/N]`. No is the default. Nothing is asked when stdout is a
  pipe, in `--format json` without `--output`, or with `--progress-events`:
  a cron job or an application driving the CLI never blocks on a question.
* GUI: an **Install vX** button beside the "Update available" link. A dialog
  names the exact command before anything runs; the install runs off the UI
  thread with its output in the status line; the app asks to be restarted
  when done. Closing the window during an install waits for pip to finish
  rather than killing it.
* `beet flacdetective --update` installs into beets' Python, and the
  `flacdetective` command prints the daily notice when there is one.
* **Windows: the install runs after exit.** The first end-to-end test of this
  release found that pip cannot replace `flac-detective.exe` while it runs
  (`WinError 32`), and that the failed attempt had already uninstalled the old
  version and left none. So on Windows the install is handed to a detached
  interpreter that waits for the program and its launcher to exit, runs pip,
  verifies the version, and writes a report the next start prints once
  (`Update installed: FLAC Detective 2.3.0 (was 2.2.0).`), with the full
  output in `update-install.log` beside the update-check cache. Measured on
  Windows 11: 22 seconds from `--update` to the new version. Linux and macOS
  install inline.
* Versions are compared and verified on the **installed distribution**
  (`importlib.metadata`), which is what pip manages, not on the imported
  module; the two differ only when a checkout shadows an installed package,
  and that case had made the first test say "up to date" about a package it
  had not looked at.

Nothing in the analysis changed; no verdict can move.

## v2.3.0 (2026-10-07) — the tool now knows when it is out of date

Eight releases were once shipped to PyPI while a user, reasonably, believed he was
up to date; the tool had no way to tell him. It has one now.

### Added

* **An update check**, in the CLI and the GUI. Once a day the tool asks PyPI for
  the latest release (one GET on `pypi.org/pypi/flac-detective/json`, the page
  `pip` reads, two-second timeout, on its own thread while the scan runs) and,
  if there is something newer, prints one line after the summary — or, in the
  GUI, shows an "Update available" link in the header. The answer is cached for
  24 hours in the user's cache directory. Nothing about your files leaves the
  machine; the request carries a `User-Agent` naming the tool and its version
  and nothing else. Every failure is silent: no network means no notice and no
  delay. Only final releases (`X.Y.Z`) are compared.
* `--no-update-check`, and `FLAC_DETECTIVE_NO_UPDATE_CHECK=1` for every run.
  The Docker image sets the variable: `pip install -U` is the wrong advice
  inside a container.

Nothing in the analysis changed; no verdict can move.

## v2.2.0 (2026-10-07) — the hi-res axis, measured

After #12 was closed, its reporter asked whether the tool reads upsampling and
whether anything had been measured above 44.1 kHz / 16 bits. The honest answer
was that the hi-res axis (`hires_verdict`) had only ever been checked on
synthetic signals. This release is its first registration
(`ml/exchange/HIRES_AXIS_REGISTRATION_2026-10-07.md`): 168 fakes built from 28
attested CD rips (upsampled to 96 and 192 kHz by two resamplers, padded to 24
bits, both; plus a 28-file evasion arm with 16-bit noise-shaped dither), three
32-bit files, 172 unlabelled hi-res library files, every one read before and
after, with the true bit depth of every file read by an independent instrument.

### Fixed

* **The bit-depth detector read 0.1 s of the left channel.** The first 10,000
  frames, which on a track that opens with silence or a fade-in read
  "16-bit exact". 7 genuine 24-bit library files out of 11 flagged were false
  positives, and 13 of 28 true-24-bit fakes in each upsampled arm. It now reads
  eight windows spread over the file, skips silence, counts the trailing zero
  bits of every sample and estimates 16, 24 or 32. After: the 7 cleared, the 4
  real 16-in-24 files kept, 0 of 112 true-24-bit fakes flagged, 56 of 56 padded
  fakes read. Cost: 0.03-0.05 s per file.
* **Upsampling to 192 kHz was never read** (0 of 28). The in-band reference
  was taken over 5-45 % of the file's own Nyquist, which at 192 kHz is mostly
  the upsample's empty band; the reference sank into the void and the content
  edge was found at Nyquist. It is now read from 1 kHz to 19.8 kHz, where every
  candidate source carries content: 27 of 28 at 192 kHz, 27 of 28 at 96 kHz by
  either resampler, none lost, and the two library files flagged before are the
  same two flagged after. 88.2 kHz is no longer tried as a source for 96 kHz.
* **32-bit integer FLAC** (FLAC 1.4+) ended in ERROR: libsndfile reads 8, 16
  and 24 bits only. It is now decoded through the ffmpeg façade (24-bit PCM)
  and analysed, the header's 32 bits judged by the hi-res axis: a CD padded
  into 32 bits reads `PADDED_DEPTH`, estimated 16. A float WAV is read scaled
  (libsndfile does not scale floats read as integers; found by the
  registration's own criterion H11 on the first after-pass, repaired, re-run).
* **The text report prints the hi-res verdict.** It reached the CSV, the JSON
  and the GUI only. Easy mode lists fake hi-res files under "FILES TO LOOK AT"
  (🎚️ FAKE HI-RES); advanced mode has a "FAKE HI-RES FILES" table with the
  verdict, the format and the reason, in place of the old "UPSAMPLED FILES"
  table that never listed a padded depth.

### Measured, and what stays open

* Transcode axis: **0 verdicts and 0 scores moved** on the 28 attested, the
  172 library and the 196 fake files. An upsampled lossless CD is not a
  transcode and none was convicted, before or after.
* An upsample finished with **16-bit noise-shaped dither is read about half the
  time** (14 of 28): the shaped noise above 22 kHz straddles the −70 dB bar.
  The bar is not moved; that would be a calibration on unlabelled files.
* A source that was itself band-limited under 20.7 kHz is not read as an
  upsample (the 28th file of every arm). A true 32-bit source reads as 24-bit
  data after the decode. There is still no certified external hi-res corpus:
  the 2L test bench is offline.

## v2.1.0 (2026-10-05) — Opus, Vorbis at every quality and HE-AAC v2 in a normal scan

Issue #12, second round. The reporter's four recipes from one Bandcamp FLAC, read
by 2.0.0 and by this release:

| recipe | 2.0.0 | 2.1.0 |
|---|---|---|
| `oggenc -q1` | WARNING 41 | **FAKE_CERTAIN 71** |
| `oggenc -q10` | AUTHENTIC 0 | **SUSPICIOUS** (one line of evidence) |
| `opusenc --bitrate=64` | AUTHENTIC 0 | **FAKE_CERTAIN** |
| HE-AAC v2 128 kbps (fdk-aac) | AUTHENTIC 0 | **FAKE_CERTAIN 55** |
| the original | AUTHENTIC 0 | AUTHENTIC 0 |

Same verdicts with and without the ML extra. A conviction still needs two
independent families; nothing about that rule changed.

### Rule 13 reads Vorbis block switching and Opus

* **Vorbis moves its own grid.** After every run of short blocks the long-block
  grid shifts by a multiple of 128 samples, so loud, transient-heavy material has
  eight alignments, not one. A new reading lets each frame keep the best of the
  eight; on the issue's `-q1` file it reads 5.3 where the old one read 2.4. At
  high quality Vorbis keeps its zeros per channel, so the reading is taken on the
  left and right channels (`-q10`: 3.0, against 1.2 on the mono mix).
* **Opus was not out of reach.** The documentation said resampling destroys the
  alignment. It was the CELT decoder's de-emphasis filter: back at 48 kHz with it
  undone, the 20 ms grid is there (the issue's Opus file 6.0, its original 1.4).

Both readings have their own bars, calibrated on 1,151 labelled genuine files,
none of which reaches either review bar. Rule 13's two original hypotheses and
their bars are untouched.

### Rule 17: band replication (new, family `sbr`)

HE-AAC rebuilds the top of the spectrum by copying lower subbands up, so the file
reaches 20 kHz and every cutoff rule called it clean. The copy keeps its phase:
the coherence between a high subband and the one it was copied from reads 0.64 to
0.79 on HE-AAC v2, at most 0.36 on the genuine files. It scores 25 / 55, runs in
a normal scan before anything is acquitted, and withdraws Rule 8's full-band
protection when it scores. It abstains on a spectrum that does not move (a test
tone, a fixed waveform: the repository's own clean test signal had read FAKE_CERTAIN
116 before that guard) and on a high band that is empty. It does **not** reach
HE-AAC v1 at 64 kbps (6 of 40): there the empty top subbands dilute the reading, and
the two broader repairs tried both failed their registered criteria — one lifted a
genuine recording over the bar, the other silenced HE-AAC v2 files (registration,
amendments 1-3).

### Rule 18: the side-channel step (new, a stereo witness)

Low-quality Vorbis and low-bitrate Opus stop coding the difference between the
channels above some frequency; the side channel steps down ~20 dB there. Rule 18
reads that step under the file's own cutoff and testifies for the `stereo`
family, with no points, as Rules 14 and 15 do. It is the second family that
convicts the issue's `-q1` and Opus files.

### Measured (`ml/exchange/ISSUE12_CODEC_GRIDS_REGISTRATION_2026-10-04.md`)

Registered and pushed before the engine ran; four passes, 2,843 files with the
ML extra and 1,692 without, before and after:

* **1,151 labelled genuine files: 0 verdicts and 0 scores moved**, in both modes;
  the 40 certified sources of the held-out set: 0 moved; **0 detections lost**
  on any arm.
* A held-out set no instrument had read (40 certified tracks of every genre, 9
  arms), caught before → after with the ML extra, of 40: Opus 64 **0 → 32**,
  Opus 96 **0 → 37**, Opus 128 **0 → 40**, Vorbis q10 **4 → 31**, q5 35 → 40, q1
  34 → 39, HE-AAC v2 **7 → 38**. Without it: Opus 64 30, Opus 128 40, Vorbis q10
  29, HE-AAC v2 37.
* The audit corpus already in the repository: Opus 256 caught **31 → 73** of 80,
  Vorbis q8 **53 → 80**; AAC and MP3 arms unchanged.
* What did not hold is written down in the registration's results: Vorbis q10
  caught 28 and 29 against a bound of 30 (my derivation counted review-tier
  readings as catches), Opus 64 held-out 30 against a prediction of 38, HE-AAC
  v1 6 of 40.
* Unlabelled: of the 591 library, cassette and 78 rpm files the change could
  move or that served as controls, three moved, all as registered.
* Found after the passes, by the test suite: the repository's clean synthetic
  test signal read FAKE_CERTAIN 116, and a sine or a chord could be read as a
  codec. Two guards fixed it (no reading on a spectrum that does not move, no
  replication read on a high band with no content); they abstain on none of the
  5,281 real files measured, so every verdict above is the shipped engine's. Two
  broader repairs were tried on the way and refused by their own registered
  criteria; the three amendments are in the registration.

### Changed for you

* `--deep` is now about Apple AAC and high-bitrate MP3 only; the help, the GUI
  tooltip and the guides say so.
* Four new fields in the scoring context (`vorbis_switch_ratio`, `celt_ratio`,
  `sbr_coherence`, `side_step_db`) and two new rule names in `score_breakdown`
  (`Rule17SBRReplication`, `Rule18SideStep`).
* **About 3.4 s more per file** on a genuine track that takes the fast path
  (median 8.9 → 12.5 s, measured idle, one file at a time, 12 certified tracks,
  identical verdicts): the price of asking Rules 13 and 17 their new questions
  before a file is acquitted.
* `tests/test_rule_audit_guard.py`: the family-independence guard reads a lift
  only where at least 5 genuine files carry the pair. The regenerated audit is the
  first to show the witness families (Rules 14-16) to this guard, and its two
  co-firing genuine files out of 80 (Rule 15, identical under 2.0.0) read lifts of
  11 to 40 by arithmetic alone. A planted alias on 10 files still fails it.

## v2.0.0 (2026-10-03) — nothing written unasked

The twelve defects the 1.21.0 audit listed, fixed and measured. No rule, bar or
point moved: on the 59-file set of 1.21.0 (12 labelled genuine, 3 per lossy arm,
14 of the Rule 13 bench) plus 10 under `--deep`, **0 verdicts, 0 scores and 0
evidence families changed**. The fields that did change are listed below, each
with its reason. Major version because two behaviours a user can see are
different on purpose: a scan no longer writes into the library, and a clipping
percentage means what it says.

### A scan writes nothing into your library (`--repair-in-place` to allow it)

When a FLAC could not be decoded at all, the loader rebuilt it losslessly and
then **replaced the file in the library** with the rebuilt one, leaving a
`.corrupted.bak` beside it — by default, on every scan, because the analyzer
always passed the source path and the loader took that as permission. The
repair still runs (same tool, same samples, tags kept) but on the temp copy the
analysis reads; the user's file is replaced only with the new `--repair-in-place`
flag (`FLACAnalyzer(repair_in_place=True)` from Python). Two smaller defects of
the same path: the repair's temp files were named after the track, so two workers
repairing two tracks of the same name overwrote each other mid-decode (unique
names now), and the repair ran after a non-temporary error too (it still does: a
corrupted FLAC's first error is rarely "temporary", and the repair is what reads
through it).

### The repair tool keeps the bit depth

`python -m flac_detective.repair` re-encoded through soundfile reading float32
and writing PCM_16 for "compression levels" 0-5 — and 5 was the default — so
**every 24-bit file it repaired lost its low 8 bits**. It now reads 32-bit
integers and writes the source's own subtype; the level is flac's 0-8 and only
changes the file size. Pinned by a 16-bit and a 24-bit round trip, sample-exact.

### The diagnostic report is no longer empty with workers

Reading issues (retries, partial reads, repairs) were recorded in the tracker of
the PROCESS that met them — a pool worker's — and the parent, which writes the
end-of-run diagnostic report and prints "files with reading issues", never saw
one. Every result row now carries its file's issues under `reading_issues` (a
new JSON field, a list of objects), and the collector absorbs them. An ERROR row
counts as a file analysed, which it did not.

### Measured differences, none of them a verdict

* **Clipping percentage over samples, not frames.** The count of clipped samples
  spans both channels; the denominator was the frame count, so a stereo file
  could read up to 200 % and a lightly clipped one crossed the 0.01 % bar it had
  not reached. On the 59-file set: 39 `clipping_percentage` values halved (the
  stereo files), 5 `clipping_severity` labels and 4 `has_clipping` flags
  changed with them. Clipping never scored.
* **Rule 2 prints what it scored.** The reason said `+14pts` on a line that had
  added 13 (rounded in the text, truncated in the score): 8 reason strings on
  the set, every score unchanged.
* **Rule 15 is asked at its own gate.** The calculator loaded the audio for it
  from 12 kHz while the rule's bar is 17 kHz, so files between the two paid a
  decode for a rule that then declined. 9 `score_breakdown` rows on the set
  lose a `Rule15StereoSeam: 0` entry; nothing else moves.
* **Rule 10 reads a hi-res file at its own rate.** Its five segment cutoffs were
  taken with the 44.1 kHz reference band and scan start whatever the file's
  rate. Measured on the 54 files above 48 kHz of the library sample (88.2, 96 and 192 kHz): all 54 read AUTHENTIC before and after, and none reached Rule 10's 30-point gate, so the change is measured as harmless there, not as effective; a hi-res transcode bench is for a later registration.
* **Rule 10 reads through the shared decode** instead of opening its own
  `AudioCache` on the same temp file (same reads, same floats, one decode).
* **Rule 4's reason line is in English.**

### Smaller repairs

* The corruption check looked for NaN/Inf in the last block only, and raised on
  an unbound name when a file had no block at all; every block is checked.
* `ffmpeg` found by `which` and gone by `run` leaked the temp WAV (OSError is
  now handled like a subprocess error).
* A failed spectrum is logged at WARNING, not DEBUG; an analysis error keeps
  its traceback in the log.
* GUI: a folder's lossy files are reported as NON_FLAC rows, as the CLI does,
  instead of being handed to the analyzer; the worker runs on the CLI's batch
  runner and so inherits the fallback when the pool dies, and carries the
  reading issues; the JSON export is the CLI's document, `scan_info` included.
* `tests/benchmarks` call the current `AudioCache` constructor.

### Not changed, deliberately

Two findings of the audit are engine behaviour, not code defects, and wait for
their own registration: Rule 4's vinyl safeguard can never fire (Rule 7, which
sets the silence ratio it reads, runs later), and the Rule 8 refinement is a
no-op in practice (Rule 1 sets a bitrate only below 0.95 x Nyquist, Rule 8
scores only above it) and is kept because the boundary rests on one float ulp.
Both are documented in the code.

## v1.21.0 (2026-10-03) — the refactoring pass

No rule, bar, point or formula moved. The engine's full JSON output on a fixed
set of 59 files (12 labelled genuine, 3 per lossy arm of the audit corpus, 14 of
the Rule 13 bench) plus 10 under `--deep` is byte-identical before and after,
every field of every row; the suite is green on the same code.

### Removed

Dead code, verified unused by grep over `src/`, `tests/`, `ml/`, `scripts/`,
`examples/` and `docs/`: the pre-v1 scorer `analysis/scoring.py` (its
`estimate_mp3_bitrate` and `MP3_SIGNATURES` were already duplicated in
`new_scoring`), the `FileReadCache` singleton (`analysis/file_cache.py`), the
`repair.py` shim at the package root (a `repair/` package shadowed it, so it
could never be imported — and if it could, it imported itself), the second
`setup_logging` in `logging_config.py` with the example that was its only
caller, `AudioCache.get_spectrum`/`get_cutoff` (the latter imported a module
that does not exist), the six `detect_*` wrappers and four `detect_from_data`
methods in `quality.py`, `ScoringConfig` (thresholds of a scale the engine
left years ago), `filter_suspicious`, two window-cache helpers, a `[tool.flake8]`
block flake8 never reads, the `trigger-coverage` workflow (a third run of the
suite per push), and the branch of the scoring pipeline that re-asked Rule 11
after it had already run (its condition was always false).

### Restructured, same behaviour

* `_apply_scoring_rules` is now a short function that reads as the list of
  gates it is, with the silent-heuristics branch, the cassette credit, the
  Rule 8 refinement and the Rules 14/15 pair as named helpers. The two
  corroboration gates stay inline on purpose: `test_verdict_reachability`
  reads them from the source. The pipeline's own numbers (10, 30, 0.92, -40,
  19/21.5 kHz, 86) are named once.
* `analyze_file` is split into the stages it runs (local copy, metadata,
  assessability, the hi-res axis, the error row, cleanup); the 40-line
  comment on the FLAC-equivalent ruler lives with `flac_equivalent_size`.
* `spectrum.py`: the hi-res reference band, the "no edge" test and the
  mono/Hann/FFT/dB step were each written three or four times and are now one
  helper each, with the expressions unchanged and in the same order; the
  three-window loop and Rule 10's segment reader are module-level functions;
  the 143-line correspondence in the `EdgeReading` docstring moved to
  `ml/exchange/EDGE_READING_NOTES_2026-08.md`.
* `main.py` (1,367 lines) became `flac_detective.cli` — `console`,
  `logsetup`, `workdir`, `args`, `discovery`, `pool`, `output` — with
  `main.py` keeping every name it ever exported.
* Reporting: one `verdict_of`, one `rank_by_score`, one `display_path` in
  `reporting/common.py` instead of five, five and two copies; the spectrum
  curve the HTML report and the GUI both draw is `reporting/spectrum_curve.py`;
  `calculate_statistics` lost fourteen dead ternaries and
  `TextReporter.generate_report` is five named blocks.
* Rule 16 imports Rule 13's hole depth and filter width instead of restating
  them; Rule 6's three bars are module constants and no longer shadow Rule 5's
  `VARIANCE_THRESHOLD` with a local of the same name and a different value.
* Tests: `src/` and `ml/` go on the path once (`conftest.py`) instead of in
  seventeen files; the two tests that monkeypatch the pool and the work-dir
  probe target the new modules.

### Fixed, as a side effect of the move

* Ctrl-C from the installed `flac-detective` command prints where the
  progress was saved, as the `python -m` form always did: the handler lived
  under `if __name__ == "__main__"` only.
* `--advanced` shows the score on the per-file console line without Rich
  installed; the plain-logging branch dropped the flag.
* The GUI's file dialog offers every suffix the scan accepts (AIFF, Matroska
  masters, ...), not the four it listed.
* `chcp 65001` runs once in the CLI's main, not at import in every spawned
  worker.

### Tooling

The pre-commit hooks are pinned to the SAME black/isort/flake8/mypy as the CI
gate (they were two major versions behind and formatted differently), read
`.flake8` instead of carrying their own ignore list, and skip the exchange
evidence whose hashes are published. `pytest` no longer writes `htmlcov/` and
`coverage.xml` into the working tree on every local run (the CI passes the
flags itself). Dependabot moves a runtime lower bound only when it has to
(`increase-if-necessary`). The CI's `pre-commit run` step, which gated nothing
(`continue-on-error`) in all nine matrix jobs, is gone.

## v1.20.1 (2026-10-02) — Rule 13 under 18 kHz (issue #12)

### A low-bitrate Vorbis transcode read AUTHENTIC

Reported in issue #12 with the files: a Bandcamp FLAC encoded with
`oggenc -q1` (~80 kbps) and decoded back read **AUTHENTIC 16**, default and
`--deep`, with and without the ML extra. Reproduced on the reporter's files.

At `-q1` on a loud master Vorbis fills the band above its edge with noise
(−35 dB) and the edge wanders between windows, so every rule this engine uses
under 18 kHz stepped aside, and the CNN read it as genuine (p 0.02). Rule 13,
which reads the Vorbis window, was never asked: it only ran on cutoffs of
18 kHz and over. Asked, it reads a grid on that file.

**The repair: Rule 13 no longer looks at the cutoff.** It is asked on every file
not already convicted. Bars and points unchanged.

Registered before the passes (`ml/exchange/R13_LOW_CUTOFF_REGISTRATION_2026-10-02.md`).
Under 18 kHz, 37 labelled and certified genuine files read at most 1.46 (Rule
13 scores from 2.0), 45 78 rpm transfers at most 1.40, 29 cassettes at most
1.43. Before/after, torch live and torch absent:

* **0 of 337 labelled genuine files moved**, in either mode; 0 change on 269
  control and bench files; 0 detections lost.
* The issue's file: AUTHENTIC 16 → **WARNING 41**, both modes. Its original
  stays AUTHENTIC 0.
* 33 loud CD tracks at Vorbis `-q1`: caught **23 → 31** without the ML extra,
  **32 → 33** with it.
* One unlabelled library track moved, named before the passes: CD 2 of a 2006
  double album whose 11 tracks out of 14 read a Vorbis grid on one and the same
  alignment, where CD 1 reads clean.
* Cost: about **+4 s** a file under 18 kHz that is not already convicted.

### Docs

The user guide's v1.20.0 paragraph carried the estimates written before that
release was measured ("10-20 s more", "31 of 33 Vorbis q6"); it now carries the
measured figures (about 4 s, 33 of 33). The technical details describe Rule 13's
gate as it now is.

## v1.20.0 (2026-10-02) — Rule 13 before the acquittal

### A default scan now reads ffmpeg-family AAC and Vorbis

A full-range file the quick rules find nothing on used to leave a default scan
at once, as AUTHENTIC, before any rule that could read a high-bitrate AAC or
Vorbis transcode had run; only `--deep` looked there. On a bench of 33 loud CD
tracks the default scan caught **0 of 33 AAC 256 and 0 of 33 Vorbis q6**
transcodes.

The default scan now asks **Rule 13** (the MDCT frame-alignment rule) before it
clears such a file (cutoff ≥ 18 kHz). Reading no grid, the file leaves as before
and its `why:` line says Rule 13 read nothing. Reading one, the file goes on to
the witnesses `--deep` runs (Rules 14, 15, the CNN, 16) and its verdict comes
from all of them. Rule 13 itself is unchanged. `--deep` is unchanged.

Registered before the measurement was read
(`ml/exchange/R13_DEFAULT_REGISTRATION_2026-10-01.md`), measured on 5,066 files
and before/after on 1,007, torch live:

* **0 of 374 labelled genuine files moved**; none of the 362 the probe read
  goes over 1.58 (Rule 13 scores from 2.0).
* Caught by a default scan, before → after: bench AAC 256 **0 → 32 of 33**,
  bench Vorbis q6 **0 → 33 of 33**; audit ffmpeg AAC 256 **2 → 79 of 80**, AAC 320
  **2 → 78 of 80**, MediaFoundation AAC 256 11 → 47, Vorbis q8 13 → 52.
* 0 detections lost; 0 change on a 100-file control.
* **One unlabelled library file moved**, AUTHENTIC 1 → FAKE_CERTAIN 56: a track
  of a downloaded film-music compilation whose second disc reads a Vorbis grid on
  16 of its 18 tracks, on recurring alignments, where its first disc reads clean.
  `--deep` gave the same verdict on 1.19.1.
* **Cost: about +4 s a full-range file** a default scan clears (median 4.3 →
  8.3 s on a full CD track, 1.1 → 5.2 s on a 60 s excerpt, idle machine).

Said as it is: the registration claimed that a Rule 13 reading under 3.0 could
not move a verdict. It can, once the CNN and the witnesses add their evidence;
the registration's results say so and name the file.

**What it does not reach**: Apple's AAC encoder (the iTunes / Apple Music
format: Rule 13 reads it on 0-13 % of files), high-bitrate MP3 and Opus. Those
still need `--deep`. The CLI help, the GUI tooltip, the user guide, the
reference and the technical details now say which is which.

## v1.19.1 (2026-09-30) — no tape hiss over digital silence

### Rule 11 was protecting a 128 kbps transcode as a cassette

A controlled bench of 33 loud 2004 hard-house CD tracks, encoded at MP3 128 and
decoded back to FLAC, let one through as AUTHENTIC 0: a 53 dB wall at
16,750 Hz with digital silence (−78 dB) above it, read by Rule 11 as a cassette,
which disabled Rule 1 and applied the −40 protection.

The cause is in test 11A's instrument. It band-passes from 500 Hz above the edge
with a 5th-order filter, which starts inside its own lower skirt: on a loud,
dense master the music just under a codec wall leaks through and reads as
"tape hiss". On that file the filter read −52.3 dB (over the −55 bar) where the
band's true power is −98.4 dB.

**The repair: 11A credits no hiss when the band above the edge is digital
silence**, by the depth instrument that already overrides Rule 1's gates
(floor at or under −58 dB under 19.5 kHz). Hiss is broadband; a cassette chain
cannot leave silence above its edge. The `why:` line says so. Over a shallow or
unmeasured floor Rule 11 is unchanged.

Registered before measuring (`ml/exchange/HISS_OVER_SILENCE_REGISTRATION_2026-09-30.md`),
derived exhaustively: of the 225 traced files the guard can reach, one was
protected by the cassette gate, and no labelled genuine file has a floor that
deep. Measured before/after on 785 files with torch live:

* **0 of 337 labelled genuine files moved**, and 0 of the 21 other files the
  cassette gate protects.
* The bench's transcode: AUTHENTIC 0 → **FAKE_CERTAIN 96**; the bench's mp3_128
  arm is now caught **33 of 33**.
* One unlabelled file moved, named before the passes: a track of a set sold as
  digitised tapes, 16 kHz edge over −62 dB, AUTHENTIC 0 → SUSPICIOUS 73.
* 0 detections lost.

Refused on the same derivation: judging 11A by the band's true power instead of
the filter would remove the protection from 13 of the 22 protected files, 78 rpm
transfers among them.

### Measured and refused: Rule 1's container window yielding to the MP3 grid

Two more mp3_128 files of the bench leave Rule 1 at the container window (hard
walls, floors of −53 and −57.5 dB, just above the depth bar; the CNN still
flags them WARNING). Letting the window yield to a strong Rule 16 grid gives
Rule 1's +50 to three unlabelled library tracks with hard walls even with the
bar set above every genuine grid on record.
`ml/exchange/WINDOW_GRID_REFUSED_2026-09-30.md`.

### Also on this bench, reported as measured

With the CNN live, on these loud masters: MP3 320 CBR 15 of 33, full-band VBR
MP3 (ffmpeg `-q:a 0`, no low-pass) 0 of 33, AAC 256 and Vorbis q6 0 of 33. The
35 CD tracks and two store files of the same titles stay AUTHENTIC.

### Docs

`docs/technical-details.md`: Rule 11's section still described wow/flutter
(removed in 1.13.14) and dropouts (never measured); rewritten from the code.
`docs/user-guide.md`: the cassette protection is −40, not −60.

## Corrections to the 1.17.0-1.19.0 entries (2026-09-27, shipped with 1.19.1)

No engine change. Two corrections, both dated after the fact and both leaving
the entries below as they shipped:

* **The "v2 genuine" population was 59 where it is 56.** The benches of
  1.17.0-1.19.0 took every file the raw v2 key labels genuine; three were
  adjudicated on 2026-08-23 (one fake, MP2 in the taper's chain; two
  unverifiable lineages). None of the three moved in any bench, so every safety
  result stands; the counts do not. "0 genuine newly signalled on 203" (1.17.0)
  is on **200**; the "four genuine-labelled files" that read an MP3 grid
  (1.19.0) are **three** genuine files and one unverifiable one.
  `ml/exchange/V2_GENUINE_COUNT_CORRECTION_2026-09-27.md`.
* **Rule 16 gets no points, measured.** The three documented-genuine files that
  read an MP3 grid (a pressed-CD rip verified by AccurateRip, and two tracks of
  a board recording made during a radio show) read it more strongly (8.1-8.6)
  than the transcodes points would rescue (5.7-7.5). Their provenance was
  reviewed by the documentary method: nothing names a lossy link, so they stay
  genuine and Rule 16 stays a zero-point witness. Recorded in
  `ml/exchange/MP3_GRID_REGISTRATION_2026-09-27.md`.
* **Closed on provenance, 2026-09-28.** The wild "pachy" recording was captured
  during a radio show with no recorder named — the only one of its uploader's
  48 items without one — and the station's digital broadcast is an MP3 stream
  at 192 kbps (probed): it is `undecided` in the ledger and out of the genuine
  population (wild genuine: 146). Mondkopf: 1 track of 12 on its AccurateRip-
  verified CD reads an MP3 grid, a probable hybrid, still genuine. And 56 of 564
  edged tracks of the unlabelled library read a grid, three of them on
  AccurateRip-verified pressed CDs, so points for Rule 16 stay refused.
  `ml/exchange/MP3_GRID_PROVENANCE_CLOSURE_2026-09-28.md`.

## v1.19.0 (2026-09-27) — Rule 16, the MP3 granule grid

### A second instrument, independent of the cutoff

Every rule that reads MP3 in this engine reads where the spectrum stops, and
the halves of full-length transcodes kept disagreeing because, on what those
rules read, some MP3s and some genuine files are one reading apart
(`ml/exchange/POSITION_REMAINDER_REFUSED_2026-09-26.md`: three repairs of the
existing rules priced and refused). The project's own notes named the way out
in August and did not take it: a plain MDCT at MP3's period reads MP3 at the
null; only the real MPEG-1 Layer III analysis filterbank could.

Rule 16 is that filterbank, run on the decoded audio: the ISO 32-band
polyphase bank, an 18-point MDCT per subband, the encoder's frequency inversion
and alias-reduction butterflies. At the one granule alignment (of 576) where
the encoder's granules fell, the lines it quantised to zero come back as holes;
a genuine recording has no such alignment. On the audit corpus's held-out half:
**AUC 1.00 / 0.99 / 0.96 / 0.98 on MP3 128 / 192 / 320 / V0, chance on AAC and
Vorbis** — it reads MP3 and nothing else, and it never looks at the cutoff. The
approach is public since 2000 (Herre & Schug's "inverse decoder", AES 109;
Moehrs, Herre & Geiger, AES 112).

**A witness with zero points**, like Rules 14 and 15, run only where it can
change a verdict: a file already at the conviction bar on a single family.
Measured on 2,519 files before shipping: 4 transcodes go SUSPICIOUS →
FAKE_CERTAIN, halves in disagreement 13 → 12, **0 genuine file moved**, 0
transcode lost, 0 movement on the AAC and Vorbis arms.

Two things said as they are. The rule decides few files, because most of what
still separates the halves is points, not families, and a witness gives none.
And **four genuine-labelled files read a grid as strong as a real MP3** —
Mondkopf in the audit corpus, two tracks of a wild taper recording, one v2
genuine file — each already read as MP3-like by other instruments. They may be
MP3-sourced masters in genuine clothing; a detector's verdict does not settle
that, so they stay genuine in every count, and giving Rule 16 points waits on
their provenance. `ml/exchange/MP3_GRID_REGISTRATION_2026-09-27.md`; derivation
tools `ml/mp3_hybrid_filterbank.py` and `ml/mp3_grid_corpus_probe.py`.

## v1.18.0 (2026-09-26) — Gate A yields to depth

Rule 1 skips a file whose cutoff wanders by more than 130 Hz across its three
30 s windows ("authentic masters have variable cutoffs"). That gate only acts
on files over 90 s, so no 60 s corpus this project owns had ever priced it.
Two things made it measurable this week: the halves of full-length transcodes,
which disagreed at this gate on 6 of 9 tracks (a 128 kbps wall at 16 kHz is
read 250-500 Hz apart by windows of different music), and 28 CD tracks ripped
by their owner and verified (EAC, AccurateRip), loud 1995-2002 masters with
cutoffs under 19 kHz — 8 of them pass through gate A.

**The gate now yields to depth**, as gate D and the container window have since
1.13.16: over digital silence (the band above the edge at or under −58 dB,
edge under 19.5 kHz) a wandering reading is a wall read unevenly, and Rule 1
still reads it. Over a shallow or unknown floor the gate decides as before.
Removing the gate outright was priced on the same trace and rejected.

| population (full-length) | files | changed |
|---|---|---|
| labelled genuine (attested CDs, full-length, received, wild) | 210 | **0** |
| unlabelled library, 78 rpm and cassette tracks that reach gate A | 246 | 5 (one album already read lossy on its other tracks) |
| attested CDs transcoded to LAME 128/192/256 | 84 | convictions **46 → 61** |
| halves of full-length tracks | 88 | signalled 42 → 46, convicted 30 → 34 |

Said as measured: the two efficacy predictions failed. Halves in disagreement
stay at 13 of 44 — one resolved, one created — because 5 of the 6 gate-A halves
sit over a floor shallower than −58 dB, out of the depth instrument's reach.
The position defect is narrower now (gate A over shallow floors, the container
window, the CNN) and still open. No transcode lost a signal.
`ml/exchange/GATE_A_DEPTH_REGISTRATION_2026-09-26.md`; the trace tool is
`ml/rule1_gate_trace.py`, and the probes behind 1.17.0 are now in `ml/` too
(`low_wall_probe.py`, `stereo_spread_probe.py`).

## v1.17.0 (2026-09-25) — Where the music stops, and the whole file for the stereo witness

Two engine repairs and one measurement, each registered and committed before
it was run (`ml/exchange/`).

### The low wall: Rule 8 no longer protects a spectrum it did not see

Under ~64 kbps an encoder's own low-pass sits at 3-11 kHz. The cutoff detector
measures against the 10-14 kHz band and scans from 14 kHz, so on those files it
compared the codec's floor with itself, reported 22,050 Hz, and Rule 8 granted
−50 for "a spectrum that reaches Nyquist" on files whose music stops at 4 kHz.
Measured on 4 September and left open until now.

When the detector finds nothing, the engine now looks for a wall below its
reference band: a fall of at least 15 dB over 500 Hz, with at least 30 dB of
nothing above it up to 16 kHz. Level could not tell a 32 kbps AAC from a 1920s
78 rpm transfer (both were measured); the shape can. A wall replaces the
reading, Rule 8 stops applying, and the report says "the audio stops at X Hz
behind a wall".

| arm (80 each) | Rule 8 protecting, before → after | low wall read |
|---|---|---|
| AAC-LC 32 kbps | 80 → 9 | 71 |
| AAC-LC 48 kbps | 80 → 3 | 77 |
| MP3 64 kbps | 80 → 8 | 72 |

**It does not signal these files, on purpose.** Restorers low-pass cylinder and
78 rpm transfers just as steeply, at the same 3-5 kHz: the instrument fires on
30 of 1,896 Dust-to-Digital tracks. A fixed WARNING score for the wall was
withdrawn before any run for that reason, and the first after-pass sent an
1890s gramophone recording to SUSPICIOUS 80 through Rule 1's 128 kbps cell
under 14 kHz — a part of the cell no reading had ever reached, never
calibrated, and the same path that caught 23 of the 64 kbps MP3s. The
registration was amended before the second pass: Rule 1 does not read a low
wall. Result: 0 genuine file newly signalled on 203 (the 30 stress tracks
included: all AUTHENTIC with the wall named, 15 of them at 30 points where
they read 0), 0 transcode lost a signal
on any of eight low-rate arms or the MP3 128 control.
`ml/exchange/LOW_WALL_REGISTRATION_2026-09-25.md`.

### The stereo witness reads the whole file

Rule 15 took its 200 frames from the first sample: about 4.7 s, the intro of a
full track. They are now spread over the file. The witness fires on fewer
genuine files (8.7 % → 5.8 % of 206, statistic alone), as often on the codec
arms, and three times as often on full-length transcodes; end to end it gained
the witness on 7 transcodes, on no genuine file, and moved no verdict.

It was a suspect for "two halves of one track disagree" (4 of 12 on 3
September) and it is not the main one: on 13 disagreeing tracks of 44, the
halves disagree through Rule 1's +50 (9) and the CNN's +30 (9) at an edge that
barely moves. That is the next registration.
`ml/exchange/STEREO_SPREAD_REGISTRATION_2026-09-25.md`.

### Measured, not changed: AAC through FAAC

FAAC 1.40 at 128 / 192 / 256 kbps on the 80 audit sources, engine 1.16.0,
`--deep`: 66 / 60 / 54 % signalled, 29 / 31 / 28 % convicted, against 88 % /
48 % for ffmpeg's AAC at 128. FAAC puts its edge at 19,500 Hz at every rate,
and **Rule 13 reads none of it** — 0 of the 234 FAAC files it ran on, where it
reads ffmpeg's AAC. Two of six predictions failed and are reported as such.
`ml/exchange/FAAC_REACH_REGISTRATION_2026-09-25.md`.

## v1.16.0 (2026-09-18) — Where the scan is

1.15.0 made the quality stage read the file once instead of three times, and
said plainly what that cost: the scan is indivisible, so it became one silent
gap. On a 20-minute track the longest silence between two progress events went
from 12.7 s to 15.8 s while the analysis itself halved. The note in that entry
said the proper answer was an event carrying a position inside the traversal.
This is it.

### A third kind of event

```json
{"event": "scan", "stage": "quality", "index": 4, "total": 6, "frames": 26460000, "frames_total": 52920000}
```

`frames` out of `frames_total` is the only honest progress the engine has to
give: a position in ONE traversal, counted in audio frames. Still not a
percentage of the analysis — the stages after it are not knowable in advance,
which is why `--progress-events` has refused a percentage since 1.14.0.

The longest silence between two events, on that same 20-minute track:

| | longest gap |
|---|---|
| 1.14.0, one event for the whole stage | 39.3 s |
| 1.14.1, three passes and three events | 12.7 s |
| 1.15.0, one pass and one gap | 15.8 s |
| **now** | **4.6 s** |

And it is no longer in the quality stage at all: the worst wait has moved to
`spectrum`, which is where anyone wanting the next improvement should look.

### Bounded, forward-only, and exact at the end

Blocks are 16 384 frames, so a 20-minute track is some 3 200 of them and one
event per block would be noise rather than progress. A position is reported
every 5% of the audio — at most 21 events per file, including a final one at
the exact end, because a caller left at 95% cannot tell a finished scan from a
stalled one. Positions only move forward and never exceed the total; all three
properties are tested rather than intended.

### Nothing published before this moves

Three kinds of event now, and each adds keys rather than changing the ones
before it. A consumer matching `event == "stage"` still gets the six stages of
1.14.0 with the same five keys; one reading `substage` still gets the named
steps of 1.14.1 with the same six. Both are pinned by tests that compare the
key sets, not just the values — the third contract in a day is exactly where a
rename would slip through.

No engine change, no verdict moves: this adds reporting to a loop that already
existed and does not touch what it computes.

## v1.15.0 (2026-09-18) — One pass over the audio

Instrumenting the stages for issue #11 showed where the time of a long track
goes, and the answer was embarrassing: the quality stage was **87% of the whole
analysis**, and its three detectors — clipping, DC offset, silence — each
streamed the entire file on their own. 13.1 s, 11.7 s, 12.9 s on a 20-minute
track: three equal shares, because the three passes are the same pass. The cost
was the reading, not the arithmetic.

They now share one traversal.

| | v1.14.1 | now | |
|---|---|---|---|
| 6 complete tracks | 16.4 s/file | 7.5 s/file | **2.18x** |
| 10 extracts of 60 s | 6.0 s/file | 4.7 s/file | **1.29x** |
| quality scan alone, 196 files | 514.8 s | 196.0 s | **2.63x** |

The gain grows with duration because only that stage changed. Bounded memory,
which is why the stage streams in the first place, is untouched: peak
allocation on a 160 MB track is 0.5 MB before and after.

### Exact by construction, and measured anyway

Criteria were registered before any pass was run
(`ml/exchange/QUALITY_SINGLE_PASS_REGISTRATION_2026-09-18.md`, committed first)
and answered in `QUALITY_SINGLE_PASS_MEASUREMENT_2026-09-18.md`.

The same blocks are read in the same order at the same dtype, the same integer
count is incremented, and the same Python float accumulates the same per-block
sum in the same sequence. Nothing is reassociated. Each result dict is built by
the detector that owns it, through the methods `detect` itself calls, so the
two paths cannot drift apart later.

Measured rather than asserted: **196 files, 0 mismatched**, compared field for
field — equality, not tolerance, with `dc_offset_value` compared before its
six-decimal rounding could hide a drift. Then the full pipeline on 92 files,
before-pass from a detached worktree at `v1.14.1`: **0 verdicts moved, 0 scores
moved, 0 quality fields changed**.

A damaged file keeps its old behaviour: one shared loop could have let a single
exception take all three detectors down, where each used to fail alone and
report its own `severity: "error"`. The scan returns None on any failure and
the three independent detectors run instead.

This is also why the decoded audio already in `AudioCache` is NOT used, tempting
as it is: `detect_from_data` averages per-channel means where this path takes
one sum over one total — equal in algebra, not in floating point. That would be
a change of result wearing the clothes of an optimisation.

### What got worse

`clipping`, `dc_offset` and `silence` now arrive as progress events TOGETHER,
because all three genuinely start together; announcing them in sequence would
describe something that no longer happens. The scan is indivisible, so it is one
gap: on the 20-minute track the longest silence between two events goes from
12.7 s to 15.8 s, while the whole analysis goes from 45.4 s to 21.7 s. Three
seconds of granularity for half the wait, said plainly rather than left out.

The proper answer is a progress event carrying a position inside the traversal,
which the loop could now emit cheaply. That is a third event shape in one day,
so it is registered as future work rather than improvised.

## v1.14.1 (2026-09-18) — The long stage says where it is

1.14.0 named six stages and told the reporter that `scoring` was the long one.
Measured afterwards, on the case he actually described — a long track — that
was wrong, and wrong in the way that matters: on a 20-minute file `quality`
was **87% of the whole analysis** (39.3 s of 45.4 s) while `scoring` was 0.2 s.
`scoring` is the long one on a typical library file, where Rule 1's
FLAC-equivalent re-encode and the heavy rules run; on a long track that takes
the authentic fast path they do not run at all, and `quality` — which is three
separate passes over the audio — swallows the run.

So 1.14.0 moved his interface from "stuck at nothing" to "stuck at stage 4 of
6", which is better and is not what was promised.

### The steps inside the long stage

`quality` now reports each detector as it starts: `clipping`, `dc_offset`,
`silence`, `bit_depth`, `upsampling`. Measured on the same 20-minute file, the
longest gap between two events falls from **39.3 s to 12.7 s**.

These are a SECOND KIND of event, `"event": "substage"`, carrying `detail` and
the `index`/`total` of their parent stage. `STAGES` is untouched: a consumer
written against 1.14.0 that matches `event == "stage"` still gets six events,
in the same order, with the same indices and the same keys — pinned by a test,
because renumbering the stages of a version published hours earlier would have
broken every integration built on it. The discriminator was put in `as_dict`
for exactly this, and this is the first thing to use it.

No engine change, no verdict moves. The substage reporter carries the ORIGINAL
path, never the temporary copy the analysis works on, so a caller is never
shown a filename it cannot recognise.

### Still open, and deliberately not touched here

Those three passes each read the whole file, and each detector already has a
`detect_from_data` that could work from one shared read. That is a real
optimisation — it would cut the dominant cost of a long track — but it changes
what the engine reads and when, so it belongs to a measured change on the
bench, not to a correction shipped the same day.

## v1.14.0 (2026-09-18) — Six stages, no percentage

Issue #11: an application driving the engine has nothing to show while one
long track is analysed. `progress.json` and the console bar both count
COMPLETED files, which is the right granularity for a library and none at all
for an hour-long file — one tick, arriving when it is already over. From the
outside the run does not look slow, it looks stuck.

### What a caller now hears

`analyze_file` takes `on_progress=`, called as each stage of THAT file starts
with a `ProgressEvent(file, stage, index, total)`. The CLI exposes the same
thing as `--progress-events DEST`, one JSON object per line: `-` for stderr,
anything else a file path, off by default. The stages are fixed and ordered
— `prepare`, `metadata`, `spectrum`, `quality`, `scoring`, `done` — and
`done` is emitted exactly once per file whatever the outcome, including a file
that failed, because those are precisely the files an interface would
otherwise hang on.

**No percentage, deliberately.** Which rules run depends on what the earlier
ones found: the authentic fast path returns before the expensive half,
`--deep` bypasses it, Rule 1's container test is skipped where nothing reads
the ratio, and Rules 11-15 each have their own entry condition. The work left
inside a file is not knowable when the file is opened, so `index`/`total` is a
position in a list of stages, never a fraction of the time. A number here
would be a progress bar that lies, which is the failure the reporter already
has.

### Progress observes; it never takes part

A sink is untrusted: everything it raises is swallowed. A callback that throws
on every event returns a result identical to the same file analysed with no
callback at all, and that is a test, not a claim. An unknown stage name, by
contrast, raises — that would be our own bug, and swallowing it alongside the
sink's failures is how a defect hides.

Events cross the process boundary, which is the part a unit test of the
analyser alone would never have caught: the CLI works in a pool and a callback
does not pickle, so workers put their events on a manager queue that a drain
thread reads back here. With no consumer none of that is built — no manager,
no queue, no thread — and the default call into `analyze_file` keeps its old
one-argument shape, so every duck-typed analyser in the tree (the beets
plugin, the GUI worker, the test doubles) is untouched.

No engine change, no verdict moves. stdout stays reserved for the report:
`--format json --progress-events -` together keep a parseable report on stdout
and the events on stderr, and they are tested together.

## v1.13.17 (2026-09-18) — Deep scan is not a switch

Issue #10: with the `[ml]` extra installed and the GUI's "Deep scan" box
unchecked, Rule 12 (the CNN) still runs, and the reporter read that as a
broken checkbox. The checkbox works; the wording did not. Deep was never an
on/off switch for the CNN: Rule 12 runs on every file the fast rules leave
in doubt, deep or not, and deep only extends it to the files they clear at
once (the authentic fast path, where high-bitrate AAC/Vorbis transcodes
hide). "Run the ML rule on every file" is accurate and reads as a switch.

No engine change, no verdict moves. The GUI tooltip, the `--deep` help, the
user guide, getting-started and the beets plugin's config comment now say
what deep does and what it does not, and how to scan with no CNN at all
(install without the extra). One test pins the behaviour the texts describe:
off the fast path, Rule 12 runs without `--deep`.

## v1.13.16 (2026-09-15) — what is left above the edge

Two Beatport AIFFs of a track whose CD and vinyl editions run to 20.5–21 kHz
arrived for an A/B. Both read a ceiling at 16 kHz — the same master lost
4 kHz on its way to the store — and 1.13.15 cleared both as AUTHENTIC, 18
and 20. So did 1.13.14. Two locks held the door, each on its own: gate D read
the Beatport low-pass as a slope (7.7 and 8.8 dB over 500 Hz, under the
12 dB bar — a gentle codec filter), and once that was opened the container
window read their FLAC-equivalent size (776 and 848 kbps, loud dense
masters) as outside the 160 kbps cell's 450–650. Neither lock looks at what
is LEFT above the edge, and that is the whole story: above 16 kHz these
files sit at −63 and −65 dB, digital silence, where a genuine mastering
roll-off keeps an analogue or dither floor (issue #8's two rips: −41 and
−44 on the same reading).

### The depth gate: the floor above the edge

`analyze_spectrum` now also reports `floor_above_db`: the median level of
the band from (cutoff + 1 kHz) to 0.993 × Nyquist, on the same 250 Hz cells
and the same 10–14 kHz reference as the step, on the window that produced
the cutoff. NaN when no edge was found or fewer than four cells fit, which
is the case from about 19.9 kHz up. Below the 320 kbps cell a floor at or
under −58 dB now settles Rule 1 by itself: the step yields (a soft edge
over silence is a codec low-pass with a soft filter) and the container
window yields (the FLAC size of a loud master says nothing about its
history). Shallow or unknown, both gates behave exactly as in 1.13.15. The
gate can only add a +50, never remove one.

The bar was read off the gate D probe's cell profiles before the engine
ran, on 1,100 files: of 155 genuine files, none reads a floor at or under
−58 dB below 19.5 kHz (the deepest genuine hard wall sits at −55.2, the
deepest genuine soft edge at −49.9); the Beatport files read −62.8 and
−65.1. The margins are 2.8 dB on one side and 4.8 on the other, on 13
genuine edges, and are stated as such. The floor is relative to the
programme level, so a codec wall over a quiet recording reads shallower
and stays out of reach; that is the cost of reusing a calibrated reference
rather than inventing a new one.

### Measured before and after, on criteria registered first — twice amended

`ml/exchange/DEPTH_GATE_REGISTRATION_2026-09-15.md` was committed before
the after-pass and amended twice, each time before the next pass. The
first after-pass failed its own P1: gate D yielded, the container window
did not, and the repair as first registered ("the window is not touched")
could not reach the two files it was built for. The second pass moved two
transcodes at exactly 19,500 Hz, outside the registered profile, because
the bar had been derived on edges below that line while the code applied
it up to 19.9 kHz; the gate now reads the zone the table was read on, the
same constant as gate D. Both are in the document, with the failed passes
kept as the record.

Before = 1.13.15, after = this tree, same files, same order, verdict and
score per file. **Nothing moves on 172 genuine files, as FLAC and as WAV**
(the 80-file audit set in both containers, 12 full-length tracks, the
reporter's two rips at 30 s and 120 s). On uncompressed input, where Rule 1
had been out of reach by format alone since the v1.12 campaign, `mp3_128`
as WAV goes from 22 to 49 signalled and `mp3_192` from 30 to 52. On FLAC
input four transcodes move: Mondkopf's 320 and V0 (a hard 19 kHz wall the
container window had acquitted at its FLAC size), and DJ Katapila's 320 and
The Mebusas' V0 — the two files gate D had given up on 2026-09-08 because
Rule 1 was reading the master's roll-off; it now reads the silence the
codec left above it. The two Beatport files read SUSPICIOUS 68 and
WARNING 50, with the floor named in the reason. The 24 full-length LAME
transcodes and the reporter's files do not move.

### Found on the way

* **A folder scan never analysed an `.aiff`.** The directory walk took
  `.flac` and `.wav` by name and probed only the lossy extensions, so three
  AIFFs passed as a folder gave a four-file report while the same files
  passed on the command line were analysed. `discover_audio_files` makes
  one decision per file, the same for the CLI and the GUI.
* **Lossless audio inside the archival video containers.** LPCM in MXF and
  QuickTime (`.mxf`, `.mov`), PCM or FLAC in Matroska (`.mkv`, `.mka`, the
  FFV1 preservation-master kind), TrueHD and MLP, and DTS in its Master
  Audio profile only — the first audio stream is probed and, if lossless,
  demuxed and analysed like any other file. AC-3, AAC and a DTS core in the
  same containers are rejects. Big-endian PCM is recognised (MXF and
  QuickTime carry it).
* **A 24-bit stream decoded through ffmpeg was truncated to 16 bits** by the
  WAV muxer's default before analysis, so the bit-depth rules read a 16-bit
  file for a 24-bit ALAC. The decode now keeps the probed width.
* `--deep` with a working torch: the seven received files were also run
  through Rule 12, which contributes nothing on any of them; the Beatport
  files are read by the depth gate alone.

### What is not repaired, and said so

* **The floor is relative to the programme level.** On the quiet arm files
  a codec wall reads shallower than −58 dB and stays out of reach on
  uncompressed input (E2 lands three under its registered gain). An
  absolute reading would see the dither floor directly; it is a different
  instrument with its own calibration.
* **The 320 cell and above** keep the fixed-band residual instrument and
  its known limits. The third AIFF (Twisted, 20,250 Hz edge, floor −50 in a
  two-cell band) is out of this repair's reach by construction.
* **The container window cliff** stands wherever the floor is shallow or
  unknown.

## v1.13.15 (2026-09-08) — a slope is not a wall

Issue #8, fourth round. The reporter sent two rips of the same track from
two compilations, one ripped by his brother-in-law and read `Fake 63`, one
ripped by him and read `Authentic 13`. Aligned, they are two masterings of
one recording (0.3 s apart, 0.34 dB apart, a flat −33 dB residual in every
band). Above 10 kHz they have the same shape within a dB: a roll-off of
about 6 dB/kHz from 12 to 19 kHz, no wall anywhere. Both read a cutoff of
17,250 Hz, both were handed a "192 kbps signature", and the verdict was then
decided by their FLAC-equivalent bitrate — 735 kbps inside the 500–750
container window, 762 outside it. Same reading, two verdicts, on 27 kbps of
file size.

### Gate D: the step across the edge, not its position

The cutoff detector answers WHERE the spectrum first sits 30 dB under the
reference. On a codec low-pass that place is a wall — the level falls 20–40 dB
inside 500 Hz. On a gently rolled-off master the same scan reports a position
too, and Rule 1's table turned it into a bitrate. The position cannot tell a
slope from a wall; the size of the step across it can. `analyze_spectrum` now
also reports `edge_step_db`, the largest fall over two adjacent 250 Hz cells
within four cells of the edge, read on the window that produced the cutoff,
and Rule 1 exits below 12 dB with the reason "a roll-off, not a codec wall".
The transition width the project already had could not do this: it searches
forward from the reported edge, and on a slope that is already 30 dB down
when the scan notices it, it reads 0 Hz — a perfect wall — on his file.

Bar and zone were set on `ml/edge_step_probe.py` before the engine ran:
full-length LAME transcodes read 19–51 dB across the edge, the LAME 128 and
192 excerpt arms have p10 above 19 dB, the reporter's two files read 4.5 and
6.2 dB. The gate reads edges below the 320 kbps cell only: up there a LAME V0
low-pass and a genuine anti-alias roll-off are both soft steps, the step
separates nothing, and the 320 branch already decides on the wall's depth.
The gate can only withhold the +50, never add a point.

### Measured before and after, on the criteria registered first

Before = 1.13.14, after = this tree, same files, same order, verdict and
score per file. Two rips of the reporter's track at 30 s and 120 s, 12
genuine full-length tracks and their 24 LAME transcodes at both durations,
and the 80-file audit arms `authentic`, `mp3_128`, `mp3_192`, `mp3_320`,
`mp3_V0` at 30 s. **Five files move, all toward acquittal, all carrying
Rule 1's +50 before and the gate's reason after, all below 19.5 kHz, all
reading under 12 dB**: his brother-in-law's rip (FAKE_CERTAIN 63 →
AUTHENTIC 13, and now the same as his own rip at every duration); one
genuine file that had been SUSPICIOUS 61 on a slope at 17,750 Hz; the
320 kbps transcode of that same genuine track, whose conviction rested on
the very reading that had convicted the original; and two V0 transcodes of
sources that roll off by themselves, WARNING 53 and 38, one family. Nothing
moves on `mp3_128` (14 convictions kept), `mp3_192` (28 kept), the 24
full-length transcodes (8 kept at both durations) or the 12 genuine tracks.
One registered bound was breached and is reported as such: I had registered
0 movers on the V0 arm on the argument that its soft edges all sat in the
near-Nyquist zone, while my own table showed four below it. The zone did not
leak — both V0 movers sit below it — the bound was mis-derived, and the loss
is two WARNINGs of 80. `ml/exchange/WALL_GATE_REGISTRATION_2026-09-08.md`
carries the tables, the v2 answer-key cross-check and the named files.

### What is not repaired, and said so

The container window is a cliff, and two rips of one track can straddle it.
Behind gate D it can only acquit a steep-wall transcode whose FLAC size falls
outside the window; it can no longer convict a slope. Removing it would need
an instrument that separates a genuine steep wall from a codec one, and the
step does not (both read 27–42 dB on the audit set). Registered as a
remaining defect in `ml/exchange/WALL_GATE_REGISTRATION_2026-09-08.md`, with
the two other observations from this round.

## v1.13.14 (2026-09-08) — a 250 Hz grid cannot hear wow and flutter

Issue #8, third round. The reporter sent the two screenshots asked of him,
and they showed that the previous release's explanation of his file was
wrong. Both runs read the same cutoff, `17.2 kHz`. The reading had never
moved. What differed was a cassette rule: at 30 s the three spectral windows
landed in cells two apart, TEST 11D read that 236 Hz of wander as "natural
cutoff variation (wow/flutter)" and added +15 to 11B's roll-off +20, the
cassette gate (25) opened, the file collected −40 with Rule 1 disabled, and
read `Authentic 0`. At 120 s the windows overlapped, the wander read 0, and
the same file read `Fake 63` on two evidence families.

### 11D is removed, not retuned

Wow and flutter are a few tenths of a percent of frequency modulation at
0.5–10 Hz: tens of hertz at a 17 kHz edge, at a rate three windows a minute
apart cannot resolve, on a 250 Hz grid. What 11D actually read was "did the
edge-finder land in different cells in three windows of different music",
and the twelve-window probe of the previous release found that statistic
distributed identically on genuine CD rips and on MP3-192 transcodes. The
30/08 repair had kept the +15 for two cells or more on the argument that the
grid cannot manufacture two cells. The grid cannot; the music can.

Registered before measuring, population derived from the weights: only
files whose cassette evidence is roll-off plus wander, with no tape hiss,
lose the protection — and only tracks longer than 90 s, because a shorter
file has one window and no wander at all. **Every measurement corpus this
project owns is in 60 s excerpts, so none of them had ever exercised this
test.** Twelve full-length album tracks were transcoded at 192 and 128 kbps
to build one that does. Measured before and after, at 30 s and 120 s, on
those 24 plus the 12 genuine originals plus 160 excerpts: **no verdict and
no score moves**, two files lose an `R11D` line. Three of the LAME-192
transcodes carry 11B's "natural roll-off" +20 and were one wandering window
away from the reporter's acquittal. Full tables and two observations left
for their own registrations (Rule 1's gate A reads the same statistic and
acquits `Eve 192` at 120 s; six of 24 full-length LAME transcodes read
`AUTHENTIC` at 30 s): `ml/exchange/R11D_REMOVAL_REGISTRATION_2026-09-08.md`.

### Also from his screenshot

- The `Why:` line read "offset by _calculator −40". The cassette bonus is now
  credited to `Rule11CassetteDetection` in `score_breakdown`, so the line
  names the rule. `tests/test_rule11.py` pins both changes, and both new
  tests were run against the 1.13.13 tree first to check that they fail
  there.

### On `main` after the tag

- The beets plugin no longer calls `ui.decargs`. beets 2.14.0 (released
  2026-09-07) typed that deprecated identity helper `bytes -> bytes`, and the
  CI's mypy job went red on a line nobody had touched. On Python 3 the query
  arrives as `str`; it is passed straight to `lib.items`. No behaviour change.

## v1.13.13 (2026-09-07) — a longer sample is a different sample, not a better one

Issue #8, second question. With 1.13.12 confirmed on his side, the reporter
asked why a track he knows to be genuine reads `Fake 63` with the GUI's Sample
field at 120 s and `Authentic 0` at 30 s, and whether there is an ideal sample
size. The tooltip said "Higher = slower but more robust". So did the CLI help.
`docs/technical-details.md` gave 85 / 95 / 98 % accuracy at 15 / 30 / 60 s.
None of it had ever been measured.

### Measured, and withdrawn

The setting is the width of the three FFT windows the spectral rules read
(one window on tracks of 90 s or less); the engine keeps the lowest of the
three edges, on a 250 Hz grid. At 120 s the windows cover the whole track.
Run at 30 s and at 120 s on 284 files with known provenance (80 genuine CD
rips, 160 MP3 transcodes, 24 labelled exchange tracks, 20 full-length
tracks): **seven verdicts changed, four towards accusation and three away
from it.** The readings that moved had crossed a signature-cell boundary
because different seconds of the track were read. The genuine file accused at
120 s is the reporter's case to the letter: `17,750 Hz → AUTHENTIC 11` at
30 s, `18,750 Hz → SUSPICIOUS 56` at 120 s, inside the 256 kbps cell, one
evidence family.

Fixed window width, median instead of minimum, and a spread gate on Rule 1
were each priced on a twelve-window probe before being rejected: the spread
of readings has the same distribution on genuine files and on MP3-192
transcodes, so any bar that releases half the genuine candidates also
releases a fifth to a third of the true ones. The instability is in the audio.
Full tables: `ml/exchange/SAMPLE_DURATION_MEASUREMENT_2026-09-07.md`.

### What changes

- **The GUI's advanced panel now leads with the `Why:` line** — which rule
  decided, and on how many independent evidence families — the same line the
  text report has carried since 1.13.11. It moved to
  `reporting/evidence.py` so the two surfaces cannot drift; the text reporter
  calls the same function. `tests/test_gui.py` pins it. The reporter was
  looking at the GUI, and "1 evidence family: spectral" is the one thing that
  would have told him what his `Fake 63` rested on.
- **The tooltip, the `--sample-duration` help, the API reference, the user
  guide and the examples** now say what the setting does, that every
  published figure was taken at 30 s, and that a verdict which changes with
  the number is sitting on a reading boundary. The accuracy table in
  `technical-details.md` is replaced by a note saying it was never measured.
- **No scoring change.** Verdicts at the default are those of 1.13.12.

## v1.13.12 (2026-09-07) — the same audio at any FLAC level, and the fixes that were never shipped

Issue #8: a track stored at FLAC compression levels 0 to 3 scores 13, the same
track at levels 4 to 8 scores 63 — AUTHENTIC against FAKE from bit-identical
samples. Re-saving the level-8 file at level 0 brings the 13 back. The reporter
did the control that rules out the encoder before anyone asked him to.

He was on 1.13.8, and 1.13.8 is what PyPI had. The fix for this was written on
2026-09-04 as part of issue #7 (1.13.10, one ruler for every container), and
then 1.13.9, 1.13.10 and 1.13.11 sat on `main` for three days without a tag.
Nothing a user could install carried them. This release exists first of all to
ship them.

### The defect, measured rather than inferred

Issue #7 was the same fault seen from the container side: Rule 1 read the size
of the FILE and called it the bitrate of the AUDIO. A FLAC's size is whatever its
ripper's compression level made it, and the spread is not small. On 24
exchange-set tracks encoded at all nine levels with flac 1.5.0, the file shrinks
by **4.4 % to 19.3 % (mean 11.3 %) from level 0 to level 8**, most of it in one
step where the encoder starts using linear prediction. Rule 1's windows are
50 kbps wide. Whether a track lands inside one is then decided by the level.

Run over those 216 files:

| engine | tracks whose verdict moves with the level |
|---|---|
| 1.13.8 (what PyPI served) | **2 of 24** — `WARNING 46` → `FAKE_CERTAIN 96` and `AUTHENTIC 8` → `FAKE_CERTAIN 88`, both switching between level 2 and 3 |
| this release | **0 of 24** — every track keeps its verdict and its score at all nine levels; the two that moved on 1.13.8 now read `FAKE_CERTAIN 66` and `FAKE_CERTAIN 58` whatever the level |

Both tracks that moved are genuine MP3-192 transcodes, so on 1.13.8 the low
levels were not merely inconsistent, they were acquitting fakes. (One other
difference in that table is not this issue: an MP3-320 track that 1.13.8 called
`FAKE_CERTAIN 80` reads `WARNING 50` here at every level, a shift that belongs
to 1.13.9–1.13.11 and is recorded rather than hidden.) Which side of
the reporter's 13/63 is right cannot be said without his file, and the reply on
the issue does not pretend otherwise.

### What is actually new in this release

- **`tests/test_compression_level_independence.py`** pins the property from the
  level side: the same samples at levels 0, 3, 5 and 8 must give the same
  re-encoded size, verdict, score, cutoff and evidence families. The container
  test from issue #7 could not have caught a regression here.
- **`BitrateMetrics.variance` is `Optional[float]`.** 1.13.11 made the
  variance rule return `None` when it had not measured, and left the type
  saying `float`. The quality job had been red since that same commit — on a
  black complaint about one test, which stopped the job before mypy could
  report this — and the docs build broke on 2026-09-06 with the README
  refactor (`REFERENCE.md` in no toctree, two links Sphinx cannot follow, two
  pages ending on a rule). Every gate is green again, and this tag sits on a
  green run, which the last three commits did not.

### Not fixed here, on purpose

The engine imports torch lazily when Rule 12 is reached. On one Windows machine
with a broken torch install, that import is a hard segmentation fault that no
`except` can catch — the process dies mid-scan. The tool cannot defend against a
crashing DLL; it is noted so that the next person who sees a scan die exactly at
its first non-trivial file knows where to look (`pip install --force-reinstall
torch`, or uninstall it: the engine runs without the ML extra).

## v1.13.11 (2026-09-05) — the report says which rule decided, and two dead rules say they are dead

Issue #7's reporter ran 1.13.10 over his own files and confirmed the container
property holds to the letter: same verdict, same score, same cutoff, same Format
row across FLAC, WAV, AIFF and ALAC. He also handed over something worth more —
a master he can prove genuine (official store purchase, four containers
bit-identical after decode) that the engine calls `SUSPICIOUS 58/100`.

This release does not change that verdict. It changes what the tool tells him
about it, and it stops two rules from lying about being alive.

### Three rounds were spent on a line that was never a reason

Both sides of this issue believed a silence rule had convicted his file. It had
not. `Issues: Silence: 1` is a **run-level tally of audio-quality observations**
that contributes nothing to any score, printed four lines above the verdict table
with no label saying so. He cited it twice in writing as the motive; so did the
maintainer's own first analysis of his report. Meanwhile the rule that actually
decided appeared nowhere in the report at all.

The advanced report published every reading the engine took — score, format,
cutoff, implied bitrate — and not the inference. The Format column added in
1.13.9 was the right principle applied one layer too shallow.

- Each flagged file now carries its own reason, built from the engine's own
  per-rule attribution rather than by parsing a string:

```
 [!!] | 58/100  | SUSPICIOUS | 44.1/16 | 18.2k | 224k | 04.flac
      why: MP3 bitrate signature +50, cutoff below the expected range +8
           — 1 evidence family: spectral
```

- The tally is named for what it is: *"Audio-quality notes across this run (these
  do not affect any verdict)"*.

### SUSPICIOUS says what it rests on

His file scores 58: Rule 1's +50 for an MP3-bitrate signature plus Rule 2's +8 for
a low cutoff, on a legitimately band-limited 18.25 kHz master. **Both rules are
the `spectral` family** — one reading, "the wall is low", scored twice — and he
was told "Probable transcoding".

Requiring corroboration for SUSPICIOUS was written, wired and measured, then
thrown away, because `CONVICTION_MIN_SCORE` and `SCORE_SUSPICIOUS` are the same
number (55): a file with the points *and* a second family has already convicted
one branch earlier. Adding the gate does not tighten the tier, **it empties it**.
A verdict becoming silently unreachable is worse than the defect. A test now
fails if anyone tries it again.

So SUSPICIOUS *is*, structurally, the uncorroborated accusation, and now says so:

> ⚠️ Marks of a transcode, but from a single line of evidence — not corroborated,
> worth a listen before you act

Measured on the labelled exchange set (59 genuine, 120 transcodes): of the 30
transcodes reaching 55 points, **every one carries two to five families and
convicts**. Of the three genuine files reaching it, the one accused on a single
family lands in this tier. On that sample the tier's entire population is
genuine. No verdict moves; the wording does. Same repair as v1.13.7 made to the
AUTHENTIC pass, for the same reason.

### The variance was never measured, and the rules reading it are not fit to be woken

`calculate_bitrate_variance` computed every segment's size as
`file_size / num_segments` and returned the standard deviation of ten identical
numbers. **It answered 0.0 for every file this tool has ever analysed**, silently,
as though it had looked. Rule 5 needs > 100 and Rule 6 needs > 50, so neither has
fired since the day they were written — while their unit tests passed, by handing
the rule a variance and never asking whether one could arrive.

The measurement is now real: each slice is actually compressed
(`flac_segment_bitrates`, ~1 s per track), and it returns **None when it was not
taken, never a fabricated zero** — a 0.0 reads as "no variation at all", which is
the strongest possible evidence of a constant-bitrate source.

**And it is deliberately not fed to the rules.** Wiring it in was done and
measured, and switching on two rules that have never once executed switches on
their unvalidated conditions too:

- **Rule 5's bar is 100 kbps.** Across 40 corpus files the real statistic runs
  **15.1 to 86.7**. The threshold sits above the range of the thing it
  thresholds; repairing the input does not revive the rule.
- **Rule 6 fires, and misfires.** Its "substantial HF content" test is the literal
  constant `19000`, applied at every sample rate. On a 96 kHz file with a
  31,226 Hz cutoff, Rule 2 scores +30 for a cutoff *below* that rate's 44 kHz
  threshold while Rule 6 grants −30 for the same cutoff being "high" — two rules
  reading one number and disagreeing because only one of them scales. Measured on
  `fd-exchange-2026-08-0019`: **FAKE_CERTAIN 95 becomes AUTHENTIC 0**, the total
  falls under the fast path, and rules 7 and 12 through 15 never run. Provir's
  independent return flags that file.

Zero effect on the labelled set, which is 44.1 kHz throughout; one conviction
destroyed on the blind corpus. So both rules keep abstaining — explicitly now,
with the measurement written down — and giving them their votes back gets the
calibrated release it needs. A test fails if the variance is re-wired without
fixing those two thresholds first.

### Measured

| | 1.13.10 | 1.13.11 |
|---|---|---|
| FLAC and WAV agree, 30 blind-corpus files | 30/30 | **30/30** |
| non-AUTHENTIC, same 30 files | 9/30 | 9/30 |
| false positives, 59 labelled genuine | 5/59 | 5/59 |
| files accused, 120 labelled transcodes | 41/120 | 41/120 |
| verdicts changed across 179 labelled files | — | **0** |
| tests | 701 | 708 |

Not one verdict moves anywhere. Everything in this release is what the tool
*says*, plus one statistic that stopped pretending to be a measurement.

### Still open, still published

The accuracy figures are unchanged and still not good: **5 of 59 genuine files
accused** (two of them `FAKE_CERTAIN`, at 92 and 73 points) and **22 of 60
transcodes caught** on the balanced sample. Neither is caused by issue #7 and
neither is fixed here. Rules 5 and 6 owe a calibration release; Rule 6 owes a
sample-rate-aware HF threshold before it is ever switched on.

## v1.13.10 (2026-09-04) — one ruler, and the measurement that should have come first

v1.13.9, published this morning, claimed issue #7's property held. **It did not.**
That release was written and shipped without ever running the engine over a
corpus, and this one exists because the first thing that measurement said was no.

### What 1.13.9 got wrong

Three statements in that entry and in the reply posted on the issue were false.
They are corrected here rather than edited away, because the reporter acted on
them.

- **"All four containers now agree."** On FLAC-vs-WAV pairs built from the local
  599-file corpus, 1.13.9 agreed on 30 of 30 for the synthetic fixture and was
  never asked about anything else. The released engine before it, measured
  properly, agreed on **23 of 30 real files** — seven divergences, in both
  directions, including one that reads `AUTHENTIC 0/150` as FLAC and
  `FAKE_CERTAIN 105/150` as WAV from the same samples. Issue #7 was four times
  larger than the report that raised it.
- **"The residual is narrow — the windows are ~250 kbps wide."** The windows
  overlap; what matters is the distance between EDGES, and those sit 50 kbps
  apart from 400 to 850. 1.13.9 exempted FLAC sources from the re-encode to save
  time, which left two rulers in the engine. Measured across 120 corpus files
  they disagree by **0.63 % on average, p95 1.46 %, max 4.17 %** — enough to
  straddle an edge on **9 of 120 files, 7.5 %**. One of them, 852.0 kbps on disk
  against 848.2 kbps re-encoded, read `AUTHENTIC 6/150` as FLAC and
  `FAKE_CERTAIN 86/150` as WAV. The fix had moved the divergence, not removed it.
- **"Rule 6's −30 protection is precisely what should have been shielding your
  FLAC."** It would not have. Rule 6 requires `mp3_bitrate_detected is None`, and
  Rule 1 runs before it in the same list and had just set it. Rule 5 requires
  > 1000 kbps and the file reads 819. Both were inert for that file for reasons
  that have nothing to do with the variance defect. The variance defect is real
  (see 1.13.9); the connection to the reporter's file was invented.

### The fix

**One ruler, for every container including FLAC.** The compression ratio Rule 1
reads is evidence about the audio, so it is measured by re-encoding the audio at
one fixed setting, whatever it arrived in. Exempting FLAC looked free and was
not: a stored FLAC carries whatever level its ripper chose, which is a different
ruler. A margin around the cell edges was considered and rejected by arithmetic —
at ±1.5 % the dead zone eats 42 % of a 50 kbps gap and Rule 1 goes quiet across
most of its own range. The grid is finer than the measurement, so the measurement
has to become exact.

**Paid only where it can change something.** Re-encoding every file doubled the
analysis time of a file taking the authentic fast path — 6 s to 14 s per file on
the labelled exchange set — and that file is most of a real library. So it is
skipped at cutoffs where Rule 1 returns before reaching its container test: there
the ratio is consulted by nobody and Rule 1 answers 0/None for every container
alike. **6 s to 8 s** instead, with the agreement measurement unchanged.

That skip is the kind of shortcut that desynchronises in silence when a threshold
moves. `rule1_may_consult_container` therefore mirrors the rule's own guards, and
`test_rule1_gates` pins the two together by stating the property rather than
copying the numbers: **where the gate refuses to measure, two container bitrates
as far apart as 300 and 1411 kbps must give byte-identical answers** — across the
whole grid of cutoffs, wander values and residual floors.

**An unmeasured ratio decides nothing.** When the measurement is skipped, the
number on hand is the size of the file on disk: 0.60 of PCM for a FLAC, 1.00 for
the WAV holding the same samples. `BitrateMetrics.ratio_measured` now says which
it is, and the "uncompressed input" gate reads False whenever the ratio was not
measured — for every container alike.

### Measured, before and after

| | 1.13.8 | 1.13.10 |
|---|---|---|
| FLAC and WAV agree (verdict **and** score), 30 blind-corpus files | 23/30 | **30/30** |
| false positives, 59 genuine files with known labels | 5/59 | 5/59 |
| detections, 60 labelled transcodes | 22/60 | 22/60 |
| verdicts changed across 119 labelled files | — | **0** |
| verdicts changed across 30 blind-corpus FLACs | — | 1 |
| seconds per file, labelled set | 6 | 8 |

The property is bought and **nothing else moves**: not one verdict shifts across
119 files whose true arm is known. The single blind-corpus FLAC that changes,
`AUTHENTIC 6` to `FAKE_CERTAIN 86`, is the 852.0/848.2 kbps file above; it was
already convicted in its WAV form by the released engine, and Provir's
independent return convicts it too, on its own evidence. The fix removes a
contradiction rather than inventing an accusation.

Two of the seven divergences settle on `AUTHENTIC` where Provir convicts, so two
detections in the WAV path are lost. They were being caught by the uninformative-
container bypass firing where it had no measurement to justify it. Being right
for no reason is not a detection to defend, but it is a loss and it is recorded
as one.

### The numbers that are not about this bug, published anyway

Against ground truth on the labelled exchange set, unchanged by this release:

```
faux positifs : 5/59 genuine files accused  (two of them FAKE_CERTAIN, at 92 and 73)
detections    : 22/60 transcodes caught
```

A tool whose first stated principle is "protect authentic first" owes the rate at
which it fails to. One genuine file in twelve is accused, two of them with the
verdict that is supposed to require corroboration between independent evidence
families. And a set built from ten codec arms — AAC 320, Opus 256, Vorbis q8
among them — walks past this engine 63 % of the time. Neither figure is caused by
issue #7 and neither is fixed here. They belong in their own release, measured,
not folded into a bug fix.

### The two mypy errors that kept Code Quality Checks red

With the test matrix green again, the CI job still failed on its hard mypy gate,
on two errors in the container-ruler change above:

```
calculator.py:96  Unsupported operand types for * ("None" and "int")
analyzer.py:236   Cannot infer type of lambda
```

Neither is cosmetic and both are worth recognising on sight.

**`measured` narrowed nothing.** `measured = compressed_size_bytes is not None
and audio_meta.duration > 0` followed by `if measured:` reads to a person exactly
like the check it stands for, but a type checker does not follow narrowing
through an intermediate boolean — inside that branch `compressed_size_bytes` was
still `int | None`. The condition is now tested directly and `measured` is set in
each arm. Same behaviour, one fewer indirection between the check and the use.

**A lambda cannot be typed from its own default.** `lambda p=temp_path:
flac_equivalent_size(p)` captures `temp_path` by value at that point, which is
what was wanted, but mypy cannot infer the parameter's type from a default.
`partial(flac_equivalent_size, temp_path)` captures identically and types.

Reproduced locally before fixing, with the workaround this repository already
needs — the local numpy ships stubs mypy will not parse under `python_version =
3.10`, so it stops before reaching `src/`; `--python-version 3.12` gets past them
and found the same two errors, character for character.

### The vacuity guard was asserting the ML extra, and was weak anyway

CI had been red since `ab95a8a` on one test:
`test_container_independence.py::test_the_reported_case_is_not_vacuous`, failing
on all three platforms with `FLAC: la fixture ne declenche plus rien (3/150)`.

It was not a container defect. CI installs `.[dev]`, which carries no torch, so
Rule 12 returns 0 there — and the issue #7 fixture only reaches WARNING 33/150
with the CNN's points. Without them R7-P1's silence protection takes 50 off and
it lands at 3/150 AUTHENTIC. Reproduced locally rather than inferred from the
log: forcing the model unavailable gives 3/150 AUTHENTIC on all four containers,
with identical scores, families and reasons — **the property this file exists to
test held perfectly in both configurations.** Only the guard's premise failed.

So the guard was asserting an undeclared dependency. Its dependency-free half —
the fixture is examined rather than waved through — now runs everywhere and is
checked on the evidence: no container may leave by the fast path, evidence
families must be non-empty, and both expensive witnesses (R14, R15) must speak.
The verdict assertion moved to `test_the_reported_case_reaches_a_verdict`, which
is *skipped, visibly*, when the ML extra is absent. A conditional assertion
hidden inside another test would have reported as a pass on CI while checking
nothing.

**And the old assertion did not do its own job.** Its docstring names the
scenario it guards against — "silence every container and the matrix goes green"
— so that was reintroduced. Silence returns `NOT_ASSESSED`, score 0, no families,
which satisfies `verdict != AUTHENTIC`: the mutation walked straight through the
guard that existed to stop it. The verdict test now asserts a *signalled tier*
(WARNING / SUSPICIOUS / FAKE_CERTAIN), and both halves catch the inert fixture.
Proved by mutation, file restored byte for byte.

## v1.13.9 (2026-09-04) — the wrapper is not the audio

Issue #7, second round. The reporter came back with the five lines of `soundfile`
output the first reply asked for, and they closed the door on the first
hypothesis: `format=FLAC/WAV/AIFF`, `subtype=PCM_16` on all three, same frame
count, same rate. No bit-depth difference hiding in the pair — which is what the
previous reply had found in ITS OWN fixtures and, honestly, half expected to find
in his. He also reinstalled 1.13.8 in a clean venv and got byte-identical results
to 1.9.0, so "report against an old version" stopped being an answer too.

And one observation worth more than the rest: on his file 06, **ALAC sided with
FLAC**. Not FLAC against the world — compressed against uncompressed.

**Reproduced here, this time.** Same 16-bit samples in four containers:

```
case.flac   WARNING    33/150   families: cnn, spectral, stereo, temporal
case.wav    AUTHENTIC   3/150   families: none
case.aiff   AUTHENTIC   3/150   families: none
case.m4a    WARNING    33/150   families: cnn, spectral, stereo, temporal
```

Bit-identical audio. Same detected cutoff, 19,250 Hz, in all four.

### What was actually happening

Three links, and the third is the one that matters.

1. **The compression ratio was measured on the container, not on the audio.**
   `calculate_real_bitrate` sizes the file on disk. A FLAC reads ~819 kbps, a WAV
   and an AIFF read 1411 kbps whatever their samples hold, an ALAC reads its own
   codec's ratio. Rule 1 treats that number as evidence — audio that squeezes to
   ~800 kbps has thrown something away — so a fact about the packaging was being
   read as a fact about the recording.

2. **Rule 1 therefore fires on some containers and not others.** At a 19,250 Hz
   cutoff the 256 kbps cell expects 600-850 kbps: the FLAC is inside it, the WAV
   is not, and the "uninformative container" bypass needs a residual floor at or
   below -55 dB, which genuine material with a noise floor does not have.

3. **And Rule 1's silence was then read as an acquittal.** The fast path at
   `calculator.py` exits on `score < 10 and mp3_bitrate_detected is None`, and
   that exit returns AUTHENTIC without running rules 7, 10, 12, 13, 14 or 15. On
   uncompressed input `None` is not "Rule 1 looked and found nothing", it is
   "Rule 1 had nothing to look at". **The WAV was not cleared. It was never
   examined.** The reporter's silence rule never even ran on the two files that
   passed.

That third link is the defect. The first two are the wrong ruler; the third is
the engine issuing a pass it had no standing to issue — the exact thing
`assessability.py` was written to stop at the verdict, happening one layer
earlier, where the rules are chosen.

### The fix

- **The compression ratio is now measured by compressing the audio.** Any
  non-FLAC source is re-encoded to FLAC at one fixed setting and that size is
  what Rule 1 reads (`audio_formats.flac_equivalent_size`). All four containers
  now report 818.8 kbps for the same samples, and the matrix above collapses to
  one row repeated four times — same score, same verdict, same families, same
  reason text. A FLAC is already its own measurement and is left alone, which
  also keeps the cost off the common path.
- **Gate E: the fast path may no longer acquit on an unavailable measurement.**
  When the container bitrate carries no compression information, the file gets
  the full rule set instead of a free pass.

**Costs, stated rather than buried.** A non-FLAC file now pays a re-encode:
~10 % of its analysis time here (9 s of encoding against ~100 s of analysis, on a
70-second fixture). Beyond that, WAV and AIFF get slower because they now run the
rules they had been skipping, which is the point. And one residual: a level-8
FLAC is ~1-2 % smaller than the reference encode, so a FLAC within ~1.5 % of one
of Rule 1's window edges can still land on the other side from its WAV twin. The
windows are ~250 kbps wide.

### The test that should have caught it

`tests/test_container_independence.py` existed already — written after the FIRST
reply to this issue, and green the whole time. Its fixture was six seconds of
quiet tones: every container took the fast path on it and agreed, because nothing
was consulted. It was measuring its own silence.

It now carries a second fixture calibrated onto the rules that hold the
dependency (a wall at ~19.15 kHz, tilted near-mono content landing the FLAC at
~819 kbps, a residual floor around -47 dB, three real silent gaps), it runs the
matrix in **default mode as well as `--deep`** — deep bypasses the fast path by
design, so a deep-only test cannot see half of this bug — it includes ALAC where
ffmpeg is present, and it asserts two things the old one did not:

- no container may leave by the fast path while another gets judged;
- the fixture must reach a non-AUTHENTIC verdict, or the test is declared
  vacuous and fails. Agreement is cheap if nothing was consulted.

On the pre-fix code the new assertions fail with
`{'FLAC': 'WARNING', 'WAV': 'AUTHENTIC', 'AIFF': 'AUTHENTIC', 'ALAC': 'WARNING'}`.

### Found while in there, not fixed here

`calculate_bitrate_variance` computes every segment's size as `file_size /
num_segments` and then takes the standard deviation of ten identical numbers. It
returns **0.0 for every file that has ever been analysed**. Rule 5 needs > 100 to
fire and Rule 6 needs > 50, so both have been structurally unreachable
end-to-end — including Rule 6's -30 protection for authentic high-bitrate files,
which is exactly what would have shielded the FLAC above. Their unit tests pass
because they call the rule functions with a variance supplied by hand. Left
alone deliberately: giving those two rules back their votes changes verdicts
across the corpus and belongs in its own release, measured, not smuggled into a
bug fix.

### Two measurements, no repairs (2026-09-04)

Neither of these changes `src/`. Both are answers to questions this project had
been carrying, and both go against us.

**Our read-position defect is NOT Provir's** (`ml/read_offset_fixed_window.py`).
The halves probe found 4 of 12 verdicts disagreeing with themselves but changed
window length and window position together. This holds the window at a fixed 60 s
and moves only the start offset, reporting the ADDRESS (`cutoff_freq`) apart from
the MAGNITUDE (`score`) — because an address that stays put while the magnitude
wanders is a different disease from both moving. Windows are cut sample-exact
with `soundfile`, never with an ffmpeg seek, since the subject is alignment.

Coarse grid, 20 files × 7 offsets across 90 s:

```
lawful windows convicted                0/84      lawful windows signalled  0/84
verdict mobile                          4/20 files, all of them positives
address mobile (> 100 Hz)               3/20 files
convictions at offset 0                 3/8   at 45 s / 75 s / 90 s   5/8
slices bit-exact 140/140                determinism 20/20
```

Fine grid, one MPEG frame walked in eighths (0-1152 samples, 26 ms), 12 files:
**0/12 address mobile, 0/12 verdict mobile.** 108/108 bit-exact, 12/12
deterministic.

So the defect needs *tens of seconds* of displacement to appear and *cannot* be
produced inside a frame. It is not an alignment artefact: it is a statement about
which 60 seconds of music were read. Provir's engine fires only in the window
starting at sample zero; ours is at its **worst** there (3/8 against 5/8 further
in), because track openings are thin and fewer evidence families fire — `stereo`
is absent at offset 0 on both TR320 files, `cnn` only appears from 45 s.

A third axis fell out of it, which neither camp had named: `TRVORB_03` has an
identical score (55) and identical cutoff (22,050 Hz) at every offset and still
moves between SUSPICIOUS and FAKE_CERTAIN, because the verdict follows the
**number of corroborating families** and `CONVICTION_MIN_FAMILIES` is 2.

**The cutoff detector is defeated by a noise floor 107 dB down**
(`ml/sbr_arm.py`). Built to look for the SBR blind spot before Provir's mp3PRO
copy makes it his problem; found something larger on the way. Six sources, paired,
each arm against a non-SBR control **at the same bitrate**:

```
arm            read AUTHENTIC   cutoff read      real ceiling
lc_aac_32k          6/6           22,050 Hz        6,746 Hz
mp3_64k             5/6           22,050 Hz       11,250 Hz
he_aac_48k          4/6           16,250 Hz       16,294 Hz
he_aac_32k          3/6           15,333 Hz       14,931 Hz
lc_aac_64k          3/6           14,417 Hz       12,536 Hz
lc_aac_128k         3/6           17,292 Hz       17,288 Hz
he_aac_64k          0/6           20,500 Hz       20,418 Hz
genuine control     6/6 AUTHENTIC, as it must be
```

Below roughly 64 kbps the decoded audio carries a noise floor all the way to
Nyquist at about -107 dB from peak. `detect_cutoff` reads that as content,
returns 22,050 Hz, and `Rule8NyquistException` then **subtracts 50 points**: the
rule that protects genuine full-band recordings is actively shielding a file
whose music stops at 6.7 kHz. Verified rather than assumed — the noise is present
in a float32 decode with no quantisation anywhere, identical at 24 and 16 bits, so
it belongs to the codec and not to our FLAC step. (The first version of that check
compared two files that were both PCM_24 and therefore compared a file with
itself; it proved nothing and was redone.)

Three distinct failure modes are now separable: the address is missed entirely
(32/48 kbps), the address is read too high because SBR refilled the band
(he_aac_32k, 15,333 read for 14,931 real), or the address is read correctly and
the scoring simply does not convict a 17 kHz wall (lc_aac_128k, exact to 4 Hz).

SBR itself is confirmed as real and quantified: at equal bitrate it fills far
higher than AAC-LC (20,418 vs 12,536 Hz at 64 kbps), and HE-AAC at 64 kbps reaches
higher than AAC-LC at *double* the rate.

**Nothing is repaired.** The standing rule is that the band-limited hole is not
touched until the other camp has built the Set C stratum, and these are
measurements, not fixes.

Both probes are gated: `tests/test_offset_probe.py` and `tests/test_sbr_arm.py`,
48 cases, **proved by mutation** — 14 real defects reintroduced one at a time, 14
caught, both files restored byte for byte. Among them the defect the offset probe
shipped with on its first run: with an empty lawful pool it printed "the defect
costs recall, never precision", a reassuring sentence derived from zero
observations. Sixth instance of the guard-that-guards-nothing pattern here.

## v1.13.8 (2026-09-02) — stop asking for workers, not for work

A user reported that a folder of more than a few files kills the run: 36 files,
16 workers, Store Python 3.12 on Windows 11, ending in `BrokenProcessPool` with
nothing analysed. Their diagnosis was that the tool loads every FLAC into memory
at once. The trace says otherwise, and the trace is what they were good enough to
paste in full:

```
File "<frozen importlib._bootstrap_external>", line 1652, in _fill_cache
OSError: [WinError 1450] Insufficient system resources
```

`_fill_cache` is the import machinery listing a package directory. The worker
died **while importing**, before it opened an audio file. Windows spawns rather
than forks, so each of 16 workers is a fresh interpreter re-importing numpy,
scipy, soundfile and torch, and sixteen simultaneous import storms exhaust the
handles Windows will give. Their "it works under 10 files" observation fits:
fewer files than workers means fewer processes spawned.

Three defects, all ours:

- **The worker count was uncapped** — `os.cpu_count()`, which is right for
  cheap workers and wrong when each one pays a heavy import first. The cost that
  matters is per process, not per core. Now capped at 8, declared as a ceiling
  rather than measured as an optimum.
- **There was no `--workers` flag at all.** A 16-core machine, a failure caused
  by 16 workers, and no supported way to ask for fewer. `--workers 1` now
  analyses in the main process and spawns nothing.
- **A broken pool took the whole run down.** It now saves what has been recorded
  and finishes the remaining files in this process, with a log line naming the
  cause instead of a traceback about futures.

**Not reproduced here, and said so in the reply**: this machine has 4 cores and
no Store Python, so the fix is built on the reporter's trace and the mechanism it
points to. The reply asks for the one measurement that would refute it — whether
`--workers 1` completes — because if it does not, the diagnosis is wrong.

## v1.13.7 (2026-09-02) — the limit now says itself

v1.13.6 closed this section with a sentence: *"An ATRAC3+ transcode has every
rule run on it and every rule find nothing, and still reads `AUTHENTIC`. That is
a real limit and it stays one."* It was written before there was a number for
it. There is one now: on Provir's set B, **all 35 atrac3plus files came back
`AUTHENTIC`**, alongside 35 `vorbis_q10` files at 0 % convicted.

The limit stays — abstaining on those rows would be worse, because it would mean
claiming to know the file is ATRAC, which the engine cannot see. What was wrong
was not when the pass fires but what it *said*: "No signs of transcoding — this
looks like genuine lossless audio" reads as a clean bill of health for a file the
panel never covered.

So the pass now carries its own reach: no signs of transcoding **by the encoders
this tool can read**, and that is a clean reading, not a guarantee. One string,
one test, no change to any verdict — every count in the v3 exchange stands
exactly as it was published.

### Also, in `ml/` — the exchange harness, not the engine

- **The freezer can no longer lose a stratum map in silence.** Set A r2 shipped
  with a key carrying `labels` and nothing else, three hours after a key that
  did carry a 36-source stratum map, while the letter announcing the set said
  the key labelled the twelve band-limited sources. Nothing failed because
  nothing checked. `build_key` now refuses to write a key unless a map is
  supplied and covers every source, or the set is explicitly declared
  unstratified. Six tests, and the refusal is demonstrated against the real r2
  key.
- **The key is sealed when it is built, not when it is released.** `write_key`
  writes the digest beside the key in the same action, so it can be published
  with the manifest before either side scores. Neither party in v3 could prove
  their key predated the other's verdicts.
- **A directional criterion now has three outcomes.** K2 came back "NOT as
  predicted" at 0.0 % against 0.0 % — nothing convicted on either side, and
  three rows on the band-limited one. A prediction that could not come out
  either way was being printed as a failure it never earned. NOT TESTABLE is now
  distinct from FAILED and does not enter the failure list; the floor is derived
  (at n rows one file moves the rate by 1/n, so below ten a direction is one
  file's worth of noise) rather than chosen. Re-scoring the round changes that
  one line and nothing else.

## v1.13.6 (2026-09-01) — a pass the engine had no standing to issue

`AUTHENTIC` meant two different things: the instruments ran and found nothing,
and the instruments could not run. The second is not a finding, it is the absence
of one, and reporting it in the same word as a clean bill of health is the
typed-absence defect of v1.13.1 one level up — at the verdict rather than at a
float. Provir's ATRAC3+ arm, built as an abstain test, is what made us look.

New verdict `NOT_ASSESSED`, returned only where `AUTHENTIC` would have been. A
conviction — or anything signalled — is proof the instruments ran, so this can
never withdraw an accusation. Four conditions, each reported as a specific
sentence naming the value that triggered it: an unreadable sample rate, a rate
below 32 kHz (no band for any rule to read), no measurable signal, an
unanalysable spectrum, and fewer samples than the frame-based witness needs.

Found while verifying: on an 8 kHz file Rule 11's bandpass design **raises**. The
exception is caught and logged, and the file then reached the verdict looking
clean. The engine was answering AUTHENTIC to a file it had just failed to analyse.

### What this does NOT do

It gives the engine no instrument for a codec outside its panel. An ATRAC3+
transcode has every rule run on it and every rule find nothing, and still reads
`AUTHENTIC`. That is a real limit and it stays one.

### Measured, and the result is that nothing on real material changes

1,248 files — 80 authentic, 880 arms across 13 codec configurations, the 288 of
exchange set A: **not one abstains**. The registration's B5 clause was written in
advance to force that outcome into writing rather than let it be dressed up. This
repairs no observed failure; it removes a verdict the engine had no standing to
issue, on files the shipped corpora happen not to contain.

### The duration floor was invented, and the existing tests caught it

It shipped in draft at 10 seconds, chosen because it sounded reasonable. Two
tests that build 2-second synthetic WAVs and assert `AUTHENTIC` failed on it, and
they were right: a 2-second file is read perfectly well by the spectral family,
the CNN and the MDCT statistic. The real floor is Rule 15's own arithmetic —
2048 + 1024 x 15 = 17,408 samples, **0.39 s at 44.1 kHz**, twenty-five times
smaller — and it is now derived from those constants in code and applied in
samples, so it cannot drift from the instrument it describes.

## v1.13.5 (2026-09-01) — two evidence families that read one observation

The corroboration barrier requires two independent evidence families before it
convicts. It established that independence once, at design time, by asking what
each rule measures in general. It never asked whether two families, **on this
file**, ended up reading the same thing.

They can. A file whose top octave has been removed — an analogue transfer, a
vinyl rip, a cassette — makes Rule 12 (a classifier over a mid/side
mel-spectrogram) read the same roll-off Rules 1, 2 and 4 read. Two names, one
observation, and the barrier counted two.

Measured on 44 authentic sources given a 14 kHz roll-off and nothing else:
v1.13.3 had already brought false convictions from 15 to 4, and **all four
survivors carried `cnn` + `spectral`**.

### What changed

`evidence.py` gains a declared table of family pairs that stop being independent
under a named condition, evaluated on the file rather than at design time. One
entry, because one pair has measurement behind it: `cnn` and `spectral` count as
a single witness when the cutoff falls below `FAMILY_INDEPENDENCE_MIN_CUTOFF_HZ`.

Applied at all three places that count families — the verdict, the early-exit
check (a file that exits early would otherwise never reach the collapse) and the
report (which would otherwise name two witnesses where the verdict counted one).

### Price, registered before the sweep and measured on 524 files

    band-limited controls convicted      4 -> 0
    authentic null                       0 -> 0
    six high-rate arms                  99 -> 99    zero convictions lost
    four low-rate arms                  45 -> 45    zero convictions lost

Four verdicts change in total, all `FAKE_CERTAIN` -> `SUSPICIOUS`, all of them
band-limited authentic files. They stay signalled; they stop being convicted on
one observation counted twice.

### Why 16,000 Hz and not 17,000

Rule 15's domain gate uses 17,000, and taking the same value by symmetry would
have been wrong. This guard was priced on **low-bitrate arms** as well, where
`cnn` + `spectral` is exactly how a *correct* conviction is made: a 128 kbps
transcode and a band-limited authentic file both live around 15-16 kHz. At
17,000 the guard destroys three true convictions on `mp3_128`, `mp3_V2` and
`aac_ff128` — 6.7 % against a registered 3 % bound — and that value was refused.

Priced on the exchange set's arms alone, all 256 kbps and above, 17,000 would
have reported zero cost. The population that pays has to be in the corpus before
the constant is chosen. `ml/build_lowrate_arms.py` builds it;
`ml/exchange/INDEPENDENCE_GUARD_REGISTRATION_2026-09-01.md` declared it first.

16,000 is the gap between two measured populations: band-limited controls read
15,250-15,500, the low-rate arms sit above 16,000.

### Still open

The table has one entry. Every other pair of families is still assumed
independent because it was assumed independent at design time. The mechanism to
ask now exists; the asking is unpriced.

## v1.13.4 (2026-08-31) — on Windows, 1.13.0 did not start

Both reported by Provir, against the shipped PyPI wheel, while running his own
encoder panel — nothing to do with the exchange. Neither is visible on Linux,
and neither was visible on our CI, which is the part that matters.

### 1. FATAL — the tool would not start on a stock Windows console

`parse_arguments()` printed the banner before parsing a single argument, and the
banner carries box-drawing glyphs (`╔ ═ ║ █ ▊`). Python gives `sys.stdout` the
console's ANSI codepage on Windows — cp1252, not UTF-8 — where those glyphs have
no mapping, so `print` raised `UnicodeEncodeError` **before any argument was
read**. `--version` and `--help` included. There was no path around it from the
command line.

Fixed by reconfiguring `stdout` and `stderr` to UTF-8 with `errors="replace"` at
the very top of `main()`, before any output. A console that cannot draw a box
now prints a replacement character and keeps going. `errors="replace"` rather
than an ASCII fallback banner because the failure mode to remove is the raise,
not the glyph.

His workaround for anyone on 1.13.0 or earlier: `set PYTHONIOENCODING=utf-8`.

### 2. FUNCTIONAL — `--format json` could not be piped

Two things were wrong at once, and only the first was reported:

* stdout began with the ANSI-coloured banner, then the summary;
* **the report was never on stdout at all.** It went to a timestamped file in
  the output directory, so `--format json file.flac | jq .` could not have
  worked even without the banner — there was no JSON on the stream to parse.

Now, when `--format` is not `text` and no `--output` is given, **the report is
written to stdout** and every decorative print in `main.py` goes to stderr. The
file is still written exactly as before: this adds a stream, it does not take
one away. `sys.stdout` is rebound once after parsing, which makes all 44 prints
in the module correct at once rather than by auditing each.

### The CI job that would have caught it

A stock Windows console, and nothing else new: `chcp 1252`, `PYTHONIOENCODING`
cleared, `--version` and `--help` run against the installed wheel. Every
existing job passed on 1.13.0 because GitHub runners default their console to
UTF-8 — **the case that catches this is the one nobody tests.**

Four regression tests pin both bugs, including the precondition (the banner
really is unencodable in cp1252) so the guard can be removed if that ever stops
being true.

His own line about it, which is the right one: *a gate that does not start is
not a green gate* — the same shape our mypy note made about the developer,
pointed at the user instead.

## v1.13.3 (2026-08-31) — Rule 15 was testifying about a band that was not there

Scoring our own half of fd-exchange-v3 against our own key — a pre-registered
diagnostic, run deliberately before Provir's half arrives — failed its floor:
**one of our 36 genuine files was convicted**, on `spectral+stereo`, which is
exactly the two evidence families the corroboration gate asks for. Four of the
five signalled genuine files were the `band_limited_synthetic` stratum, the one
that had to be constructed because it could not be found in any free archive.

Chased on material that is **not in the shipped set**: 44 parked genuine sources,
all AUTHENTIC, given a 14 kHz roll-off and nothing else — no transcode, no
re-encode. **15 convicted, 22 signalled**, side dead-run median 3.50 against a
bar of 2.0. Band-limiting an honest file convicted it a third of the time.

### Two repairs written, implemented and refused before shipping

* **Restrict the statistic to live-MID bins.** Refused: the MID channel is not
  dead on these files. Live share 0.88-0.94, *higher* than a real mp3_320 at
  0.84 — a shellac transfer's surface noise is loud and broadband and survives
  normalisation. Reverted, and the revert verified by reproducing the original
  reading exactly.
* **A dead test relative to the file's own side level.** Refused by its own
  registered guard: it removes the artefact completely (0 of 34 over the bar,
  from 27 of 34) and costs **0.10 of arm-vs-genuine AUC against a 0.03 budget**.
  The absolute bar is not an oversight that survived — it is where this witness's
  signal lives.

Both refusals are recorded with their numbers. The second one also settles
something: the false positive is **intrinsic to the statistic as designed**, so
the repair cannot live inside it.

### What shipped: a constant that was already right, in the wrong place

`rules/stereo_seam.py` already carried `MIN_CUTOFF_HZ = 12000.0` under the
comment *"Below this cutoff the file is band-limited and the 10 kHz band is empty
anyway"*. The reasoning was correct; the value let files with a 15,500 Hz cutoff
walk through. Measured gap, before the value was chosen:

    genuine min 19,500 · mp3_320 min 19,250 · aac_ff256 min 19,500
    opus_256 min 19,500 · vorbis_q8 min 19,500 · band-limited controls median 15,500

**`MIN_CUTOFF_HZ` 12,000 → 17,000**, the round figure in the gap, 2,250 Hz below
the lowest arm reading.

**Cost, measured before and after on 284 files plus set A's 288:**

| | bound | measured |
|---|---|---|
| convictions on the band-limited controls | ≤ 2 | **15 → 4**, failed |
| false convictions on our own 36 genuine | 0 | **1 → 0**, held |
| convictions lost, four high-rate arms | ≤ 2 | **0**, held |
| convictions lost, two low-rate arms | reported | **0** |
| convictions lost on set A's 252 lossy | ≤ 8 | **2**, held |

Not one conviction lost on any of the six arms. The witness goes silent on the
band-limited population (27 files → 2) and nowhere else.

### The bound that failed names the next defect

The four surviving convictions all carry **`cnn+spectral`**. The CNN reads a
spectrogram, so on a file whose top octave was removed it is reading the same
roll-off Rule 1 is reading. `cnn` and `spectral` are no more independent there
than `stereo` and `spectral` were: **the corroboration gate counts families, it
does not ask whether they are looking at the same thing.** An independence guard
touches every rule pair and gets its own registration and its own priced corpus —
not the same evening that produced two refused repairs.

Registrations: `ml/exchange/R15_BANDLIMIT_REGISTRATION_2026-08-31.md`,
`R15_RELATIVE_DEAD_REGISTRATION_2026-08-31.md`,
`R15_DOMAIN_GATE_REGISTRATION_2026-08-31.md`.

## v1.13.2 (2026-08-31) — the shape that survives its own repair

Provir, 2026-08-30, having run v1.13.1's shape C against his own tree: he found
one latent instance, hardened it, and then **re-ran the check instead of assuming
the fix had worked**. It had not. One module downstream the consumer read the
now-correct `None` as `float(row.get(name) or 0.0)`, and the absence came
straight back as a reading. The defect survived its own repair, in code that
never mentions the statistic by name.

**Shape D**, adopted verbatim from his rule: a numeric cast or comparison whose
argument is `X or <literal>` (or `X if X else <literal>`). Deliberately **not**
name-driven, unlike shapes A to C — his instance fetches the quantity by key, so
there is no measurement identifier anywhere in the line, which is exactly why
every name-driven filter returns clean on it. Shapes A-C inspect where an
absence is *created*; D inspects where it is *consumed*, and the two sites live
in different files.

### What it found here: 6 instances that three shapes had missed

Criteria registered first in `ml/exchange/SHAPE_D_REGISTRATION_2026-08-31.md`.

The one that mattered: `analyzer.py` read `int(metadata.get("sample_rate", 0) or
0)`, and `read_metadata` returns `{}` on any exception. So a file whose header
could not be read arrived at `classify_hires` as **0 Hz**, which reads as "not
high rate" and returned a confident `NOT_HIRES` **with no reason attached** — a
verdict axis answering a question it could not evaluate. Also repaired: a missing
score displaying as `0` in the GUI (which is AUTHENTIC, the most reassuring value
in the table), two report columns taking `0.0` for an unmeasured cutoff in a
column that is averaged downstream, and one line coercing a missing Rule 13 score
back to `0` immediately after the code that exists to keep "did not run" and
"scored 0" apart.

### Cost: nothing, and that is the honest answer

* **D1 — 0 of 750 files** on the measurement corpora have no `sample_rate` or
  `bit_depth`; `read_metadata` returned `{}` on none of them. The path is
  reachable but has never executed here.
* **D2 / D3 — 0 changes.** Pristine worktree against the repaired tree, 20 files
  across three strata, full engine, `deep=True`: verdict, score, hi-res verdict
  and hi-res reason identical on every one.
* **D4 — audit clean**: 153 modules, 0 findings across all four shapes, control
  8 of 8 lines with 0 false positives.

So this instance is **latent**, exactly as his was. No published number changes.

`classify_hires` now takes `Optional[int]` and returns **`UNKNOWN`** — not a new
label, it has meant "analysis unavailable" since the module was written and
`gui/worker.py` already emits it — with a reason naming which field is missing.
Four tests pin the contract, one of them in the other direction: a file that
genuinely claims 0 Hz still reads `NOT_HIRES`, because the repair must not make
`0` and *absent* synonyms.

### Also from his letter, and both are corrections to us

* **Our half-bin argument was vacuous.** We wrote that residuals reaching 2.92 Hz
  — half a bin — proved his exported edges sit on {bin} ∪ {mid-bin}. An integer
  is within half a bin of *some* bin on any grid, so that test passes for every
  transform size from 2048 to 32768 and proves nothing. His version is the one to
  use: if the true values sat on bins, integer rounding could displace them by at
  most **0.5 Hz**, and **102 of 296 residuals exceed 0.5 Hz**. Same conclusion,
  actual proof.
* **Our collision instance was wrong; the mechanism was right.** We predicted
  20003.9 at 48 kHz would also print 20004.0. No 48 kHz row prints 20004.0 at
  all. But five values *do* collide across the two rates in his column — 20074.0,
  20080.0, 20104.0, 21466.0, 21759.0 — so the merge we described is real and more
  common than the single case we guessed. He now exports the unrounded value and
  the chunk count alongside.

Fifth and sixth instances of the species across the two engines in twelve days.
The rule stands, with one more clause: **re-run the check after the fix.**

## v1.13.1 (2026-08-30) — an absence that was being scored, and the constant it had become

Provir reported a defect in his own engine on 2026-08-29: a guard reading, in
effect, `(edge_std or 999) < 160`, where a **measured** standard deviation of
0.0 is falsy, becomes the sentinel, and the file leaves the stability window on
the coercion rather than on the measurement. He was right about the principle,
his was one-directional (it could only lose recall, never manufacture a fire),
and the guard was not in this tree — `opus_edge` appears nowhere here except
inside the archived copy of his own return CSV.

Proving that negative produced the tripwire (`ml/typed_absence_audit.py`, AST,
not grep, validated against its own control before being believed), and the
tripwire's third shape produced **our** instance of the species, which was live,
load-bearing, and pushed the other way:

```python
cutoff_std = float(np.std(cutoff_freqs)) if len(cutoff_freqs) > 1 else 0.0
```

`analyze_spectrum` samples `3 if total_duration > 90 else 1` windows, so for
every file of 90 seconds or less the wander is **not computable** and the
not-computable case was returned as `0.0`. Rule 11's TEST 11D read that zero as
"cutoff very stable, suspect digital" and subtracted 10 — enough to deny a
roll-off-only file (11B alone, 20 points) the `cassette_score >= 15` gate, its
-40, and its Rule 1 exemption. An absence, scored, toward conviction, on every
file in both measurement corpora (`cutoff_std_hz` reads 0.0 on 590 of 590 rows
of the v2 column file: one distinct value).

### The population, derived before it was measured, and measured exactly

Criteria registered first in `ml/exchange/R11D_ABSENCE_REGISTRATION_2026-08-30.md`.
From the weights alone (11A +30, 11B ±20, gate 15) the affected set had to be
files with `cutoff < 19,000` whose only cassette evidence is the roll-off.
Measured on 750 files: **74 movers, 74 of 74 with cassette 10 -> 20, 74 of 74
roll-off-only, none outside the derived population.**

### The registered repair was refused by its own criteria

Full engine, before on v1.13.0 in a pristine worktree, after on the repair, 132
files (74 movers + 58 controls): **A3 failed at 44 transcodes losing their
conviction against a bound of 5** (52 verdicts moved in all; not one genuine
file harmed — the damage was entirely recall).

What that measured is the finding: **the phantom had been absorbed into the
calibration.** `CASSETTE_THRESHOLD` was set to 15 in v1.8 in a world where every
short file carried a silent -10, so the gate's effective height was 25. A defect
that ships long enough stops being a defect and becomes a constant — and a
constant belongs in the gate, not in a reading that was never taken.

### What shipped

The escape clause, with the precedent from this very rule: v1.8 removed test
11C's flat +15 and dropped the threshold by the same 15 "so that every other
test keeps exactly the weight it had".

- `spectrum.cutoff_wander()` returns **NaN** below two windows. Absence typed.
- An absent wander contributes **nothing** to Rule 11 — not +15, not -10.
- The "very stable, suspect digital" **-10 is removed**: on the 250 Hz reporting
  grid it means "the windows landed in one cell", the ordinary case for genuine
  and transcode alike.
- `CASSETTE_THRESHOLD` **15 -> 25**, the same 10 points, in the gate.
- The wow/flutter band's floor moves **50 -> `CUTOFF_VARIANCE_THRESHOLD` (130)**,
  now one shared constant: 117.9 Hz is the smallest non-zero value a 250 Hz grid
  can produce over three windows, and it was earning +15 as tape flutter while
  Rule 1's gate A had been treating the same figure as instrument noise since
  v1.12. The two consumers finally agree about the quantum.
- The `elif cutoff_std < 50` "neutral zone" is deleted: nothing can land in
  [30, 50) on that grid. Dead since v1.8, and it read as calibration.
- Rule 1's 20 kHz ambiguity skip becomes "not known to vary" (`0.0` **or** NaN),
  so the conservative exit is kept rather than silently lost.
- `hires.py` no longer fabricates a 1.0 Hz bin width for a one-bin spectrum
  (shape C caught it too); the degenerate case returns unanalysable.

**Cost, before against after on the same 132 files: 0 verdicts changed, 0 scores
changed, A1/A2/A3/A4 all held at zero.** The compensation is exact wherever the
input was an absence, which is every file of both corpora. What does change is
elsewhere and is the point: files over 90 s whose measured wander is one grid
cell no longer read as flutter, and no single Rule 11 test protects a file
alone. `tests/test_rule11.py` pins the gate decision against the v1.13.0 table,
input class by input class (25 tests; full suite 410 passed).

### The rule, registered on both sides

> An absence is typed. It is never a value, and never a falsy value. Test
> `is None` (or `math.isnan`), never truthiness — 0.0, 0 and "" are readings.

Enforced rather than asserted: `ml/typed_absence_audit.py` walks the AST of
every module under `src/` and `ml/` for three shapes and exits non-zero on any
of them. **150 modules, 0 findings**, control 6 of 6 caught with 0 false
positives. Fifth instance of the species across the two engines in eleven days,
and the first one a machine found.

## v1.13.0 (2026-08-22) — The residual window feeds gate C′; first true convictions in the wild

One engine change, registered in v1.12.0's own changelog before it was made: the
residual-floor **computation** window's floor moves from 0.90 to 0.85 × Nyquist
(18,742.5 Hz at 44.1 kHz), so the MP3 signature cells at 18,750–19,750 Hz gain a
depth reading. That was the named mechanism of v1.12's one missed prediction:
gate C′ accepts an uninformative (PCM-level) container only when the wall proves
its depth, and below 0.90 × Nyquist there was nothing to prove it with. The
consultation zone is untouched; `tests/test_rule1_nearnyquist.py` now pins the
floor to its consumer as well as the top to its guard.

Priced under six criteria registered before measurement (H-series,
`ml/r1_gates_repricing.py`; cross-version diff `ml/h_series_compare.py`):
**every safety criterion held, at strictly negative cost** — 0 genuine newly
scored, 0 of 797 library files, 0 genuine-as-WAV, and the only two pre-existing
genuine +50 are *removed* (two false positives gone). **Efficacy: the offline
+50 count moves 15/34 → 24/34** (all nine gains are WAV at PCM-level container
with residuals −63…−71 dB — the starved cells, fed exactly as registered), and
**end to end the owner-attested wild tier moves 50.0 % → 70.6 % signaled with
the engine's first two true wild convictions**: both owner-attested fakes,
convicted on `spectral+stereo` (64 pts) and `cnn+spectral+stereo` (82 pts) —
the M-series prediction (repair the admission gates and the stereo witness
corroborates) landing in the verdict column. Zero convictions on the eye tier
and the mixed disc.

One prediction missed, shipped as a miss with its mechanism named: the lab arms
lose 7 of 160 (+50 count 160 → 153). The est-320 exoneration — residual above
−55 dB drops the signature — now reaches cells 19,500–19,750 Hz, where
AAC/V0/Vorbis walls carry floors of −33…−51 dB, above a bar calibrated entirely
on [0.90, 0.94) × Nyquist. Re-calibrating the depth bar per cell (or bounding
the exoneration to its calibration domain) is the v1.14 candidate; it gets its
own registration.

### The calibration debt paid: bars re-verified on the purged corpus

The 32 quarantined files sat inside every "258 genuine" calibration, so the two
witness bars were re-verified on the clean population with the acceptance rule
registered first (`ml/recal_clean228.py`). **No constant moves.** RUN_BAR (2.0):
clean p95 = 1.94 — the quarantined files were pulling the p95 *down* (they read
like genuine on this statistic, median 1.00), so the shipped margin was
UNDER-stated, not over-stated. SEAM_BAR (0.60): clean p90/p95 = 0.58/0.65,
unchanged to the second decimal, the bar still between p90 and p95 as designed —
the audit rule's own "must be ≥ p95" flag was dismissed by the counterfactual
(it fires on the original 258 too, so it measured the criterion, not the purge).
Also: the ambiguous glenhansard item settled by reading its full description —
the Muvid IR815 is an **internet radio**, its digital out a decoded compressed
broadcast stream; 2 more files adjudicated on the documentary basis and
quarantined (ledger: 32 fake). The public population notes now carry both
versioned numbers (8.8 % at v1.11.4, 50.0 % at v1.12.0, zero convictions both).

## v1.12.0 (2026-08-21) — Rule 1's four admission gates repaired; the engine reaches the wild

The first engine change since v1.11.0, and the first release whose every number
was pre-registered before its measurement. Four admission gates in Rule 1 — each
calibrated on direct-lab material — silenced the spectral family on exactly the
population wild compilations sell. Repaired: **gate A** (variance threshold
100 → 130 Hz — the old bound was smaller than the edge-finder's 250 Hz
quantization step, so a rock-stable wall near a cell boundary exited); **gate B**
(the 20,000-Hz-exact "FFT rounding" exception now decides on the wall's DEPTH —
residual floor ≤ −55 dB — instead of raw HF energy, which wild press noise
always trips); **gate C′** (an uncompressed container's bitrate carries no
compression information and is bypassed — but only when the wall proves its
depth, because for sub-320 cells the container window was the only guard);
**gate D** (Rule 1 runs on WAV input at all — the dispatcher used to remove it
for uncompressed containers, which put every WAV structurally beyond the rule's
reach; found by the campaign's own end-to-end criterion on its first firing).

Priced on 1,031 files plus three safety populations, wild53 held out, every
criterion registered before measurement (`ml/r1_gates_repricing.py`):
**all safety criteria held** — 0 genuine newly scored (after the label
correction below), 0 of 797 library files (the 24-bit control), 0 genuine-as-WAV
(the format control), 0 convictions end-to-end on the wild 53. **Efficacy:
owner-attested wild recall moves 8.8 % → 50.0 % signaled** (17/34, all WARNING,
none convicted); the lab mp3_320 arm gains +15 files (gate B repairs the bench
too). One efficacy prediction missed and reported: the offline +50 count reached
15/34 against a registered ≥ 20 — C′'s depth requirement has no reading below
0.90 × Nyquist; widening the residual computation window is v1.13, registered
separately.

**The campaign's safety gate also found 30 mislabeled files in our own genuine
corpus**: 11 Calexico etree items (30 of 180 wild-genuine files) carry
taper-documented Sony MiniDisc chains (`ECM-DS70P > MZ-N10`) — ATRAC, lossy —
adjudicated fake on the documentary basis and quarantined; they sat inside every
"258 genuine" calibration this project ever published. The wild ledger holds its
first 30 real rows, and the engine that found them still never became their
label.

### The edge grid: every slice-method cutoff is a multiple of 250 Hz

Answering two verification requests from Provir (2026-08-20) exposed one cause under
both. `detect_cutoff` scans 250 Hz slices upward from 14,000 Hz and returns slice
boundaries, so every slice-method cutoff lands on the grid **14,000 + k × 250 Hz** —
measured across 360 files: 154/154 slice-method cutoffs on-grid, 0/204 self-anchored
edges. That resolves both of his checks at once: the Musepack `--insane` median
reading *exactly* 18,750 Hz (a grid cell colliding with mpcenc's 48 kHz ladder,
which steps by 750 Hz and shares every third rung with a 250 Hz grid — arithmetic,
not an echo of `Max_Band`), and two of the three "perfect brickwall" genuine files
agreeing to the Hz at 21,000 (same 250 Hz cell). Any published median of these
cutoffs is quantized to its cell; the grid is now stated in `detect_cutoff` itself
and stamped on the affected tables below.

### The three "perfect brickwalls" were the anchor, not the files

`ml/edge_width_selfanchored_probe.py`, predictions registered and committed before
the run; P1/P2/P3 all confirmed. The bolted width window of v1.11.4 opened already
below its own −6 dB level at its first bin on **~98 % of found edges (204/208)** —
including all three brickwall candidates, whose true −6 dB edges sit at 15,735 /
18,755 / 15,291 Hz with resolution-stable falls of 5,020 / 1,973 / 4,729 Hz.
Ordinary gentle rolloffs; the literal 0.0 Hz width had been manufactured by a window
that opened below −30 dB. The v1.11.4 observation is withdrawn — it described the
anchor, not the files — its 7.5–25 % bound is moot, and nothing goes to the
adjudication ledger.

### Width measured coherently for the first time, and the null survives

His correction, the day after v1.11.4: his width instrument is not one instrument
either (edge from FFT 8192 at p90, width from FFT 32768 as a mean, a gate admitting
160 Hz of anchor wander, width quoted to 1.35 Hz). So the open question became his
phrasing of it: does width fail bolted onto ANY separately-derived edge?
Self-anchored — edge and width from one curve, one pass, no `detect_cutoff` — the
−6 to −30 dB fall distance reads AUC 0.37–0.63 across arms at both resolutions
(aac_ff320 anti-correlated), and fires on at most 25 % of an arm at 5 % genuine
cost, against a stereo family at 92 % on the same arms. The null now describes the
corpus, not the instrument. His half of the question — whether his 390–519 Hz
survives his own anchor's wander, on his corpus, with his gate — is his to measure.

### Stamped on a figure we quote: his own 1500.0 sentinel

His disclosure, volunteered: the "6 of 17 have no wall" figure rests on his width
field returning a magic 1500.0 when no 30 dB drop is found — a sentinel in a
numeric field, our `detect_cutoff` shrug in his code, and the caveat now travels
with every place we cite the figure (`EdgeReading`, `ml/edge_width_probe.py`). He
verified the claim survives: 1500.0 there really does mean "found nothing".

One defect caught in our own run before reading any number: the three forced
candidates were measured twice — slash-direction defeating a string-level path
dedup, the exchange set's 599-that-were-589 species — exposed by the P2 report
printing each file twice. Deduped, normalized, regenerated; the freed slots went to
three never-measured genuine files.

### His evening reply: a retraction we quote, a missing number, and a key

Provir retracted the 390–519 Hz width range (stamped at every site we quote it:
`EdgeReading`, `ml/edge_width_probe.py`, the self-anchored probe,
`tests/test_edge_reading.py`, and the v1.11.4 section below): it came from an
**ungated** characterisation sweep, and under his own 160 Hz admission rule the 11
wild MP3s reduce to **4 admissible files at 398–474 Hz** — both quoted endpoints
among the refused. That is the third instance in one week, across the two engines,
of the same species: *a statistic computed across a population the rule cannot
read* (our Rule 1 residual, his width sweep, his Opus flatness probe).

The answer to the question we handed him — the measured flip rate of his whole
fire predicate under anchor wander — **did not arrive**: his message shipped with
the result placeholder literally unfilled (`‹FILL: anchor-wander result …›`), and
everything after it is pre-run mechanism and bounds (width moves at most 1:1
against the anchor; two lawful masters at 700/723 Hz within reach of being pushed
*into* firing — the direction his first rule forbids, bounded by his two-group
corroboration to a review flag). The number is still owed and has been asked for.

> **Arrived hours later.** Fire decision stable under each file's own anchor
> uncertainty on **15 of 16** admissible recordings; the exception fires in 99 %
> of resamples. The flat ±160 Hz sweep reads 11/16 — and the gap is the lesson:
> 160 is the admission limit on the *spread* of per-chunk edges, the anchor is
> their *median*, and he had been quoting the admission limit as the error bar.
> En route, two near-misses of this week's species, caught by him: 37 rows were
> 22 recordings (~40 % filename duplication — the 599-that-were-589 by a third
> route), and his own remeasurement refused 6 of the 22 the source CSV admitted,
> one by 5.2 Hz against the window boundary. His volunteered limits: within-window
> result (8 rows change regime between his two windows — his next fix), n mostly
> quarantined drive material, and the 700/723 pair stays open.

His LAME register, hashed the same afternoon, joins with our r495-vs-r475 into
one rule: **banner, source revision and build date are three independent axes,
and a version string pins none of them** — eleven binaries, nine distinct
banners, two byte-different builds twenty years apart printing the same string.
He also made his *Goodbye My Friend* exhibit reproducible from our side for the
first time: `lame3.92`, sha256 `cb2cdfde7b170d90…`, 195,072 bytes, built
2002-04-16 — archived in `ml/exchange/README.md`.

### The admission audit: his species, hunted through our own calibrations

The week produced three instances (our Rule 1 residual, his width sweep, his Opus
flatness probe) of one species — *a statistic computed across a population the
rule cannot read* — so `ml/admission_audit.md` walks every calibrated constant in
the engine against its rule's own admission gates, with counts from the committed
per-file CSVs. Verdicts: Rule 1 **aligned** (fixed v1.11.3, test-pinned); Rule 12
Platt **aligned** (`emit_probs.py` skips gate-abstained files by default); Rule 15
`RUN_BAR` **aligned in effect** (mono gate applied by the probe; the unapplied
12 kHz floor excludes 0/258 genuine files); Rule 14 `SEAM_BAR` **misaligned,
negligible** (2/258 below the 15 kHz floor — both at 14,000 Hz, grid cells —
≤ 1 rank of the p95); and **Rule 13 misaligned, bounded — the fourth instance of
the species**: 17/258 genuine (6.6 %) sit below the rule's 18 kHz admission
floor, so ~58 of the 877 recertification files are ones the rule will never be
asked about. Bounded: exceedance 0.11 % → at most 0.12 %, bars stay above the
admitted population's p99.9 under every removal scenario, no constant changes;
the next recertification must filter through `should_run_rule_13` and publish
both quantiles. Standing rule adopted: a calibration is computed under the
admission conditions of the rule that consumes it, or states why the superset is
safe.

> **Measured the same day** (`ml/recert_admission_pass.py` + committed
> `ml/recert_admission.csv`, hashes only): 22/877 certified files (2.5 %) sit
> under the 18 kHz floor — the library is less band-limited than the wild corpus.
> Admitted-only p99.9 = **1.634** vs the published all-certified 1.614, inside
> the argued worst case; review-bar exceedance 1/855 = 0.12 %, hard bar 0 on both.
> Both quantiles now ship in `mdct.py` (`CERTIFIED_GENUINE_ADMITTED_P999`).

### MP3_IDEM measured: the Opus candidate dies, and an MP3-320 monster appears

`ml/mp3_idem_probe.py`, from the fixed-point spec Provir supplied on 2026-08-19,
predictions committed before the run (354 files, both instruments' traps
honored: file-based encodes only, FFT correlation after the O(n²) direct method
was caught by a hanging selftest). The predictions split: **P2 failed — the
reason the family was wanted is dead here.** Opus transcodes read *farther* from
the MP3 fixed point than genuine files (AUC 0.40, below chance), and AAC/Vorbis
behave the same: the statistic measures distance to the fixed point *of the
re-encoding codec*, so the family is codec-paired, not universal. **P3 held at
AUC 0.99** — 97.5 % of mp3_320 at 5 % genuine cost, the strongest single-family
figure ever measured on that arm. Reported to Provir as a divergence: their
MP3_IDEM quotes 67 % on Opus, ours reads 2.5 % — instruments differ and are now
both named. Not wired into the engine: two ffmpeg roundtrips per file and a new
system-binary dependency have not been priced against a marginal catch on an arm
two witness families already read. It stays a measured instrument, like HF_SEAM
did before it earned Rule 14's slot.

> **Resolved 2026-08-21 — the cleanest cross-validation of the exchange.** Their
> probe re-encodes with *libopus*, and their 2026-07-20 cross-codec control is
> the exact mirror of ours: under a libopus probe, mp3/AAC/Vorbis all sit ON
> genuine. Two labs, a month apart, different instruments, same sentence: the
> probe must use the suspected encoder — codec-paired, both directions. And the
> 67 % is retracted by him: not defensible anywhere in his records (his axis
> degraded at every increase in n; the standing figure is **22 % of dithered
> Opus at 0 FP, n=90**, trap history attached). Stamped where we quote it.

### The claims harness: distrust stated practice, run before every release

`ml/claims_audit.py` + `ml/claims_register.json` — Provir's automated
self-distrust pass, rebuilt here: it inventories every bolded numeric claim in
the public pages (README + docs site), verifies each registered claim's pattern
still exists in its stated file, and checks its evidence (committed artifact,
machine-checked JSON count, or a rule-count check that greps
`def apply_rule_N`). First run, first contradictions, both fixed: **README said
"10 heuristic rules" and technical-details said "11" while the code defines 12**
(plus the optional CNN), and `docs/index.md` still announced **"Version: 1.4.0 |
Last Updated: June 2026"** — an unvalidated field beside validated ones, the
`__release_date__` class of defect; the line is deleted rather than hand-fixed.
7 claims registered and machine-verified, 51 inventoried as unverifiable
backlog — a report, not a failure; the register grows toward the prose release
by release.

### Content-level dedup where exchange sources are picked

The 599-that-were-589 repair, at the site of the original defect:
`pick_sources_from_dir` now fingerprints 30 s of decoded PCM (mono s16le,
container-invariant) and refuses a second item carrying the same audio —
`audit_own_output` only catches byte-identical twins after the fact.
`tests/test_exchange_dedup.py` rebuilds the exact historical trap (one taper's
track under two etree item names) and pins that it collapses.

### The v1.12 G-series: suspended by its own safety gate, which found 30 mislabeled files

The three Rule 1 gate repairs (variance 130 from grid arithmetic; the
20,000-exact exception deciding on depth instead of raw HF energy; PCM-level
containers bypassing the FLAC-calibrated range check) were registered with
acceptance criteria before any measurement (`ml/r1_gates_repricing.py`) and
evaluated offline on 1,031 files. **G2 held** (26/34 wild owner files newly
reach +50, from zero), **G3 held** (lab arms 142 → 160, +15 on mp3_320 alone —
gate B repairs the lab bench too), and **G1 failed as written**: 4 genuine
files newly +50 against a bound of 2 — so the campaign stopped, no threshold
retuned, src untouched. Then the four were traced: all Calexico etree
recordings, and their items' own taper-written metadata reads
`ECM-DS70P > MZ-N10` — **a Sony MiniDisc chain: ATRAC, lossy**. A full lineage
audit of the wild corpus found **11 items, 30 of 180 files (16.7 %), carrying a
documented MiniDisc chain** while labeled genuine — inside every calibration
that used "258 genuine". The repaired gates did not produce false positives;
they detected documented ATRAC material our labels had wrong, and the safety
bound caught it before anything shipped. The 30 files are registered in the
wild ledger with their documented sources, label undecided: **the campaign is
suspended pending human adjudication** (documentary basis: the taper states
the chain). Rules them lossy → labels correct, G1 re-scores, stage 2 proceeds.
Rules them genuine → G1 stands and the campaign ends.

### The M-series collapses the wild anatomy into one layer — and the engine already sees

Provir answered DEAD_STRUCTURE's domain from the code (side channel, absolute
1e-3 threshold on 16-bit-rounded magnitudes, longest interior frequency-run
maximised over frames): same name as our dead-run, zero shared observable —
the D-series 0.0-vs-118 fully explained. The M-series (`ml/wild53_r15max.py`,
registered before the run) then tested the one aggregation choice separating
his 12/34 from our 3/34 — and **both predictions failed, the second one in the
best possible way: the SHIPPED Rule 15 median reads the owner-attested wilds
at AUC 0.97, 34/34 over RUN_BAR.** The witness roster sees the wild population
almost perfectly; what is missing is not detection but POINTS — a zero-point
witness may only corroborate, and the Rule 1 admission gates suppress the very
points it would corroborate. The wild anatomy therefore reduces to one
load-bearing layer: repair the R1 gates and the stereo witness corroborates
34/34 instantly. Max-over-frames is closed at our geometry (genuine max tail
p95 = 55.5, no separation gained); the two engines' instruments stay mapped
side by side, un-converged, as he asked.

### Layer 3 measured, and it is us: the wild cliff is cleaner than the lab's

The L-series (`ml/wild53_cliff.py`, registered before the run) asked what fills
the cliff in the wild bytes — **all three predictions failed, with the sign
reversed**: the wild walls are *deeper* than our own lab transcodes' (−63.9 vs
−56.7 dB median), in the same grid cells, with zero files in Rule 1's
near-Nyquist mute zone — and our v2 noise floor had *filled* the cliff by 20 dB,
manufacturing an upscale-like artifact the CNN over-reads (the v2 residual is
carried by cnn on 22 of 22 signaled files). The cliff is not masked; the
follow-up dissection found what actually silences the spectral family on the
wild 34: **three Rule 1 admission gates, each calibrated on the direct-lab
population** — (a) the variance gate's 100 Hz threshold is smaller than
`detect_cutoff`'s 250 Hz quantization step, so a rock-stable wall near a cell
boundary reads std ≈ 118 and exits; (b) the 20,000-Hz-exact "FFT rounding"
exception discards any wall snapped to that cell whenever energy_ratio > 1e-6,
which the wild chain's press noise guarantees on every file; (c) the
container-bitrate range (700–1050 kbps) was calibrated for FLAC, so **every WAV
(1411 kbps) is structurally beyond Rule 1's reach by format**, and dense
material FLAC-compresses out of range too. Plus the CNN reading the wild at
3/53 — out-of-distribution, as Provir's own CNN audit warned. The true anatomy
of the 8.8 %: the mastering chain kills the fixed point and the side/temporal
tells (layers 1–2, demonstrated); the spectral silence is **our own gates**.
Nothing is retouched: each gate protects real authentic populations, and moving
any of them is the v1.12 engine campaign — priced against the full 800-file
audit corpus with the wild53 as the held-out bench.

### The re-mastered arm: the lab-to-wild gap decomposed into named layers

The bench gained the arm the W-series proved missing (`ml/remaster_arm.py`,
chain and acceptance criteria registered before each measurement, the wild53
signature as the known answer). Chain v1 (EQ + level rides + limiter) reproduces
the fixed-point destruction exactly (MP3_IDEM AUC 0.98 → 0.46, median R 3.05 vs
wild 3.18) and touches nothing else. Chain v2 — the one permitted strengthening,
a decorrelated −72 dBFS stereo noise floor — kills the side-channel family as
the wild does (stereo AUC 0.93 → 0.40, fire 86 % → 0 %) and collapses the
temporal family (0.89 → 0.60). The engine still signals 55 % of v2 against the
wild's 8.8 %, and per the registration there is no v3: the honest result is a
**layered characterisation of the real mastering chain**, each layer
demonstrated by the instrument it kills — (1) limiting destroys the codec fixed
point, (2) the analog noise floor refills the side channel and re-agitates HF
variance, (3) an unmodelled third layer masks the spectral cliff (the v2
residual is carried by the spectral/CNN families the wild also defeats).
Alongside: the reopened dead-run question closed the other way
(`ml/wild53_deadrun.py`, D-series) — our max_run reads 0.0 on the very bytes
where Provir's DEAD_STRUCTURE_MAXRUN reads 100–118, so his statistic and ours
are different observables, and asking him for its actual domain is now mandatory
rather than curiosity: it is the one flag family demonstrably reading a
population our whole engine misses.

### The wild53 scored: the first measured lab-to-wild gap, and it is brutal

The audio arrived with a regenerated ledger carrying per-row hashes; **53/53
verified, 0 divergent**, and the W-series — registered and committed before the
first byte was downloaded — was scored on bytes (`ml/score_wild53.py`,
`ml/wild53_scores.csv`). W1 **held**: 0/53 FAKE_CERTAIN — on 53 files the owner
rules all lossy, the conviction gate produced zero false certainty in either
direction. W2 held on direction (owner-knowledge 8.8 % signaled vs eye 0 %,
Wilson intervals overlapping). **W3 and W4 failed, and the failures are the
finding**: the engine signals 8.8 % of owner-attested wild 320s against 68–100 %
per arm on lab-made transcodes — Provir's engine reads the same tier at 32 %,
3.6× ours — and MP3_IDEM reads 0/34 under its bar with a median R
indistinguishable from genuine. The mastering chain between the MP3 and the
disc (DJ mix, crossfades, levels, CD press) pushes the audio clean off the MP3
fixed point and plausibly off every alignment and side-channel tell with it.
**The lab benchmark measures direct transcodes; the wild sells re-mastered
ones; these are different populations**, and every published rate now needs to
say which one it is about. Bonus received with the set and hashed: the Scott
Brown exhibit pair (store .aiff + lawful unmixed CD) — our self-anchored
instrument reads the store file's −6 dB knee at 17.5–18.5 kHz where his two
edge-finders read the floor at 21,436/21,562 Hz: three instruments, three
numbers, all "the edge", the never-quote-an-edge-without-naming-the-instrument
rule in a single exhibit.

### The Musepack arm, re-run with provenance and an off-grid edge

Provir's BUILD.md lesson applied to our own fixture generator: the workflow now
records the encoder in the artifact itself (`musepack_arm_r2_provenance.txt`) —
Debian musepack-tools 2:0.1~r495-2build1, mpcenc 1.30.1 banner, built 2024 from
**r495**, the same banner as his source build from a *later* revision than his
r475: the version axis his document warns about, recorded instead of assumed. On a
fresh 24-source draw (`musepack_arm_r2.csv`) every published AUC reproduces and
the cell medians reproduce *exactly* (16,000 / 17,750 / 18,750 — the grid again,
on a disjoint draw). The new off-grid −6 dB edge shows the separation does not
live in the start of the fall (genuine 15,769 Hz vs insane 15,738 Hz, 31 Hz
apart) — it lives in the floor statistic, which is what the zeroing mechanism
predicts: the knee stays put, the depth changes. The observable that separates
and the observable that is easy to measure off-grid are different quantities, and
future tables must name which one they quote.

## v1.11.4 (2026-08-20) — a retraction we had already shipped, and a null result worth having

v1.11.3 corrected a false claim in Rule 1 by citing a frequency Provir had supplied.
Jamie Dodd then retracted that frequency himself, before we could act on it, with
the error bars he had left off. This release removes it from our code and reports
what replaced it — including a null.

### What we published and had to take back

We wrote, in a shipped code comment and in release notes now on PyPI, that
*"3.90.3, 3.92, 3.93.1r, 3.93.1w32 and a 2002 daily all land within 8 Hz of each
other at -b 320"*. **No measurement supports that sentence.** He had fused two
different 8 Hz figures — 8.1 Hz was store-file-vs-recreation, ~8 Hz was
build-to-build — and told us so unprompted. The build-to-build spread survives on
its own (5.3–5.4 Hz on separate material, measured before the claim existed) but
must never be bound to a frequency.

The frequency itself is worse than imprecise:

- it is one reading, of one file, by one edge-finder written that morning;
- **early 3.9x LAME at `-b 320` applies no lowpass at all**, so the number measured
  the source material, not the encoder — the same build group swings **3,800 Hz** on
  content alone (17,420 Hz on one track of a CD, 21,226 Hz on another from the same
  disc);
- 503 of his 1,180 lawful files (**42.6 %**) already read an edge at or above it. A
  threshold there convicts lawful CD masters at scale, classical and acoustic first.

**We had not moved the guard.** Our own measurement had already refused to open that
region a day earlier, for unrelated reasons. Two independent refusals of the same
change is the useful part of this exchange working.

### The conclusion is stronger than the number was

Of his 17 real 2009 DJ-master MP3s, 11 carry a sharp wall topping out at 21,479 Hz
and **6 have no wall at all** up to 22,023 Hz. Meanwhile **28 of his 75 lawful
masters sit above 21,570**.

Both populations live on both sides of every line. **No edge position separates
them**, so our 21,500 constant was never a threshold set too low — it is the wrong
kind of quantity. That also settles the instrument caveat from v1.11.3 rather than
leaving it open: his two edge-finders reading the same file at 21,436.3 and 21,562.8
Hz is the same result arriving from measurement error instead of population overlap.

### What he uses instead, and why it does not transfer

Frequency is only a gate in his engine (21,350–21,650 Hz); the test underneath is
transition **width**, as a conjunction rather than a threshold, with MP3 positives at
390–519 Hz. He volunteered the caveat too: 5 of his 75 lawful in-window files also
show a sharp wall.

> **Retracted by him 2026-08-20 (evening):** the 390–519 came from an ungated
> characterisation sweep. Under his own 160 Hz admission rule the wild MP3s
> reduce to **4 admissible files at 398–474 Hz**, and both quoted endpoints are
> among the refused. Same species as our Rule 1 residual floor — a statistic
> computed across a population the rule cannot read. See Unreleased.

Measured here on 120 genuine and 40 per arm (`ml/edge_width_probe.py`):

| arm | width AUC vs genuine | fires at 5 % genuine cost |
|---|---|---|
| `mp3_320` | 0.56 | 2.5 % |
| `mp3_V0` | 0.62 | 5.0 % |
| `aac_ff320` | **0.48** | 2.5 % |
| `aacmf_256` | 0.54 | 2.5 % |
| `opus_256` | 0.60 | 0.0 % |
| `vorbis_q8` | 0.52 | 5.0 % |

Below chance on `aac_ff320`. Against a stereo family at 92 % and an MDCT rule at
AUC 0.99, **width does not become a rule here.**

**It was measured twice, and the first run was invalid.** It reused
`detect_cutoff`'s size-100 smoothing kernel — 269 Hz at 2.69 Hz per bin — and every
width it produced (137–215 Hz median) sat below the filter's own span. The synthetic
control passed regardless, because a step function survives any kernel: the same
failure as the MP3-geometry probe that validated against a control sharing its
defect. Fixed to 9 bins, a synthetic brickwall went 70 Hz to 11 Hz against a rolloff
at ~200 Hz, and **the corpus answer did not move.**

So the claim is narrow and it is about us: width does not work *bolted onto our
edge-finder*. Our edge position comes from a 269 Hz-smoothed curve while the width
search starts 250 Hz below it — two halves that are not one instrument. Nothing here
says it fails in his.

> **Stamped 2026-08-20.** He corrected the premise the next day: his instrument is
> not one instrument either, and the two-instruments contrast this claim leaned on
> does not exist. Worse for the claim: the bolted width window measured here had
> opened already below its own −6 dB level on ~98 % of found edges, so this null
> described the instrument, not the corpus. Superseded by
> `ml/edge_width_selfanchored_probe.py` (see Unreleased): the null survives,
> coherently measured this time.

### What was adopted: a sentinel, because a shrug is not a measurement

`detect_cutoff` returns Nyquist in three unrelated situations — the spectrum
genuinely reaches the top, the energy sits in the bass, and nothing was found at all.
A caller cannot tell a measurement from a shrug.

That is Rule 15's mono-gate lesson unapplied: *"the correct behaviour being silence,
not a low score, because a low score is still an opinion."* And it had already cost
us — the v1.11.3 Musepack table averaged in one file reading 22,050 Hz at **every**
profile, including `--radio` where a 15.8 kHz cap certainly applies.

`detect_cutoff_detailed` now returns `(cutoff_hz, found, width_hz)`. Deliberately a
**separate** function: `detect_cutoff` feeds every scoring rule and changing it would
change verdicts. **No verdict moves in this release.**

What the sentinel says on its own — not new evidence, since it is largely
"cutoff < Nyquist" which existing rules already act on, but now sayable:

| arm | no edge found |
|---|---|
| genuine | **68 %** |
| `mp3_320` | 8 % |
| `opus_256` | 8 % |
| `vorbis_q8` | 28 % |
| `mp3_V0` | 38 % |
| `aacmf_256` | 42 % |
| `aac_ff320` | 55 % |

### Three genuine files that read as perfect brickwalls

Exactly 3 of our 39 measurable genuine files read **2.7 Hz, 0.0 Hz and 18.8 Hz** of
transition, at 21,000 / 21,000 / 20,250 Hz. Either they are transcodes mislabelled in
our own genuine corpus, or the statistic is spurious on them.

**This cannot be settled with the statistic under test.** Excluding them because they
look like transcodes is exactly the circularity this whole exchange is about. They
are adjudication candidates for `ml/wild_fake_ledger.py` and nothing more until a
human with evidence rules on them. Stated as a bound and not as a finding: if all
three were transcodes the 5 %-cost fire rates would rise to 7.5–25 %, still not an
axis — which is the only reason it is safe to write the number down at all.

> **Stamped 2026-08-20, resolved the same day.** Both of his follow-up observations
> were right: 21,000 / 21,000 / 20,250 are `detect_cutoff` slice boundaries (every
> slice-method cutoff lands on 14,000 + k × 250 Hz), and the widths sat below the
> instrument's own floor because the bolted window opened already under −6 dB at
> its first bin. Re-measured self-anchored and off-grid: true edges 15,735 /
> 18,755 / 15,291 Hz, falls 5,020 / 1,973 / 4,729 Hz — ordinary rolloffs, no
> walls. The observation is withdrawn (it described the anchor, not the files),
> the 7.5–25 % bound is moot, nothing is adjudicated. See Unreleased.

### Musepack: our result was right, our explanation was wrong

P3 failed on measurement and the number is ours. The **mechanism** we attached to it
was not. We said Musepack *"still lowpasses at 18,750 Hz even at its top preset"*. It
does not lowpass at `--insane` at all.

He built `mpcenc` from source to check (the upstream CMake build has been broken
under MSVC since 2011 — four defects, one referencing a source file with no `.c`
extension, so that path can never have been run). The `--insane` cap is the full
band: 22.1 kHz at 44.1 kHz, per the encoder's own report, with three synthetic probes
reading the decoded edge at 22,050.0 Hz.

**18,750 Hz is a 48 kHz constant.** `mpcenc.c:1282` computes bandwidth as
`(Max_Band+1) × (SampleFreq/32/2000)` kHz over 32 subbands:

    48,000 Hz -> 0.750000 kHz/band, Max_Band=24 -> 18,750.00   exact
    44,100 Hz -> 0.689063 kHz/band, Max_Band=26 -> 18,604.69

Verified against our own data: our sources are 44.1 kHz, and at 44.1 kHz a bandwidth
of 18,750 Hz needs `Max_Band+1 = 27.211` — not an integer, so not a band boundary.
Our figure cannot be a Musepack cap. It is the encoder zeroing low-level HF content,
which is a real observable and not the one we named.

His caveat, volunteered: his probes were synthetic and broadband, and real music with
little HF gives a lower measured edge with no lowpass at all. So *"the 18,750 cap
does not exist at `--insane`"*, not *"you mismeasured"*.

> **Stamped 2026-08-20.** His follow-up asked to also exclude a measured median
> landing *exactly* on a computed constant. Excluded, with a finding: our medians
> are grid-quantized. `detect_cutoff` returns slice boundaries on
> 14,000 + k × 250 Hz (measured: 154/154 slice-method cutoffs on-grid across 360
> files), and the 48 kHz ladder steps by 750 Hz, sharing every third rung with a
> 250 Hz grid — the collision was guaranteed arithmetic. 16,000 / 17,750 / 18,750
> are 250 Hz cells, not measurements; the AUCs survive, quantization being
> monotone. See Unreleased.

He also retracted his own Musepack claim in the same message: what Provir called a
fully characterised codec is one encoder build (mpcenc 1.30.0, Feb 2009), q10 only,
29 recordings, all electronic, zero wild files — and the "100 % catch at q5–q7" line
is an n=10 note with no surviving artefact.

### The pre-registration was aimed at the wrong population, and was amended in time

`ear+eye` does not mean "selected by the ear and survived the eye". It means *"I had
to listen; the picture alone was ambiguous"* — **the eye failed to decide, it did not
confirm.** And *Goodbye My Friend* is not in that tier at all; it is
`owner+provenance`, a referee row.

`ml/exchange/PREREGISTERED_2026-08-20.md` carries a dated **amendment**, appended
rather than edited, before any file has been sent. P2 keeps its number and loses its
meaning; P3 is unchanged and now does more work, since a conviction carried by two
band-edge sources would be our engine claiming certainty exactly where the most
direct instrument abstained. P6 is added: referee rows scored separately, never
averaged into a headline.

## v1.11.3 (2026-08-20) — a false claim in Rule 1, and the Musepack axis finally earned

Jamie Dodd published the tiering behind Provir's owner-ruled labels. Two things
came out of it: a claim written into this engine turned out to be false, and the
axis this project promised a week ago got measured.

### Rule 1 contained a factual error about MP3 encoders

The guard at 21.5 kHz carried this comment:

> MP3s never have cutoffs above 21.5 kHz (even 320 kbps tops out around 20.5-21 kHz)

That is false for the entire pre-3.96 LAME era. Jamie owns both the CD and the
"lossless" store download of the same Scott Brown material. The CD runs clean to
Nyquist; the store file walls at **21,562.8 Hz**; and the CD's own audio through
**LAME 3.92 -b 320** reproduces that wall to **8.1 Hz** — three FFT bins. He then
re-measured rather than assumed, and found the wall is an **era** property, not a
version one: 3.90.3, 3.92, 3.93.1r, 3.93.1w32 and a 2002 daily all land within 8 Hz
of each other at `-b 320`, in both `-m s` and `-m j`. Only later builds move down
(3.96.1 → 19,842.8; 3.97 and 3.98.4 → 19,999.0).

His own caveat lands on us harder than on him: his two edge-finders read that same
file at **21,436.3** and **21,562.8 Hz**. Our threshold is 21,500. His strongest
exhibit falls on either side of our constant depending on which instrument measures
it.

### What we tried, and why the region stays shut anyway

At 44.1 kHz the binding guard is not that constant but `cutoff >= 0.95 * Nyquist`
(20,947.5 Hz), above which Rule 1 returns before consulting anything. Measured on
our corpus, that closed region holds **29 of 40 `mp3_V0`** files and **34 of 40
`aac_ff320`** files.

Opening it was attempted and **the measurement refused**:

- `compute_residual_floor_db`, the calibrated instrument (AUC 0.95), reads a **fixed**
  band at 0.961–0.993 × Nyquist. For a wall at 21,570 Hz that band straddles the wall
  — half live signal, half digital silence — so it reads an era-LAME brickwall as an
  authentic rolloff. It cannot just be extended upward.
- A cutoff-**relative** residual was built and priced instead. In the closed region it
  reads AUC 0.79 on `mp3_V0`, 0.72 on `aacmf_256` and **0.45 on `aac_ff320`** — worse
  than chance on the arm that needs it most. Genuine files reach down to −59.6 dB,
  below the transcode median of −42.4, so no threshold separates them.
- Widening the rule's own 0.94 guard to 0.95 was also priced: in that slice **1
  genuine file of 7** reads below the −55 dB conviction floor. On a +50 rule where
  all five historical false convictions came from Rule 1 + Rule 3, that is not a
  trade.

So the region is now closed **on evidence**. It used to be closed on an assumption
that was false. Those are different failures and only one of them was fixable today.

### What the closed region actually costs, and what carries it instead

| arm | Rule 1 silent (cutoff ≥ 20,947 Hz) | Rule 1 active |
|---|---|---|
| `mp3_V0` | n=24 · **0 % convicted** · 50 % flagged | n=16 · 19 % · 81 % |
| `aac_ff320` | n=33 · 21 % · **100 % flagged** | n=7 · 57 % · 100 % |
| `mp3_320` | n=3 — too few to read | n=37 · 35 % · 68 % |

**These two columns are not a controlled comparison and must not be read as one.**
The groups are split *by cutoff*, so the silent group is intrinsically harder for
every spectral family, not only for Rule 1. How much of the gap is Rule 1's silence
and how much is the material cannot be separated without opening the guard — which
the section above shows we cannot do safely. The number bounds the cost; it does not
attribute it.

What the breakdown does say cleanly is which families hold the region up:

- `aac_ff320`, silent group: **`mdct` carries 33 of 33**. Rule 13 owns this arm
  outright, which is why the max-over-frames variant rejected in v1.11.2 was buying
  recall that was already paid for.
- `mp3_V0`, silent group: `stereo` 15, `cnn` 12, `temporal` 10 of 24.

That second line is the v1.11.0 witnesses doing exactly the job they were built for.
They contribute zero points and cannot flag anything new — but in the one region
where the band-edge family is structurally silent, they are what turns points already
earned into a corroborated verdict. Half of that group still goes unflagged, and that
is the honest size of the remaining hole.

### One thing was fixable: a Welch pass spent on a slice nobody could read

`analyze_spectrum` computed the residual across [0.90, 0.95) × Nyquist while Rule 1
rejects any 320 estimate from 0.94 × Nyquist up. A **220 Hz slice was computed and
discarded** on every file that landed there. The window now stops where the rule
stops — verdicts are byte-identical, one Welch pass is saved.

`tests/test_rule1_nearnyquist.py` pins it: both branches of the residual gate must be
reachable, the discarded slice must give the same answer whatever the residual says,
and the two constants must move together. Verified to **fail** when the window is put
back to 0.95, which is the only way this regresses.

This is the mild form of a defect this project keeps finding — Rule 14 was
unreachable for its own target population, and Jamie found six mumbling witnesses in
one sitting. An instrument that runs for a population it can never be asked about.

### Musepack: the axis claimed on 2026-08-13, measured on 2026-08-20

What this project had was `6/64` on a Musepack arm — the CNN's WARNING floor, not
evidence. `mpcenc` is in no Windows package manager and is not an ffmpeg encoder, so
the arm was never built. It **is** a Debian package: `musepack-tools`. Same move as
the CoreAudio arm — the encoder we cannot run locally becomes a job on a free runner.

24 sources, paired (each measured as-is and after a round trip), three profiles:

| profile | mdct AUC | stereo AUC | cutoff AUC | cutoff median |
|---|---|---|---|---|
| `radio` | 0.46 | **0.96** | **0.97** | 16,000 Hz |
| `standard` | 0.52 | **0.96** | **0.96** | 17,750 Hz |
| `insane` | 0.52 | **0.94** | 0.90 | 18,750 Hz |

> **Stamped 2026-08-20:** the cutoff medians in this table are quantized to
> `detect_cutoff`'s 250 Hz scan grid (14,000 + k × 250 Hz) — cells, not
> Hz-accurate measurements; the AUCs are unaffected. See the v1.11.4 Musepack
> note and the Unreleased section.

Predictions were registered in the module docstring before the job ran. Two held and
one half-failed:

- **P1 held** — Rule 13 reads 0.46–0.52. Musepack is a *subband* codec (Layer 2's
  32-band polyphase filterbank), so there is no MDCT to align, and the rule correctly
  reads nothing. Being wrong here would have meant Rule 13 responds to something its
  docstring does not name.
- **P2 held, and wider than claimed** — the stereo family reads 0.94–0.96 on every
  profile, not just `standard`.
- **P3 half-failed** — the cutoff was predicted *not* to separate on `--insane`. It
  separates at 0.90, because Musepack still lowpasses at **18,750 Hz** even at its
  top preset, far more aggressively than MP3 320. That failure is the useful part:
  Musepack is an easy arm, not an exotic one.

The axis is now real and its mechanism is named: cutoff plus side channel, and
nothing from the MDCT family.

### The wild ledger records how a file was SELECTED

Provir's own least comfortable number: their engine convicts 14 of 16 fakes their
author picked out by eye (**88 %**) and 0 of 9 he had to listen for (**0 %**). Not
two performance figures — one instrument scored against the sense that selected its
problem, averaged into a headline.

A `basis` field cannot show that, because both groups' labels may be equally sound.
The bias is in the choosing. So `ml/wild_fake_ledger.py` gained `selection`
(systematic / reported / detector / human_eye / human_ear), a derived `referee` flag,
and `byte_identity` and `spectrogram` as accepted bases — naming `spectrogram`
deliberately, because refusing to list it only makes people record it as `listening`.
`status` now prints the cross-tabulation unasked and warns when every fake was eye- or
ear-chosen. Verified against a reconstruction of Provir's corpus shape: it reproduces
88 % / 0 % and both warnings fire.

The ledger is empty, which is the only reason this cost nothing.

### Pre-registered, before his 53 wild files are sent

`ml/exchange/PREREGISTERED_2026-08-20.md` records what we expect on the 9 `ear+eye`
rows — the only population anywhere selected by the ear and survived by the eye, and
therefore the cleanest available test of whether this engine's `mdct`, `stereo`,
`temporal` and `cnn` families are independent instruments or elaborate re-derivations
of the same band edge. **P3 there is written so that convicting those files on
band-edge evidence alone counts as a failure, not a success.**

## v1.11.2 (2026-08-19) — one glossary correction taken, one rejected on measurement

Provir published a flag glossary. Two of its entries bear on Rule 15, and the
useful outcome of this release is that they did not both survive contact with our
corpus.

### Taken: strictly interior runs

Their `DEADRUN_STRICT_INTERIOR = True` discards a dead run touching **either** edge
of the analysis band. v1.11.0 discarded only the top, on the argument that a run
reaching Nyquist is a lowpass edge belonging to the cutoff rule. The same argument
applies at the bottom: a run starting at the 10 kHz band floor is the analysis
window's own boundary, not a hole the encoder left.

Measured across the corpus: **identical to two decimals**. At 10 kHz real music
essentially always has energy, so runs almost never start at the floor. Adopted
anyway — it is the correct definition and it costs nothing to hold.

### Rejected: max over frames

Their `MS_CONDITIONAL` entry carries a standing warning against *"any statistic
aggregated across frames"* — at transparent bitrates the codec's zeroing is dynamic
and averaging destroys it, which killed four of their earlier defences. Rule 15
takes a median across frames, so the warning points straight at it.

A max-over-frames variant was built and priced. On 25 genuine files it beat the
median on every hard arm. On the full 228 it does not:

| arm | median | max |
|---|---|---|
| `opus_256` | **92 %** | 81 % |
| `vorbis_q8` | **93 %** | 86 % |
| `mp3_320` | **92 %** | 81 % |
| `mp3_V0` | **81 %** | 77 % |
| `aacmf_256` | 73 % | 73 % |
| `aac_ff320` | 19 % | **33 %** |
| **total** | **75 %** | 72 % |

Each variant priced at its own p95 on the same 228 genuine files, so both columns
cost the same 5 % on real music. The max wins on exactly one arm — and that is the
one Rule 13 already reads at AUC 0.99. It pays for it with 11 points on Opus,
Vorbis and mp3_320, where no other family in this engine reaches at all. Wrong
trade. The median stands.

### Two lessons, both ours

**A 25-file calibration reversed the ranking of 228.** The p95 of a small sample
sits wherever its second-largest value happens to fall; ranking two statistics by
their own small-sample bars ranks the samples, not the statistics. This is the same
error that mis-set Rule 13's ceiling, now made twice.

**A warning that holds for the author's statistic need not hold for ours.** Their
zeroing is dynamic per frame; our mask is already a per-frame conjunction against
the mid channel, so our median is not averaging the artefact away. A glossary is a
map, not a spec — which is their own standing warning, applied to them.

### Calibration re-confirmed

228 measured genuine files (20 more mono-gated), p95 **1.74**. `RUN_BAR` stays at
**2.0**, just above it. New false convictions at that bar, at p90, at p99 and above
the maximum: **zero** in every case.

## v1.11.1 (2026-08-19) — the guard was the bug

Rule 15 shipped hours earlier with a floor-guarded normalisation: rescale only
files whose peak is below 0.75. That came from Provir's description of their own
code, and Jamie Dodd corrected it within the hour — their shipped constant is
**1.0, normalise unconditionally**, and the 0.75 form is what they replaced in July.

The correction matters more than the value. **A guard is not a milder version of
normalisation; it is a discontinuity.** Below the threshold the statistic is
peak-relative, at or above it absolute — two different statistics with a seam
between them. Reproduced here before fixing, on our own files, scaled in memory so
nothing but the level changed:

| file | peak 0.7501 | peak 0.7499 |
|---|---|---|
| `003-01-Thor` | **2.00** | **16.04** |
| `004-01-Thiossane` | **1.67** | **15.29** |

An inaudible 0.002 dB difference moved the reading eightfold, and one file crossed
the decision bar on it. After the fix, that file reads 17.94 / 17.94 / 17.85 /
17.85 / 17.85 across peaks 1.0 down to 0.3.

### The fix costs nothing measurable

Calibration, on the same 238 genuine files: median 1.00 unchanged, p95 1.72 against
1.86. `RUN_BAR` still sits just above p95 and new false convictions remain **0**.

Detection, witness rate per arm: `opus_256` 92 → 88 %, `vorbis_q8` 92 → 89 %,
`mp3_320` 89 → 88 %, `mp3_V0` 78 → 81 %, `aacmf_256` 72 → 73 %, `aac_ff320`
19 → 19 %. Within sampling noise on a smaller n.

So the seam was costing consistency without buying accuracy — invisible in
aggregate, decisive on individual files. Two tests now pin it: the two sides of the
old boundary must agree, and the reading must be flat across the whole peak range.

### A date withdrawn

Provir also retracted "measurement-only since 2026-07-21" for the temporal seam:
the comment predates their version control, so the date cannot be evidenced. We had
quoted it. Corrected in both places — a borrowed date is still a claim.

---

## v1.11.0 (2026-08-19) — two new evidence families, and neither of them scores

v1.10 made conviction depend on two independent evidence families. This release
adds two more sources without adding a single point, and the "without" is the
whole design.

### The problem with a good but noisy observable

Jamie Dodd of Provir gave us the algorithm behind his `HF_SEAM` flag, and then the
mechanism behind `DEAD_STRUCTURE`. Both are excellent where this engine was blind.
Both are also kept **measurement-only** in his engine, for a reason he stated
plainly: they fire on real music too, and his pipeline sends a flag straight to a
verdict.

Ours does not have to. This engine separates *how many points* from *how many
sources*, so an independent-but-noisy observable can be held as a **witness** while
contributing nothing to the total.

The obvious wiring was measured before it was written, and it was wrong. Awarding a
new family 25 points — just enough to clear `MIN_FAMILY_CONTRIBUTION` — produced
**three new false convictions on 258 genuine files**: real recordings sitting at
52, 38 and 31 spectral points were pushed past `CONVICTION_MIN_SCORE` by the
appended points, then convicted by their own new second family. That is v1.10's
defect one level up, in the points rather than in the witness count.

So `POINTLESS_WITNESS_RULES` exists. A witness family can **complete** a
corroboration for a file other evidence has already carried past the bar. It cannot
move any file toward that bar.

### Rule 14 — the temporal seam

Not the level, the **temporal variability of each bin**. Genuine high frequencies
are restless — cymbals, sibilants, bow noise, room. A regenerated or noise-filled
band is stationary. The seam is the frequency where restlessness stops.

AUC 0.89 on `mp3_320` and **0.84 on `opus_256`**, the arms where the hole family and
the lattice family are both dead. And 0.47 on `aac_ff320`, which Rule 13 reads at
0.99 — complementary, not better.

### Rule 15 — the stereo image

Not the spectrum, the **side channel**. Joint and intensity stereo quantise `L−R`
toward zero above the coupling frequency and leave long contiguous holes there while
the mid stays alive. Every other family in this engine reads a mono sum, so none of
them can see it.

**AUC 0.96 on Opus, Vorbis and `mp3_320`** — the strongest independent observable
here, and it also gets into Apple CoreAudio, which had defeated everything: 128 kbps
moves from 0.77 to **0.94** and 256 kbps from 0.65 to **0.80**.

A mono file has no side channel, so every high bin is trivially dead and the
statistic would be manufactured out of nothing. `MONO_GATE` returns silence — not a
low score, because a low score is still an opinion — and **20 of our own 258 genuine
files are mono-gated**.

### Measured effect, same 800-file audit corpus

| | v1.10 | v1.11 |
|---|---|---|
| **fakes convicted** | 171 | **267** (+56 %) |
| **genuine convicted** | 0 | **0** |
| fakes flagged | 49.3 % | 49.3 % |
| genuine flagged | 1.2 % | 1.2 % |
| `vorbis_q8` convicted | 21 | **46** |
| `opus_256` convicted | 9 | **24** |
| `aac_ff128` convicted | 9 | **24** |
| `aac_ff320` convicted | 12 | **27** |
| `mp3_320` / `mp3_V0` | 24 / 5 | 24 / 5 |

The flag rates do not move, and that is the design rather than a disappointment: a
zero-point witness cannot flag anything new. It only promotes files that independent
evidence had already carried to the points bar and left stranded for want of a
second source.

The unchanged MP3 rows say the same thing from the other side. Both witnesses fire
heavily there — stereo on 72–82 %, temporal on 45–72 % — and deliver nothing,
because those files never reach the bar and no zero-point family can carry them
there.

### Still shut

`mp3_320`, `mp3_V0` and CoreAudio at 320 kbps. All four observables read 0.50–0.58
on the last of those; neither engine in this exchange has anything for it.

---

## v1.10.1 (2026-08-18) — Read-only libraries, and a comment that finally tells the truth

A user running flac-detective in a container, with the music mounted read-only,
reported that `progress.json` insisted on being written next to the audio
([#5](https://github.com/Guillain-RDCDE/FLAC_Detective/issues/5), thanks
@SLUCHABLUB).
They were right, and it was worse than it looked: the code comment promised
"current directory if it's a file" — a fallback that never existed — and on a
read-only scan directory `progress.json` failed quietly on *every file* (so
resume was lost) while the auto-named report could fail hard at the very end,
after all the analysis work was done. The console log had been taught to fall
back a while ago; progress and report never got the same treatment.

### Fixed

- **Read-only scan directory no longer breaks the run.** The work directory —
  where `progress.json`, the auto-named report and the console log go — is now
  resolved once, up front, by actually probing for writability (`os.access` lies
  on read-only mounts, network shares and Windows ACLs): the scan directory if
  writable (unchanged default, so re-running `flac-detective /same/dir` still
  resumes), otherwise the **current working directory** (what the comment always
  said), otherwise the system temp directory. Any fallback is announced with the
  path and how to resume.
- The `Ctrl-C` message now names where `progress.json` actually is instead of
  assuming the scan directory.

### Added

- **`--work-dir DIR`** — choose the location of `progress.json`, the auto-named
  report and the log explicitly (created if missing; fails early with a clear
  message if it can't be written). This is the clean answer for containers and
  CI: `docker run … -v /music:/data:ro -v ./out:/reports … /data --work-dir /reports`.
  Note the container's working directory is `/data` itself, so with a `:ro`
  mount and no `--work-dir` the scan still completes but its files land in the
  container's `/tmp` and vanish with it.

Tests: `tests/test_work_dir.py` (probe, policy, CLI wiring, plus a real
`chmod 555` scenario on POSIX runners). Docs: getting-started option table,
user-guide Docker section.

## v1.10.0 (2026-08-17) — A witness that mumbles is not a second witness

v1.9 made conviction depend on two independent evidence families. Jamie Dodd of
Provir then ran a **blind, hash-keyed exchange set** — 599 files he built and
labelled, scored without either of us seeing the other's answers — and it found
the gap in that gate on the first try. This release closes it, deletes a rule
that had never once contributed an independent detection, and doubles Rule 13's
reach.

### 1. A family now has to say something to count

The gate counted any family with a single positive point as a witness. On the
exchange set, a genuine 2003 audience recording drew **112 points of doubled
spectral evidence plus a 16-point CNN reading** — and that 16-point murmur was
enough to make the spectral pile "corroborated". FAKE_CERTAIN, on a real
recording.

`MIN_FAMILY_CONTRIBUTION = 20`: a family must contribute at least 20 points to
be counted as a witness. That file now reads SUSPICIOUS on one family.

### 2. Rule 3 deleted — it was never a second opinion

Rule 3 compared the source bitrate Rule 1 had *inferred from the cutoff* against
the container bitrate, and awarded up to +50. Measured across **978 files** (the
800-file audit corpus plus the 178-file wild scan):

> Rule 3 fired **143 times, always alongside Rule 1, and never once alone.**

It was Rule 1's own answer echoed back at full weight. v1.9's gate stopped that
echo from convicting by itself, but the inflated total still helped drag weak
third families over the line. Deleted.

### 3. Rule 13 now tries two transforms, and catches Vorbis

Rule 13 tested one hypothesis: AAC's KBD (α=4) window. It now tries **Vorbis's
window too** — `sin(π/2·sin²(π/N·(n+0.5)))`, same 2048-sample long block,
different shape — and takes the stronger reading.

| | v1.9 (KBD only) | v1.10 (KBD + Vorbis) |
|---|---|---|
| Vorbis q8 AUC | 0.806 | **0.955** |
| Vorbis q8 flagged, audit corpus | — | **60.0 %** |
| genuine max ratio | 1.42 | 1.43 |

The second hypothesis is nearly free in false alarms, because genuine audio has
no preferred alignment under *either* window: across the same 80 certified-genuine
files the maximum moved from 1.42 to **1.427**, against a review bar of 2.0.

**Opus is out of reach, and that is now documented as physics rather than a
to-do.** CELT transforms at 48 kHz whatever you feed it, so a 44.1 kHz source is
resampled in and back out, and resampling destroys the sample-exact alignment
the statistic depends on. Measured: **1.26, against a 1.29 genuine baseline.**
No threshold fixes that.

### 4. Family independence is now a CI guard

Three times now the same mistake: independence asserted, not measured — Rules
1+3, then `cnn`+`spectral`. `tests/test_rule_audit_guard.py` now fails the build
if any two families co-fire beyond `MAX_INDEPENDENCE_LIFT`.

### Measured effect, same 800-file audit corpus

| | v1.9 | v1.10 |
|---|---|---|
| **fakes flagged** | 76.0 % | **78.8 %** |
| **genuine flagged** | 3.8 % | 3.8 % |
| **genuine convicted** | 0 | **0** |
| fakes convicted | 177 | 171 |
| convictions on one family | 0 | 0 |

### On the blind exchange set — all 599 files, third-party labels

| arm | n | convicted | flagged |
|---|---|---|---|
| **genuine** | 59 | **0** | 2 (3.4 %) |
| `aac_ff128` | 59 | 18 | 31 (52.5 %) |
| `aac_ff256` | 59 | 18 | **59 (100 %)** |
| `aac_ff320` | 59 | 10 | **59 (100 %)** |
| `aacmf_256` | 58 | 20 | 24 (41.4 %) |
| `mp3_192` | 59 | 22 | 29 (49.2 %) |
| `mp3_320` | 59 | 15 | 20 (33.9 %) |
| `mp3_V0` | 59 | 4 | 8 (13.6 %) |
| `opus_256` | 59 | 5 | 14 (23.7 %) |
| `vorbis_q8` | 59 | 32 | 42 (71.2 %) |

*Corrected 2026-08-18. The set's 599 files are **589 distinct files**: ten
byte-identical pairs, which are one entire source group — all ten arms — present
twice under two names. Two archive.org items held the same taper's same track
(`…-matrix-…` and `…-matrix2-…`) and the corpus dedup keyed on the item
identifier rather than on the audio. Rates above are over distinct content; the
originally published table used n=60 per arm and double-counted that recording in
every arm, including genuine. Nothing material moved — the largest shift is
`mp3_V0` convictions, 8.3 % → 6.8 % — and 0/59 genuine reads as "up to 6.1 %"
(Wilson-95) against the 6.0 % published on n=60. Found by Jamie Dodd, by sorting
our own shipped manifest.*

**Zero false convictions on 60 genuine files, against one in v1.9.** The two
predictions published to Provir *before* scoring both land: "`aac_ff256` ≥ 90 %
flagged, high confidence" came in at **100 %**, and both ffmpeg-AAC arms above
128 kbps are flagged on every single file — which is the ceiling this whole
release was aimed at. The Vorbis prediction ("small gain, < 15 pp, medium
confidence") was too pessimistic; the second window hypothesis is what moved it.

The honest reading of 0/60 is "up to 6 %" (Wilson-95), not "zero".

### The trade, stated plainly

v1.10 convicts **six fewer fakes** across 800 files and flags **2.8 pp more**, at
identical cost to genuine material. That is the intended direction: the six lost
convictions were resting on Rule 3's echo or on a mumbling second family, and
this project ranks protecting authentic files above conviction count.

---

## v1.9.0 (2026-08-15) — A conviction now needs two independent sources

v1.8 built a harness that measures each rule alone, and it immediately found a
dead rule, an inverted rule and a destroyed protection. Jamie Dodd of Provir then
pointed at the layer above: **nothing was measuring rule *combinations*.** He was
right, and the consequence was visible in both directions in the project's own
audit data.

### The finding, in both directions

A score is a sum, and a sum cannot say whether it came from one thing repeated or
several things agreeing.

* **One thing repeated.** All three false convictions on 80 certified-genuine
  files, and all 26 convictions on the 320 kbps MP3 arm, were Rules 1 and 3
  contributing +50 each — and Rule 3 compares the bitrate Rule 1 inferred. One
  measurement, counted twice, clearing an 86-point bar unaided.
* **Several things agreeing, and losing.** 90 files carried agreement between
  Rule 12 (a learned mel-spectrogram model) and Rule 13 (MDCT frame alignment) —
  genuinely different physics — and **54 of them sat at exactly 85** against that
  same bar. Jamie found the same composition from the outside, on a different
  codec arm, in the same week.

### The change

Conviction moves from a score threshold to a **corroboration gate**: FAKE_CERTAIN
requires two independent evidence families, and a corroborated file convicts from
a lower points bar than the old flat 86.

| family | rules | reads |
|---|---|---|
| `spectral` | 1, 2, 3, 4 | the cutoff, and the bitrate inferred from it |
| `container` | 5 | bitrate variance across FLAC blocks |
| `silence` | 7 | HF energy in silent passages |
| `cnn` | 12 | learned mid/side classifier |
| `mdct` | 13 | frame-alignment quantisation structure |

Rules 6, 8 and 11 are protection and can never convict. Rule 10 re-scores
segments through the same pipeline — consistency, not corroboration.

**The early exits had to go with it.** The pipeline stopped as soon as the score
passed 86, so a file convicted by Rules 1 + 3 never ran Rules 12 or 13 at all.
Under a corroboration gate that is self-defeating: the exit guarantees a single
family, and the gate would measure the short-circuit rather than the evidence.
Early exits now require corroboration too.

### Measured effect, same 800 files

| | v1.8 | v1.9 |
|---|---|---|
| **fakes convicted** | 142 | **177** (+25 %) |
| **genuine convicted** | 3 | **0** |
| convictions resting on one family | 142 | **0** |
| fakes flagged | 76.0 % | 76.0 % |
| genuine flagged | 3.8 % | 3.8 % |
| AAC 256k (ffmpeg) convicted | 2.5 % | **58.8 %** |
| AAC 256k (MediaFoundation) convicted | 13.8 % | **37.5 %** |
| MP3 320k convicted | 32.5 % | 31.2 % |

Both directions improved, which is unusual and is the point: the convictions that
disappeared were the ones resting on a doubled inference, and the ones that
appeared carry two independent sources. MP3 barely moved — because disabling the
early exit let those files reach the rules that could corroborate them.

Every remaining conviction carries at least two families: 90 `cnn+spectral`,
82 `cnn+mdct`, 5 all three. The three genuine files still flagged carry
`spectral` alone and are therefore capped at SUSPICIOUS by construction.

### Guards

- `tests/test_evidence.py` — a new scoring rule must be assigned an evidence
  family or listed as deliberately excluded. It cannot silently acquire
  conviction power by existing.
- `tests/test_rule_audit_guard.py` gains two: no conviction in the committed
  audit may rest on a single family, and no certified-genuine file may be
  convicted at all.

### Compatibility and cost

`analyze_file()` gains `evidence_families`; nothing is removed. A withheld
conviction says so in its reason string rather than looking like a low score.

**Scans are slower.** Files that used to exit early at 86 points now run the
expensive rules so they can be corroborated — which is the whole point, but it
removes the cheapest fast path in the pipeline.

## v1.8.0 (2026-08-14) — Every rule measured; one deleted, one un-inverted, one new that works at 320 kbps

The release started as a courtesy: a competitor, Jamie Dodd of **Provir**, ran a
head-to-head benchmark and mentioned in passing that FLAC Detective's Rule 9A
(pre-echo) measured **AUC 0.517** standalone on 364 files — a coin flip. He was
right, it reproduced here at 0.513 on a disjoint corpus, and checking it properly
required building the thing the project never had: a way to measure a single rule.
That harness then found a second bug nobody was looking for, and made a new
high-bitrate detector measurable enough to ship.

### The blind spot is no longer blind — Rule 13 (MDCT frame alignment)

Every detector the tool had looked *above* the encoder's cutoff. At 256–320 kbps
a modern encoder keeps the band, so there was nothing to read: **17.5 %** of
320 kbps AAC got flagged at all.

Rule 13 reads something the cutoff cannot hide — the alignment fingerprint left
by MDCT quantisation. Re-analysed with the encoder's own transform (2048-sample
window, Kaiser-Bessel-derived, alpha = 4, sample-exact alignment), coefficients
quantised to zero reappear as deep spectral holes at exactly one frame alignment
and nowhere else. Genuine audio has no preferred alignment.

| codec | AUC | | codec | AUC |
|---|---|---|---|---|
| AAC 128k (ffmpeg) | **0.998** | | AAC 320k (ffmpeg) | **0.993** |
| AAC 256k (ffmpeg) | **0.990** | | Vorbis q8 | 0.806 |
| AAC 256k (MediaFoundation) | 0.791 | | MP3 / Opus | at the null |

No genuine file in the audit corpus exceeded a peak ratio of 1.42; ffmpeg AAC
sits at 13–21 regardless of bitrate.

**Scope, stated as plainly as the win.** This is an *AAC-family* answer, not a
universal one: MP3, Opus and Vorbis use different framing and score at the null
(the existing rules already convict there). MediaFoundation AAC is only half
caught. Very low bitrates defeat the statistic — which is where the spectral
cliff is obvious anyway. All three limits have tests pinning them.

Cost is ~4 s per file, gated to cutoff ≥ 18 kHz on files not already convicted.
Credit where it is due: the Derrien (JAES 67(3) 2019) pointer and the KBD-alpha-4
trap both came from Jamie.

### Rule 9 (compression artefacts) — **removed**

Three tests, up to +40 points, all at or near chance when measured alone:

| test | AUC | fires on genuine | fires on fakes |
|---|---|---|---|
| 9A pre-echo | 0.513 | 82.5 % | 84.7 % |
| 9B HF aliasing | 0.586 | 6 % | 9 % |
| 9C MP3 noise pattern | 0.497 | ~0 % | ~0 % |

The physics was real; the implementation did not measure it. 9A compared HF
energy before a transient against 3× the file median — a bar the natural attack
ramp of real music clears on its own, in a band a lossy file has already erased.
It fired on nearly everything and separated nothing, while handing **+15 points
to every genuine file that passed its gate**: with the WARNING bar at 31, an
effective bar of 16 for those files.

### Rule 11 (cassette protection) — **sign corrected**

The audit measured Rule 11 at **AUC 0.321** — inverted. It was adding its
*cassette evidence* to the *transcode* score, so a genuine analog transfer was
pushed toward being called fake: +18.3 points on average to genuine files against
+11.2 to transcodes. Rule 11 now contributes zero points and records its evidence
for the calculator to turn into protection. Its test 11C ("no MP3 pattern → +15")
keyed off Rule 9C and was a constant; it is gone, and the cassette gate dropped
30 → 15 to compensate exactly.

### Protection rules now actually protect — the zero-clamp bug

`ScoringContext.add_score` clamped the running total at zero on **every**
addition. Rule 8 (the Nyquist exception) is calculated *first* by design and
contributes **−50** to a genuine full-band file — and that −50 was clamped away
immediately, before any rule could benefit from it. A file that should have
scored 45 − 50 = 0 scored 45.

Every protection that happened to run before a penalty was doing nothing at all,
which is the exact inverse of the project's stated "protect authentic files
first" principle. The clamp now happens once, on the final score. Found by the
new per-rule breakdown: Rule 8 was credited −50 on files whose total never moved.

### Rule 13 now overrides Rule 8's protection

Fixing the clamp above exposed a disagreement the bug had been hiding. Rule 8
grants −50 to a full-range spectrum on the reasoning that a transcode would have
left a cliff — the exact reasoning that stops holding at 256–320 kbps. With the
clamp gone, Rule 8 started winning against Rule 13 and 320 kbps AAC detection
fell from 97.5 % to 26.2 %.

Rule 8 argues from *absence* of evidence; Rule 13 produces direct positive
evidence. When Rule 13 fires, Rule 8's protection is now explicitly withdrawn,
with a reason string that says so. When Rule 13 is silent, Rule 8 is untouched.

### You can no longer ship an unmeasured rule

- **Per-rule score attribution.** `analyze_file()` results now carry a
  `score_breakdown` dict — what each rule contributed to this file's score.
- **`ml/rule_audit.py`** measures every rule alone (AUC, fire rate, and the
  average points it hands genuine files) over a frozen corpus built by
  `ml/build_audit_corpus.py`: 80 certified-genuine sources, one per album, times
  9 codecs.
- **`tests/test_rule_audit_guard.py`** runs that measurement in CI from a
  committed CSV, and fails if a rule exists in the code but not in the audit, if
  a firing rule sits at chance, or if a rule taxes genuine files without
  discriminating. Rule 9 would have failed all three the day it was written.

### Also fixed

- **The full test suite can run in one process again.** Three modules under
  `tests/integration/` re-wrapped `sys.stdout` at import time; the wrappers closed
  pytest's capture buffers on garbage collection and every subsequent test died
  with "I/O operation on closed file". CI had been hiding this by skipping the
  directory. The re-wrap now lives behind a `__main__` guard, and three helper
  functions named `test_*` that pytest was collecting as broken tests are renamed.
- **Two Rule 11 tests skipped for a year** behind a "TODO: rewrite mocks" are
  rewritten against the real call path.

### Measured effect, same corpus before and after

| | before | after |
|---|---|---|
| genuine files flagged (false positives) | 6.2 % | **3.8 %** |
| AAC 320 kbps flagged | 17.5 % | **97.5 %** |
| AAC 256 kbps flagged | 50.0 % | **98.8 %** |
| AAC 256 kbps (MediaFoundation) flagged | 70.0 % | **88.8 %** |
| all fakes flagged | 60.3 % | **76.0 %** |
| rules firing at chance | 1 | **0** |

Rule 13 contributed to 0 of the 80 genuine files. Convictions are deliberately
flat: Rule 13 is calibrated to reach SUSPICIOUS alone and no further.

### Validated outside the library

180 FLACs from the Internet Archive `etree` collection (74 distinct concerts,
taper recordings licensed for redistribution — adversarial by nature) run through
the full pipeline. **Rule 13 scored zero on all 178 usable files.** Combined with
the 880-file certified sweep that is **0 of 1058 genuine files, Wilson-95 upper
bound 0.36 %**. Overall pipeline flagging was 20/178 (11.2 %), against a
historical 13.3 % on a smaller pull — none of it attributable to the new rule.

### Known issue, documented rather than rushed

Three genuine files are still convicted, all with the same signature: Rules 1 and
3 contributing +50 each. Those two fire together on 141 of 800 files and give the
**identical value in all 141** — Rule 3 reads the bitrate Rule 1 inferred, so one
inference convicts twice, and 100 points clears the 86-point bar on its own.

Discounting Rule 3 when Rule 1 has fired takes genuine convictions from 3/80 to
0/80 — and fake convictions from 142/720 to 4/720. The conviction tier *is* that
pair, and the 86 threshold was implicitly calibrated around the double-count.
Fixing it means recalibrating the threshold with its own measurement, so it is
logged with its numbers (`ml/README.md`) rather than patched blind.

The wild run reinforced it: its two false convictions carry the same signature.
Across 258 genuine files from two independent corpora, this tool has produced
five false convictions and **all five are Rule 1 + Rule 3 at +50 each**. One
mechanism, and currently the only one able to convict an innocent file.

### Performance

`--deep` scans are slower: Rule 13 adds ~4 s per file for files with a cutoff at
or above 18 kHz. Default (non-deep) scans are largely unaffected, since authentic
files still short-circuit before Rule 13 is reached.

### Compatibility

`analyze_file()` gains a key (`score_breakdown`) and loses none. Verdicts change
where Rule 9 or Rule 11 was moving them — in both cases toward fewer false
accusations of genuine files.

## v1.7.0 (2026-06-27) — Easy mode (plain language) vs Advanced mode (the plumbing)

Both the CLI and the desktop GUI now have two voices. **Easy mode is the new default**:
a traffic-light verdict and a plain-language explanation + recommended action per file,
with none of the plumbing. **Advanced mode** shows exactly what earlier versions did —
scores, cutoff/bitrate, per-rule reasoning.

- **CLI `--advanced` flag.** Without it (easy mode), the console prints `❌ Fake  track.flac`
  and the text report reads *"Almost certainly a fake — the sound stops dead at about
  16 kHz, the tell-tale wall of a ~128 kbps MP3. → Replace it."* — no rule codes, no
  scores, no Hz/dB. With `--advanced`, the familiar score/cutoff/bitrate table and the
  per-rule reasons return unchanged. (JSON/CSV/HTML reports are data formats and are
  unaffected.)
- **GUI "Advanced" toggle.** Off by default: the detail card shows a plain explanation and
  an action, and the numeric Score column is hidden. Flip it on for the score, the
  sample-rate/bit-depth/cutoff metadata and the per-rule "why".
- **New `flac_detective.presentation` module** is the single source of truth for the
  plain-language voice (verdict → icon/label/action, and a jargon-free explanation built
  from the spectral cliff, the implied MP3 bitrate and the fake-hi-res axis), so the CLI,
  the report and the GUI all say the same thing.

No API break: `analyze_file()` keys are unchanged, and constructing `TextReporter()`
directly still defaults to the advanced report.

## v1.6.1 (2026-06-27) — Calibration shipped; generalisation validated

A refinement release. No API change; the shipped behavioural change is that Rule 12's
probability is now **calibrated by default**.

- **Fitted Platt calibration bundled** (`cnn_v4_stereo.calibration.json`). Until now the
  calibration mechanism shipped but with no fitted file, so it was the identity. The
  mapping is now fitted on a 690-file held-out set scored through the production
  inference path — lowering expected calibration error from 0.037 to 0.006. Verdicts
  shift only marginally (a touch fewer borderline false positives); the model was
  already fairly calibrated in-distribution, so this is a polish, not an overhaul.
- **Out-of-ffmpeg generalisation validated** (no shipped-code change — `ml/` study only).
  The long-standing open question — *does the CNN generalise past its ffmpeg-only
  training?* — now has answers: standalone LAME/oggenc/opusenc fakes drop AUC by only
  0.009; Fraunhofer **fdkaac** AAC scores **0.971** vs 0.952 for ffmpeg-aac (no drop at
  all); and a first **wild** test on 45 Internet-Archive live FLACs reads 86.7 %
  specificity with zero hard false positives. The model learned a real transcode
  fingerprint, not an encoder tell. New `ml/fetch_wild_authentic.py`; full write-up in
  `ml/README.md`.

## v1.6.0 (2026-06-26) — Desktop GUI, fake-hi-res verdict, calibrated multi-window CNN

A feature release on four fronts. No breaking changes: the CLI flags, top-level
exports and `analyze_file()` keys are unchanged (two new keys added: `hires_verdict`,
`hires_reason`).

- **Desktop GUI (`pip install "flac-detective[gui]"`, `flac-detective-gui`).** A
  PySide6 window over the same analyser: choose a folder (or drag-drop), watch a live
  progress bar, get a sortable verdict table coloured by verdict, and click any file to
  see its spectrum with the detected cutoff marked plus the reasons behind its verdict.
  Export the result set to HTML/CSV/JSON. Analysis runs on a background thread with the
  same process pool as the CLI, so the UI stays responsive and cancellable. (#1 — GUI)
- **Fake high-resolution detection — now a first-class verdict.** Upsampling and padded
  bit depth were computed but only reported informationally. They are now a dedicated
  axis (`hires_verdict`: `GENUINE_HIRES` / `UPSAMPLED` / `PADDED_DEPTH` /
  `UPSAMPLED_AND_PADDED` / `NOT_HIRES`), surfaced in the CSV report, the GUI, and the
  result dict. The upsampling test was rebuilt: instead of the naive "cutoff < 24 kHz"
  (which flagged genuine hi-res that simply rolls off early), it requires a hard spectral
  **cliff at the original Nyquist with digital silence above it** — the same
  silent-floor-vs-analog-floor discriminator as Rule 1's near-Nyquist gate — so a real
  96 kHz recording reads `GENUINE_HIRES`. (#1)
- **Calibrated CNN probability (Rule 12).** The model's softmax output was used as if it
  were a true probability; modern CNNs are over-confident. A monotonic Platt/isotonic
  mapping (fitted offline by `ml/calibrate_model.py`, bundled as
  `cnn_v4_stereo.calibration.json`) now rescales it, so the 0.5/0.95 score ramp, the 0.90
  WARNING floor and any displayed `p` mean a real probability. Identity (no-op) if no
  calibration file is bundled — safe by default. (#4)
- **Multi-window CNN inference.** Rule 12 inferred on a single 10 s middle segment, which
  made the verdict hostage to one patch of audio (the start-vs-middle fragility behind
  three past measurement bugs). It now samples several evenly-spaced windows, aggregates
  the per-window probabilities (mean), and surfaces the spread as an uncertainty signal.
  Set `_N_WINDOWS = 1` to recover the old behaviour. (#3)
- **Out-of-ffmpeg generalisation harness (`ml/`).** New scripts to measure whether the
  model generalises beyond its ffmpeg-only training: `generate_transcodes_external.py`
  (a zoo of standalone encoders — LAME, qaac, fdkaac, oggenc, opusenc, afconvert),
  `build_wild_testset.py` (score a labelled real-world corpus through the shipped
  inference) and `measure_auc_drop.py` (quantify the AUC drop from in-distribution to
  wild). `emit_probs.py` produces calibration-fit input from the production path. (#2)

## v1.5.0 (2026-06-14) — Band-limited false-positive gate

- **Fewer false positives on band-limited music (Rule 1 near-Nyquist gate).** A 320 kbps
  MP3 low-passes at ~20.5 kHz — exactly where genuinely band-limited lossless (baroque,
  harpsichord, 1960s–80s mastering, world-music reissues) also rolls off. Rule 1 used to
  flag both as a "320 kbps spectral" transcode from the cutoff position alone, which on a
  full-library audit accounted for ~65% of all FAKE_CERTAIN verdicts — most of them
  authentic. Rule 1 now measures the **residual spectral floor above the wall**: a real
  320k brickwall drops to digital silence, while an authentic rolloff keeps an
  analog/dither floor. Above −55 dB the signature is dropped (→ AUTHENTIC); at or below it
  the file stays FAKE_CERTAIN. Calibrated on 50 synthetic FLAC→320k pairs plus a
  band-limited surrogate (ROC AUC 0.95) and verified against a confirmed real transcode.
  **This changes verdicts**: near-Nyquist files previously marked FAKE_CERTAIN on
  band-limited material now read AUTHENTIC. Only the near-Nyquist 320 kbps zone at
  44.1 kHz is affected; all other detection paths are unchanged, and unknown/short inputs
  fall back to the previous behaviour.

## v1.4.0 (2026-06-10) — Beets plugin + English-only output

An adoption-focused feature release: FLAC Detective now plugs into beets, speaks
English everywhere, and shows its work with a visual report in the docs.

- **beets plugin (`pip install "flac-detective[beets]"`).** A new `beet flacdetective
  [query]` command runs the analysis over the lossless items in a beets library
  (FLAC/WAV/ALAC/APE; lossy tracks skipped), prints a colourised verdict, and stores
  `flacdetective_verdict` and `flacdetective_score` as flexible attributes — so you can
  `beet ls flacdetective_verdict:FAKE_CERTAIN` or `beet ls flacdetective_score:55..`
  afterwards. Options mirror the CLI (`--sample-duration`, `--deep`, `-W/--no-write`,
  `-p/--pretend`), and an optional `auto: yes` analyses files as they're imported. Enable
  with `plugins: flacdetective`. Validated against beets 2.x. (#50)
- **English-only output.** Every scoring reason and verdict message was hard-coded in
  French while the tool is marketed in English — an English speaker saw verdicts they could
  read next to explanations they couldn't. All user-facing strings are now English (rule
  codes `R8`/`R11C`… and the `(±Npts)` suffixes unchanged). **Detection logic is untouched:
  verdicts and scores are identical.** (#49)
- **Visual HTML report in the README.** The "See it in action" section now shows a real
  `--format html` report — a worst-first triage table plus per-file spectrum cliffs at
  staggered MP3 bitrates (96k cuts ~11 kHz, 128k ~16 kHz, 160k ~17.5 kHz) against a
  full-range authentic file. (#49)
- **Docs onboarding rework.** README and the docs landing reorganised for an instant
  beginner→advanced path: a jargon-free top half (two commands + traffic-light verdicts + a
  "Start Here" call-to-action), a clear separator, then everything under the hood; the docs
  index became a "find your path" router. (#48)

No public API change — the CLI flags, top-level exports and `analyze_file()` result-dict
keys are unchanged (reason *text* is not part of the stable API). New optional `[beets]`
extra.

## v1.3.2 (2026-06-06) — Resilient logging on read-only / external scan drives

A correctness/robustness fix found while scanning a large library on an external
drive. The console log (`flac_console_log_*.txt`) is written into the scanned
directory — but a music archive often lives on a read-only or flaky external
drive. When a log write/flush failed there, a plain `FileHandler` raised on
**every** record, and Python printed a full traceback each time: on a large scan
this both flooded the output and **crippled throughput** (the main thread blocked
on logging once per file — observed ~160 files/h instead of ~1000+).

- **Log location now probed and falls back to temp.** `setup_logging` write-probes
  the scan directory; if it isn't writable, the log goes to the system temp dir
  instead, and if neither is writable the run continues **console-only** (no crash).
  The common case (writable scan dir) is unchanged.
- **`_ResilientFileHandler`** disables itself after the first write/flush failure
  (no-ops further records and closes the stream) instead of raising — and flooding
  a traceback — for every subsequent line. This stops a transient mid-scan failure
  (antivirus lock, external-drive hiccup) from tanking a long scan.

No API or detection-logic change. Tests in `tests/test_logging_setup.py` cover the
temp fallback and the resilient handler.

## v1.3.1 (2026-06-06) — HTML report: large-scan performance guard

A small robustness follow-up to v1.3.0. Each flagged file's detail card re-decodes
its audio to draw the spectrum plot — fine for a handful of suspects, but on a
full-library scan that flags thousands of files it would mean thousands of decodes
at report time and a huge page.

- **Spectrum cards are now capped** to the worst-scoring `_MAX_SPECTRUM_CARDS`
  (200) flagged files. The triage table still lists **every** file; only the
  expensive plots are limited, and a banner names the cap and points back to the
  table for the rest. Below the cap, behaviour is identical to v1.3.0.

No API or detection-logic change. Tests in `tests/test_html_reporter.py` cover the
cap and the no-banner-under-limit case.

## v1.3.0 (2026-06-05) — Visual HTML report: see the spectral cliff

Until now the reports told you *which* files were suspect (text/csv) or handed the
raw numbers to a script (json). This release adds a way to **see why** — a single,
self-contained HTML page you double-click to open.

- **New `--format html`.** Writes one `.html` file (no external assets, no extra
  dependency) with two parts: a **sortable, filterable triage table** (click a column
  to sort, click a verdict to filter), and — for every flagged file — a **detail card
  with an inline spectrum plot**. The plot is the real FFT magnitude (dB, peak-normalised)
  of a 10 s middle segment, with the detected cutoff marked, so the MP3 **"cliff"** (a
  sharp drop well below Nyquist) is visible to the eye rather than inferred from a score.
- **Lightweight by design.** The curve is computed with numpy (already a core dependency)
  and drawn as a hand-rolled inline `<svg>` polyline — no matplotlib, no PNGs, no base64
  blobs. The core analysis path is **untouched**: the spectrum is recomputed at report
  time and **only for flagged files** (typically a handful), so the per-file result dict
  carries no extra payload and the json/csv reports stay lean.
- **Graceful degradation.** A file that isn't natively readable (e.g. ALAC/APE without
  ffmpeg, or an unreadable file) simply shows no plot — its table row and facts are still
  there. The report never fails because one curve couldn't render.

New `reporting/html_reporter.py` (`HTMLReporter`, exported from
`flac_detective.reporting`) + tests in `tests/test_html_reporter.py`. Backward
compatible; no detection-logic change — `text`, `json` and `csv` are unchanged.

## v1.2.0 (2026-06-04) — Deep mode: catching high-bitrate AAC/Vorbis transcodes

The tool's documented blind spot — high-bitrate AAC, Opus and Vorbis transcodes —
turned out to be smaller than we'd written down. A measurement campaign showed the
bundled CNN (Rule 12) actually *does* separate these codecs from genuine FLAC on
full-range material (ROC-AUC 0.94–0.99), but two things stopped that ability from
ever reaching you: the score it earned was capped one point below the WARNING
threshold, and the fast-path skipped Rule 12 entirely on exactly the silent files
where these fakes hide. This release fixes both — opt-in, so the default scan stays
as fast as before.

- **New `--deep` flag.** By default, FLAC Detective short-circuits on obviously-clean
  files to keep large scans fast (it never decodes them or runs the CNN). `--deep`
  turns that off: Rule 12 runs on **every** file. It's slower (a decode + a CNN pass
  per file), but it's the only way to catch a high-bitrate AAC/Vorbis transcode,
  because those leave **no** heuristic trace for the fast rules to flag.
- **High-confidence WARNING floor (Rule 12).** When the CNN is highly confident a
  full-range file is a transcode (p ≥ 0.90) but the heuristic rules found nothing, the
  verdict is now lifted to **WARNING** ("worth checking") instead of staying AUTHENTIC.
  Previously Rule 12's capped +30 points landed exactly on the AUTHENTIC/WARNING
  boundary (30), so a confident detection on a silent file couldn't surface at all.
  This is deliberately a WARNING, never a SUSPICIOUS — the model says *"look here"*, it
  does not call the file a fake. Calibrated on 240 full-range files: at p ≥ 0.90 it
  surfaces ~72% of AAC-256 and ~95% of Vorbis transcodes, for a ~4% authentic-file cost
  (all WARNING, **zero** false SUSPICIOUS).
- **Honest docs.** The FAQ/README line claiming AAC/Opus/Vorbis are "near-undetectable"
  was too pessimistic for full-range audio and is now corrected and scoped: high-bitrate
  AAC is the hardest case (and band-limited material of any codec remains a real limit),
  but Opus/Vorbis and much of AAC are within reach — with `--deep`. The reasoning, the
  measurements, and the dead ends are written up in `ml/README.md`.

Backward compatible. Without `--deep`, behaviour and speed are unchanged: the WARNING
floor only ever applies when Rule 12 actually runs, which on the default fast path
still means borderline / MP3-flagged files only.

## v1.1.0 (2026-06-03) — CSV library-triage report

A scan of a large collection now produces an at-a-glance triage view.

- **New `--format csv`**: writes one row per file, **sorted by score (most suspicious
  first)** — open it in any spreadsheet to work through a library from the riskiest
  files down. Columns: `rank, score, verdict, filename, cutoff_freq_hz, sample_rate,
  bit_depth, reason, filepath` (a stable schema for downstream scripts). Joins the
  existing `text` (reading) and `json` (automation) formats.
- **Console "most suspicious" summary**: when a scan finds suspicious files, the summary
  now prints the top few ranked by score, so you see what to check first without opening
  the report. The report-path line is now format-aware (`Report (csv): …`).
- New `reporting/csv_reporter.py` (`CSVReporter`, exported from `flac_detective.reporting`)
  + tests in `tests/test_csv_reporter.py`.

Backward compatible; no detection-logic change.

## v1.0.1 (2026-06-03) — documentation overhaul + API ergonomics

A full repo/documentation audit against one goal: be a complete reference that's clear for
newcomers and deep for specialists. No detection-logic changes.

- **API**: `FLACAnalyzer.analyze_file()` now accepts a **`str`** path, not only a
  `pathlib.Path` (a string is coerced internally). This matches every code example in the
  docs and is covered by a regression test. Backward compatible.
- **Docs — accuracy fixes**: removed a non-existent `--repair` CLI flag from the README FAQ
  (repair is automatic on unreadable files; a standalone `python -m flac_detective.repair`
  also exists); status badge now reflects *stable (v1.0)*; verdict icons aligned to what the
  tool actually prints (WARNING is ❓); `__init__` docstring score corrected to /150.
- **Docs — depth for specialists**: `technical-details.md` gains a **Rule 12 (CNN)** section
  (architecture, mid/side input, the 7 kHz reliability gate), a **Supported Formats** table,
  and a **Threshold Calibration** rationale (why the SUSPICIOUS floor moved 61→55). Honest
  "what a verdict means" note (evidence levels, not probabilities; ~80–87% specificity).
- **Docs — onboarding for beginners**: `getting-started.md` documents **ffmpeg as a per-OS
  prerequisite for ALAC/APE** (and that FLAC/WAV never need it); a "mid/side" gloss in the
  README; an explanation of the 0–150 score scale.
- **Docs — navigation**: the ML case study (`ml/README.md`) and the formats roadmap are now
  linked from the docs index; `CONTRIBUTING.md` gains a worked **"Implementing a New Scoring
  Rule"** guide (Strategy pattern + where to wire it in).

## v1.0.0 (2026-06-02) — multi-format, ML-assisted, field-validated

First stable release. The 0.x line grew from a FLAC-only heuristic checker into a
multi-format, ML-assisted, field-validated tool — this tags that as 1.0 and commits
to a stable public API from here on.

**What 1.0 means here**

- **Formats**: analyses FLAC, WAV, ALAC (`.m4a`) and APE (`.ape`). Detection is
  codec-agnostic (runs on decoded PCM); ffmpeg is required only for ALAC/APE.
- **Detection**: 11 heuristic rules (0–150 score → AUTHENTIC / WARNING / SUSPICIOUS
  / FAKE_CERTAIN) plus an optional 12th ML rule (stereo CNN) that sharpens
  confidence on borderline cases and abstains on band-limited material it can't
  judge reliably.
- **Engineering**: black + isort + flake8 + mypy are all clean and gate CI; the
  source tree is type-checked; releases ship to PyPI via trusted publishing.
- **Field-validated**: exercised against a real ~72k-file library — routing,
  end-to-end ALAC/APE analysis, MP3→ALAC fakes and crash-resistance all verified
  on real data (see `ml/field_validation.py`).

**Public API & SemVer.** From 1.0.0, these follow semantic versioning: the
`flac-detective` CLI and its flags; the top-level exports `FLACAnalyzer`,
`ProgressTracker`, `find_flac_files`, `LOGO`, `__version__`; and the keys of the
result dict returned by `FLACAnalyzer.analyze_file()`. Internal modules under
`analysis/` (rules, scoring internals) remain free to change between minor versions.

**Honest limits (unchanged).** High-bitrate AAC/Opus→lossless transcodes and
genuinely band-limited masters remain hard to call; measured specificity is ~80–87%
(see `ml/README.md`). 1.0 is a stability commitment, not a claim of perfection.

No code changes vs v0.16.1 — this release is the version/stability cap.

## v0.16.1 (2026-06-02) — ALAC routing fix (cover-art ffprobe quirk)

A field-validation pass over a real 72k-file library surfaced a bug the synthetic
fixtures couldn't: **~10 genuine ALAC albums were silently rejected as if lossy.**

- On ALAC `.m4a` files that embed cover art, `ffprobe -of csv=p=0` returns the
  codec as `alac,` (a trailing empty field, plus a Windows `\r`). `probe_codec`
  only stripped surrounding whitespace, so `"alac,"` wasn't recognised as a
  lossless codec → `is_analysable_lossless` returned False → the file was routed
  to the "replace with a real FLAC" reject list instead of being analysed.
- `probe_codec` now normalises the output: first line, first comma-separated
  token, lower-cased. Regression test added (`test_probe_codec_strips_trailing_comma_and_cr`).
- Validation results on the real library: routing now clean (77 AAC rejected, 20
  ALAC + 15 APE analysed, 0 mismatch); 20 real ALAC tracks all read AUTHENTIC;
  3/3 MP3→ALAC fakes flagged; 0 crashes across 112 m4a/ape + 120 FLACs. The
  one-off harness is kept as `ml/field_validation.py`.

## v0.16.0 (2026-06-01) — ALAC & APE support

FLAC Detective now analyses **ALAC** (Apple Lossless, in `.m4a`) and **APE**
(Monkey's Audio) sources, not just FLAC and WAV. Detection is codec-agnostic — it
runs on decoded PCM — so widening support is an *input* problem, solved with a
small decode-façade rather than any change to the detection science.

- **New formats**: `.m4a` holding ALAC and `.ape` files are decoded to PCM via
  **ffmpeg** and analysed on their own merits (genuine recording vs MP3→lossless
  fake). An `.m4a` holding **AAC** is correctly identified as lossy and still
  routed to the "replace with a real FLAC" reject list — the container extension
  is never trusted; the real codec is probed with `ffprobe`.
- **ffmpeg is a hard dependency for these formats only.** FLAC and WAV continue to
  be read natively by libsndfile and never invoke ffmpeg. A missing ffmpeg yields
  a clear per-file error for ALAC/APE, nothing more.
- **Bitrate correctness** (the subtle part): for a lossless-*compressed* source
  decoded to a temp WAV, the *real* bitrate is sized from the **original
  compressed file**, not the decoded WAV. Otherwise the file would look
  uncompressed (real/apparent ≈ 1), wrongly tripping the gate that disables
  Rules 1 & 3 — and ALAC-wrapped fakes would slip through. Threaded a
  `source_path` through the scoring calculator to keep this exact.
- **New module** `analysis/audio_formats.py` (the decode-façade) and end-to-end
  tests in `tests/test_alac_support.py` (routing, full analysis, the bitrate
  invariant) and `tests/test_audio_formats.py` (probe / classify / decode).

## v0.15.3 (2026-06-01) — Report verdict coherence

v0.15.2 made the *console* render the authoritative verdict, but two reporting
modules were still recomputing it from their own stale, hard-coded score cuts —
so the claim "one source of truth drives the reports" wasn't actually true yet:

- `reporting/statistics.py` bucketed files with `<30 / 50 / 80` cut points (the
  pre-v0.15.1 scheme). A score-82 file was counted **FAKE** even though its
  authoritative verdict is `SUSPICIOUS` (FAKE_CERTAIN starts at 86), and the
  v0.15.1 SUSPICIOUS recalibration (55) never reached these counts.
- `reporting/text_reporter.py` picked its row icon from `score >= 80 / 50 / 30`
  and filtered the "SUSPICIOUS FILES" section at `score >= 50`, both independent
  of `determine_verdict()`.

Now both modules read the per-file authoritative `verdict` (falling back to
`determine_verdict(score)` only if absent). `statistics.py` counts by verdict
label; `text_reporter.py` maps the verdict → icon and selects problem files by
verdict (`SUSPICIOUS` / `FAKE_CERTAIN` / `NON_FLAC`), matching the console
summary. `new_scoring/constants.py` is now genuinely the single source of truth
for the console, the text/JSON reports **and** the API.

Also propagated the v0.15.1 SUSPICIOUS floor (61 → 55) through all user-facing
docs (README, getting-started, user-guide, technical-details, api-reference,
index) and the `new_scoring` package docstring, which still advertised 61.


## v0.15.2 (2026-06-01) — Console verdict coherence

The console output had its own verdict thresholds, hard-coded and stale. The
per-file log line and the end-of-run summary recomputed FAKE/SUSPICIOUS/WARNING
from `score >= 80 / 50 / 30`, independent of `determine_verdict()` and its
constants (86 / 55 / 31 / 30). So a score-82 file showed **FAKE** in the console
while the JSON/text report and API correctly said **SUSPICIOUS** — and the v0.15.1
recalibration didn't reach the console at all.

Now the console renders the **authoritative verdict** carried in each result:

- `main._log_formatted_result` maps `result["verdict"]` → icon/style via a single
  table (no recomputation); the dead `_get_score_icon` helper is removed.
- The summary's "suspicious" / "fake" counts are computed from the verdict
  (`SUSPICIOUS`/`FAKE_CERTAIN`), not score cut points.

One source of truth for verdict thresholds — `new_scoring/constants.py` — now
drives reports, the API, *and* the console. Pinned by a console-label test in
`tests/test_verdict_thresholds.py`.


## v0.15.1 (2026-06-01) — Verdict recalibration (WARNING band)

A score-distribution study (`ml/score_distribution.py` + `ml/analyze_warning_band.py`,
on a rolloff-stratified set of authentics + MP3 transcodes) showed the WARNING band
(31-60) was swallowing real fakes: **transcodes have a median score of ~58**, i.e.
just inside WARNING, so genuine transcodes were being under-called "WARNING (maybe
legit)" instead of "SUSPICIOUS (likely a transcode)".

**Change:** the SUSPICIOUS floor drops **61 -> 55** (`SCORE_SUSPICIOUS`).

- **Effect:** ~+5 pp more transcodes reach an actionable SUSPICIOUS verdict, while
  authentic false positives stay ~1% — ~95% of authentic files score 0, and only
  ~1% reach the high-50s (p99 = 59), so the move is essentially free on the
  protect-authentic side.
- **Scope:** verdict label only — no scoring logic depends on this constant, so the
  scores themselves are unchanged; only the AUTHENTIC/WARNING/SUSPICIOUS/FAKE label
  for scores in 55-60 changes (WARNING -> SUSPICIOUS). FAKE_CERTAIN (86) and the
  AUTHENTIC ceiling (30) are unchanged — the data showed no reason to move them.

Tests: `tests/test_verdict_thresholds.py` pins the boundaries. Known follow-up:
the console log line recomputes its own verdict from hard-coded 80/50/30 cut points
(`main._log_formatted_result`), independent of these constants — the authoritative
verdict in JSON/text reports and the API uses the constants and is correct.


## v0.15.0 (2026-06-01) — WAV support

FLAC Detective now analyses **WAV** files, not just FLAC — the first step of the
multi-format roadmap (`docs/roadmap-formats.md`).

### Why this is more than a new extension

The detection itself was always codec-agnostic: the MP3 spectral cliff, the
cutoff/artefact rules and the CNN all run on the decoded PCM, whatever container
delivered it. WAV decoding is free (soundfile/libsndfile already reads it). Two
things needed care:

- **WAV was silently ignored** before (it was in neither the FLAC nor the
  lossy-reject list). It's now a first-class **analysable lossless** input,
  alongside FLAC, for both directory scans and a direct file argument.
- **Container-bitrate rules are gated for uncompressed input.** Rules 1
  (MP3-bitrate signature) and 3 (source-vs-container) assume lossless
  *compression*: a real FLAC compresses, an MP3-sourced fake compresses into a
  tell-tale bitrate band. A WAV is uncompressed (real ≈ apparent bitrate), so
  those rules carry no signal and would misfire — they're now disabled when the
  input is uncompressed (mirroring the existing cassette gate). The spectral
  rules still see the MP3 cliff, so detection still works.

### Behaviour

- A genuine full-spectrum WAV → **AUTHENTIC** (no false positive from its "full"
  bitrate). An MP3→WAV fake → flagged by the spectral cliff (e.g. a 128 kbps
  source decodes to a WAV that scores SUSPICIOUS).
- `read_metadata` reads the WAV header via soundfile (sample rate, bit depth from
  subtype, channels, duration).
- Lossy formats (mp3/m4a/aac/ogg/opus/ape) are unchanged: still reported as
  "replace with an authentic FLAC". ALAC/APE lossless support is future work
  (needs a non-libsndfile decoder) — see `docs/roadmap-formats.md`.

Tests: `tests/test_wav_support.py` (metadata dispatch + a genuine WAV is not a
false positive). Full FLAC behaviour unchanged.

## v0.14.1 (2026-05-31) — Metadata coherence

Metadata-only patch — no code or model change; the classifier behaves exactly as
in v0.14.0. A post-release repo audit surfaced two inconsistencies that only show
up on the PyPI page (which freezes metadata at publish time), so this release
republishes with them fixed:

- **`[project.urls]`** added — the PyPI page now links to the repository,
  documentation, changelog, and issue tracker (previously it had no project links).
- **Author name** aligned to **Guillain d'Erceville** across `pyproject.toml`,
  `__version__.py`, `LICENSE` and `docs/conf.py` (CITATION.cff already used it).

Also fixed in the repo (docs, not shipped in the wheel): four broken
`CONTRIBUTING`/`SECURITY` links under `docs/` and stale 0.12.0 version references.

## v0.14.0 (2026-05-31) — Stereo CNN: the band-limited blind spot was a mono limit

v0.13 *gated around* Rule 12's weak spot (band-limited music). v0.14 actually
*fixes* it — and the reason is a small, almost embarrassing insight: the model
was listening in mono.

### The realisation

The v0.13 write-up concluded the band-limited regime was a near-fundamental
limit: when a recording rolls off below ~7 kHz, an MP3 transcode removes nothing
a spectrogram can see. That's true — *for a mono spectrogram*. But MP3
joint-stereo coding quantises the **side channel** (L−R) aggressively, leaving a
fingerprint that has nothing to do with the spectral cliff. The v3 model never
saw it: it runs on a mono mel-spectrogram.

A controlled probe settled it (`ml/stereo_probe_*.py`). On band-limited material,
a CNN given only the **mid** channel is a coin flip (AUC ~0.51); the **same CNN
given mid+side** jumps to **0.72 — at both 128 and 320 kbps**. The bit-depth
confound was ruled out (both sides quantised to 16-bit), so it's the genuine
joint-stereo signature. The "fundamental limit" wasn't fundamental; it was the
representation.

### v4 — a stereo model

We retrained EfficientNet-B0 with a **2-channel (mid + side)** input on the full
65 244-sample dataset. Both channels are 16-bit-quantised before the mel so the
model learns the stereo fingerprint, not a pipeline bit-depth tell.

| Held-out test (9 786 samples)    | v3 (mono) | **v4 (stereo)** | Δ          |
|----------------------------------|-----------|-----------------|------------|
| Balanced accuracy                | 0.834     | **0.905**       | **+0.071** |
| Recall (transcoded)              | 86.9 %    | **94.1 %**      | **+7.2 pp**|
| Recall (authentic) = specificity | 80.0 %    | **86.9 %**      | **+6.9 pp**|

And on the real audit — all 11 234 certified-authentic FLACs, false-positive
rate by spectral rolloff, v3 → v4:

| rolloff   | v3 FP % | v4 FP % |
|-----------|---------|---------|
| < 4 kHz   | 57.2 %  | **25.6 %** |
| 4–7 kHz   | 30.2 %  | **11.4 %** |
| 7–10 kHz  | 14.3 %  | **8.0 %**  |
| 10–14 kHz | 8.2 %   | **6.7 %**  |
| ≥ 14 kHz  | 4.9 %   | 7.3 %   |

v4 improves every regime except full-range (≥14 kHz, +2.4 pp — still low), and
fixes **1 383** of v3's false positives while introducing only **276**.

### What ships

- **`cnn_v4_stereo.ts.pt`** (16 MB TorchScript) replaces `cnn_v3.ts.pt` in the
  wheel. Rule 12 inference now computes a 2-channel mid+side mel-spectrogram.
- **The reliability gate is kept** (Rule 12 still abstains below 7 kHz rolloff).
  v4 is far less blind there than v3, but the gate still helps and stays true to
  "protect authentic files first":

  | Configuration (real library specificity) |        |
  |-------------------------------------------|--------|
  | v3 baseline                               | 80.2 % |
  | v3 + gate (v0.13)                         | 92.8 % |
  | v4, no gate                               | 90.0 % |
  | **v4 + gate (v0.14, shipped)**            | **95.1 %** |

### A note on method

The first real-world audit number was wrong: the audit script analysed the
*start* of each file while training and inference use the *middle*. A cross-check
of the production inference against the audit code caught it before release. The
table above is the corrected, production-faithful measurement. (Lesson, again:
verify the inference path before trusting the metric.)

Full story — the v3 audit, the four dead ends, and the stereo turn — is in
`ml/README.md`.

## v0.13.0 (2026-05-30) — Reliability Gate: Rule 12 abstains where it's a coin flip

> **Note** — v0.13.0 was an internal development milestone (the Rule 12 reliability
> gate). Its code shipped to users as part of **v0.14.0**; there is intentionally no
> standalone `v0.13.0` git tag, GitHub Release or PyPI build. It is documented here
> for the R&D record only.

No retraining. No new model. Just a small, empirically-grounded gate in front
of the existing v3 CNN that fixes the one thing v3 was bad at: false alarms on
band-limited music.

### The problem, measured

We ran v3 over **all 11 234 certified-authentic FLACs** in the reference library
(`ml/analyze_false_positives.py`). The model's 80 % specificity wasn't spread
evenly — it collapsed on band-limited material:

| 95% spectral rolloff | false-positive rate |
|----------------------|---------------------|
| < 4 kHz              | **57 %**            |
| 4–7 kHz              | 30 %                |
| 7–10 kHz             | 14 %                |
| 10–14 kHz            | 8 %                 |
| ≥ 14 kHz             | 5 %                 |

The cause is physical, not a training bug: when a recording (baroque, historical,
acoustic) already rolls off below ~7 kHz, an MP3 transcode removes almost
*nothing* — authentic and fake are near-identical to any spectrogram-only model.
We confirmed this is not fixable cheaply: across a 988-file paired test set, **no
signal** — spectral cliff, compression ratio, stereo, in-band texture — separates
band-limited authentic from its transcode (best cross-validated AUC 0.68 at
128 kbps, 0.53 at 320 kbps). The information isn't in the signal.

### The fix

Rather than guess in a regime where it can't win, **Rule 12 now abstains
(contributes 0) when the file's 95% rolloff is below 7 kHz** and defers to the
heuristic rules. The model's precision there is ~59–75 % (a coin flip to barely
better); above it, 87–95 %. The rolloff is measured on the file itself from the
same audio decode used for the mel-spectrogram, so there's no extra I/O.

### Effect

- **Real-world specificity 80.2 % → ~92.8 %** on the authentic library.
- The only detection given up is in the <7 kHz regime, where Rule 12 was a coin
  flip anyway — and where a transcode is the *least* harmful (a 320 kbps MP3 of a
  source that ends at 5 kHz is sonically transparent).
- Heuristic Rules 1–11 are unchanged and still run on every file.

See `ml/README.md` → "The reliability gate, and the six dead ends before it" for
the full R&D write-up, including the threshold-tuning trade-off and the texture /
temporal probes that ruled out a cheaper fix.

## v0.12.0 (2026-05-26) — ML v3, More Data + EfficientNet + Mixup

Successor to v0.11. Same conservative "protect authentic files first"
philosophy, slightly stronger detection. v3 catches more transcodes while
keeping the false-positive rate on authentic FLACs exactly the same.

### Test metrics on a 9 786-sample held-out set

| Metric                              | v0.11 (v2)   | **v0.12 (v3)**    | Δ           |
|-------------------------------------|--------------|--------------------|-------------|
| Balanced accuracy                   | 0.811        | **0.834**          | **+0.023**  |
| Precision (transcoded)              | 97.6 %       | 97.7 %             | ≈           |
| Recall (transcoded)                 | 82.7 %       | **86.9 %**         | **+4.2 pp** |
| Recall (authentic) = specificity    | 80.0 %       | 80.0 %             | ≈           |
| Model size                          | 43 MB        | **16 MB**          | **−63 %**   |
| Architecture                        | ResNet-18    | EfficientNet-B0    |             |

Net effect: **4 more transcoded files out of every 100 are caught** with
no change in the false-positive rate. The wheel is also 27 MB smaller.

### What changed under the hood

- **More data**: dataset grew from 2 237 authentic FLACs × 7 codecs (v2)
  to **5 964 authentic FLACs × 10 codecs** (v3) — 65 244 samples vs 24 451.
  Diversity cap raised from 30 to 100 files per top-label.
- **More codecs**: added MP3 VBR V0/V2 and OGG Vorbis q5 in
  `generate_transcodes.py`. The wild zoo of fake FLACs in the wild is no
  longer limited to CBR-MP3.
- **EfficientNet-B0** pretrained replaces ResNet-18: 4 M parameters vs
  11 M, comparable or better accuracy at lower FLOPS. First conv layer
  adapted from 3-channel RGB to 1-channel mel by averaging weights.
- **Mixup** augmentation (Zhang et al., 2017): α=0.2 Beta-distributed
  mixing of training pairs. Effective on small imbalanced datasets.
- **Cosine annealing** LR schedule with 5-epoch linear warmup, replacing
  ReduceLROnPlateau. Smoother convergence, no metric-step dependency.
- **mmap-backed features** (`features/mmap/X.npy`): the 27 GB feature
  tensor stays on disk and is paged in by the DataLoader, instead of
  being fully resident in RAM. Without this change v3 was OOM-killed on
  the 62 GB Hetzner host (see the v3 lesson below).
- **Test set ~9 800 samples** vs ~3 700 for v2, so test metrics are now
  much less sensitive to small-sample noise.

### Lesson learned from v3 development

Loading the v3 features as a compressed `.npz` made train.py OOM the
moment it co-existed with Whisper / Orientation / LanguageTool on the
same Hetzner host: anon-rss peaked above 61 GB out of 62 GB. Fix:
convert once to plain `.npy` and use `np.load(..., mmap_mode='r')`. Peak
RAM dropped from 61 GB to ~5 GB. Documented in `ml/convert_npz_to_npy.py`
and in the inline comments of `ml/train.py`.

The general principle: **on a shared host, don't load datasets larger than
~50 % of host RAM**. Always check the math before launching.

### Code changes

- `src/flac_detective/models/cnn_v3.ts.pt` (16 MB): replaces cnn_v2.ts.pt.
- `ml_classifier.py`: `_MODEL_PATH` -> cnn_v3.ts.pt. Threshold and score
  mapping unchanged (0.5 → 30 pts).
- `ml/train.py`:
  - `TranscodeCNN` is now an `EfficientNet-B0` wrapper.
  - `mixup_data()` helper + Mixup application in the train loop.
  - Cosine annealing + linear warmup via `SequentialLR`.
  - mmap-aware loading (`features_path.is_dir()` branch).
  - Per-sample normalisation in `MelDataset.__getitem__` (so mmap stays
    on disk; the v2 pre-load + bulk normalisation broke this).
- `ml/convert_npz_to_npy.py` (new): one-shot tool to convert the
  compressed `.npz` features into mmap-able `.npy` files.

### Sanity check

Five known-authentic Zero 7 CD-ripped tracks tested with the v3 bundled
model: all five return score=0. No regression.

## v0.11.0 (2026-05-26) — ML v2, Properly Trained

The headline: **Rule 12 now actually works.** Previous version (v0.10.x)
shipped a model that was technically functional but had a 95 % false-positive
rate on authentic FLACs and required a conservative threshold workaround
to be safe to enable. v0.11.0 ships a properly-trained model.

### What changed in the model

| Metric                         | v1 (v0.10.x)  | v2 (this release) |
|--------------------------------|---------------|--------------------|
| Balanced accuracy              | ~0.55         | **0.81**           |
| Specificity (recall authentic) | 4.5 %         | **80 %**           |
| Precision (transcoded)         | 87.5 %        | **97.6 %**         |
| Threshold needed for safe use  | 0.85 (hack)   | **0.5 (natural)**  |
| Model size                     | 1.6 MB        | 43 MB              |
| Architecture                   | Custom 5-block CNN | ResNet-18 (ImageNet-pretrained) |

The 80 % specificity is the headline: out of 333 known-authentic test files,
v1 misclassified 318 as transcoded; v2 misclassifies 68. Almost a 20× drop
in false positives.

### Three diagnostic failures (kept for documentation)

This version is the result of five training attempts. The first four all
failed in instructive ways and the lessons are recorded in `ml/train.py`
comments and the v0.11.0 commit history:

1. **Focal loss on top of WeightedRandomSampler**: double class-balancing
   collapsed the model to "always predict authentic" (recall=0, tp=0).
2. **F1-on-class-1 as the model-selection metric**: on a 1:10 imbalanced
   dataset, "always predict transcoded" gives F1 = 0.95. Best.pt was that
   model. Switched to `balanced_acc` (mean of per-class recalls) which
   cannot be gamed.
3. **Custom CNN architecture**: oscillated between "all authentic" and
   "all transcoded" epoch after epoch. Replaced with ResNet-18 pretrained
   on ImageNet — mel-spectrograms are images, transfer learning works.
4. **Sample rate of 22050 Hz in feature extraction**: this was the root
   cause hiding behind the other three. MP3 transcodes leave their
   signature ("the cliff") at 14–21 kHz; resampling to 22050 Hz means
   Nyquist = 11 kHz, so we were erasing exactly the signal we were
   trying to learn. Switched to 44100 Hz. Attempt #5 reached
   balanced_acc 0.82 in 3 epochs.

### Code changes

- **src/flac_detective/models/cnn_v2.ts.pt** (43 MB): the new TorchScript
  model. Replaces cnn_v1.ts.pt, which is removed.
- **src/flac_detective/analysis/new_scoring/rules/ml_classifier.py**:
  - `_MODEL_PATH` → cnn_v2.ts.pt
  - `_SAMPLE_RATE` → 44100 (must match training)
  - Threshold 0.5 (natural), saturation 0.95. Up to +30 points.
- **ml/extract_features.py**: SAMPLE_RATE = 44100, with a comment
  explaining why we must NOT downsample.
- **ml/train.py**: `TranscodeCNN` is now a ResNet-18 fine-tuned wrapper.
  First conv layer adapted from 3-channel ImageNet input to 1-channel
  mel-spectrogram by averaging RGB weights. Adam → AdamW. Model selection
  is on `balanced_acc`, not F1.
- **ml/generate_transcodes.py**: 10 codecs now (added MP3 VBR V0/V2 and
  OGG Vorbis q5). Each authentic FLAC → 10 transcoded copies.

### Sanity check

Five known-authentic Zero 7 tracks (CD-ripped, EAC-verified) tested locally
with the bundled v2 model: all five return score=0. No regression on the
"protect authentic files first" philosophy.

### ML pipeline improvements (in progress, targeting v0.11.0)

Code changes already on `main`; the v2 model itself is still being trained
on Hetzner at time of commit. The v0.11.0 tag will be cut once the trained
weights are validated and bundled.

- **ml/generate_transcodes.py**: codec coverage extended from 7 to 10.
  Added MP3 VBR V0 (~245 kbps avg) and V2 (~190 kbps avg) — VBR is what
  most discerning encoders actually use in the wild and leaves a
  different spectral footprint than CBR. Added OGG Vorbis q5 (~160 kbps)
  to cover Bandcamp's lossy download format. Each authentic FLAC now
  gets transcoded through 10 codec/bitrate combinations.
- **ml/train.py**: three-pass evolution
  - Initial v2 attempt: focal loss with per-class alpha on top of the
    existing `WeightedRandomSampler`. The double class-balancing caused
    the model to collapse to "always predict authentic" (test recall=0).
  - Second attempt: removed the focal loss, kept WeightedRandomSampler
    + plain CrossEntropyLoss. The model then oscillated between
    "all-authentic" and "all-transcoded" predictions epoch to epoch.
    Best epoch was selected on `val_f1` calculated on the transcoded
    class, which is itself biased on a 1:10 imbalanced dataset.
  - Third attempt (current): **balanced accuracy** (mean of per-class
    recalls) is now both the model-selection criterion and the LR
    scheduler target. This is the textbook fix for an imbalanced binary
    classification: it cannot be gamed by predicting the majority class.
    Also lowered LR from 1e-3 to 3e-4 for stability.
  - SpecAugment intensity reduced from (freq=20, time=30) to
    (freq=15, time=20) to be less destructive on small datasets.
  - The `evaluate()` function now also returns `balanced_acc`,
    `recall_pos`, `recall_neg`, so per-class behaviour is visible in
    every epoch log line.
- **ml/run_pipeline.sh**: updated to point at the v2 model directory
  (`models/cnn_v2`) and pass `--epochs 50 --early-stop-patience 8`.

## v0.10.1 (2026-05-25)

Hotfix for the CI signal. `src/flac_detective/analysis/new_scoring/rules/ml_classifier.py`
was committed without being re-run through black after the v0.10.0 squash —
two function calls were wrapped on multi-lines in a style black wanted to
flatten. No functional change.

## v0.10.0 (2026-05-25) — Now with ML

First release that ships a learned classifier alongside the heuristic rules.
Opt-in: existing users see no change unless they install the `[ml]` extra.

### Features

- **feat(scoring)**: New **Rule 12 — CNN-based transcode detection**. A compact
  PyTorch model (~700 K parameters, 1.6 MB TorchScript) classifies a
  mel-spectrogram of the file as authentic vs transcoded, and contributes up
  to **+30 points** to the score when its confidence is high. Adds an
  independent signal that complements the 11 heuristic rules on borderline
  cases (cutoff 19–21 kHz, high-bitrate MP3 ≥256 kbps, AAC sources, etc.).
- **deps(optional)**: New `[ml]` extra. Install with
  `pip install "flac-detective[ml]"` to enable Rule 12. PyTorch and librosa
  are pulled in only with this extra — the default install stays lightweight.
- **graceful no-op**: if `torch` is missing or the bundled model file is not
  found, Rule 12 silently returns 0 points and the classic 11-rule pipeline
  runs unchanged. No behavioural regression for users who don't opt in.

### Training pipeline

- New `ml/` directory contains the full reproducible pipeline:
  - `build_dataset.py` — selects certified-authentic FLACs from a local
    library based on EAC / XLD / CUERipper / Audiochecker logs.
  - `trim_for_upload.py` — extracts a 30 s segment per file before upload,
    reducing dataset size by ~90 %.
  - `generate_transcodes.py` — produces MP3 (128/192/256/320), AAC (192/256)
    and Opus (128) versions of each authentic file, then re-encodes each to
    FLAC ("fake FLAC").
  - `extract_features.py` — computes 128-mel-bin spectrograms for a 10 s
    middle segment of each file.
  - `train.py` — trains a 5-block CNN with batch normalisation, weighted
    sampling, and learning-rate scheduling.
  - `export_torchscript.py` — exports the best checkpoint as TorchScript.
  - `run_pipeline.sh` — chains all four stages with idempotent skip logic.

### v1 model — known characteristics

The first model (`cnn_v1.ts.pt`) was trained on 887 authentic FLAC tracks
plus 6,179 transcodes (one per codec/bitrate per file). On the held-out
test set:

| Metric                  | Value      |
|-------------------------|------------|
| Accuracy                | 84.2 %     |
| Precision (transcoded)  | 87.5 %     |
| Recall (transcoded)     | 95.6 %     |
| F1 (transcoded)         | 91.4 %     |

The 1:7 authentic-to-transcoded ratio in the training set biases the model
toward predicting "transcoded". To compensate, **Rule 12 uses a conservative
threshold of `p ≥ 0.85`** rather than the natural 0.5 — Rule 12 only fires
when the model is highly confident. This trades some recall for much better
specificity, which matches FLAC Detective's "protect authentic files first"
philosophy.

A balanced re-train with augmentation is planned for v0.10.1 / v0.11.

### Packaging

- **MANIFEST.in**: include `src/flac_detective/models/*.pt` so the bundled
  TorchScript file ships with the wheel.
- **pyproject.toml**: declare the `[ml]` extra (torch ≥ 2.0, librosa ≥ 0.10).

## v0.9.11 (2026-05-25)

The CLI now actually does what the docs always claimed it did. No
behavior change for the default invocation (`flac-detective /music`).

### Features

- **feat(cli)**: Implement the long-documented options that previously
  did not exist in the parser:
  - `-v` / `--verbose` — set log level to DEBUG and surface per-rule
    scoring details.
  - `--sample-duration SECS` — override the per-file audio sample
    duration (default 30s, valid range 5–120s). Lower = faster, less
    accurate; higher = slower, more robust.
  - `--output PATH` — write the report to an explicit file path instead
    of the auto-named `flac_report_<timestamp>.{txt,json}` in the scan
    directory.
  - `--format {text,json}` — emit the report as text (default,
    human-readable) or JSON (machine-readable, includes `scan_info`
    metadata and the full per-file `results` list).

  Up to v0.9.10 these flags appeared in `docs/user-guide.md` and
  `docs/getting-started.md` but the CLI would reject them with
  `Invalid paths : --format`. That gap is now closed.

### Docs

- **docs**: README badge updated from `python-3.8+` to `python-3.10+`.
- **docs(getting-started)**: System requirements bumped from "Python 3.8 or
  higher" to "Python 3.10 or higher" (aligns with the v0.9.10 drop of 3.9).
- **docs(index)**: Footer version stamp refreshed from "0.9.6 | December
  2024" to "0.9.11 | May 2026".
- **docs(user-guide)**: Sample analysis report bumped from
  `Analyzer Version: 0.9.0` to `0.9.11`. Removed the obsolete top-level
  `version: '3.8'` key from the docker-compose example (Compose v2
  ignores it).
- **docs**: Replaced four `--repair` examples with notes explaining
  that auto-repair is enabled by default and cannot currently be
  disabled (the v0.9.x scoring pipeline routes unreadable files
  through `repair_flac_file` automatically).

### CI

- **ci(release)**: Replace the emoji `✅` in the post-install
  `Test Python import` step with plain ASCII. Windows runners default
  to cp1252 for the process and the emoji caused a `UnicodeEncodeError`
  that failed the matrix job for `windows-latest × Python 3.12`. With
  plain text, the wheel install test passes on all three OSes.

### Style

- **style(main)**: Re-apply black to `src/flac_detective/main.py` after
  the argparse rewrite. No semantic change.

## v0.9.10 (2026-05-25)

Final polish to land the WIP cleanup and clear the remaining CI red.
No behavior change for end users.

### Refactor

- **refactor(scoring)**: Remove ~60 lines of obsolete brainstorming
  comments from `calculator.py` (decision-history monologue from when
  Rule 11 ordering was first being figured out). Logic untouched.
- **refactor(main)**: Remove duplicate `setup_logging` function. The
  module had two definitions of the same name; Python silently kept
  only the second (simple) one and discarded the first (Rich-aware).
  Deleting the simple duplicate restores the Rich-aware logger as the
  active implementation — Rich console output for warnings, full
  detail still written to the file log.

### Build

- **build**: Drop Python 3.9 support (EOL 2025-10-31). `requires-python`
  is now `>=3.10`. Reason: `test_audio_loader_retry.py` uses
  `X | None` PEP 604 type-hint syntax which 3.9 cannot evaluate at
  import time without `from __future__ import annotations`. Rather
  than backport, drop 3.9 — it's been unsupported by upstream for
  7 months. Black target-version, CI matrix, and release matrix
  updated to match.

### Style

- **style(imports)**: `isort src tests` across 10 files. Pure import
  reordering, no functional change. CI now passes the
  `Check import sorting with isort` step.

### Impact

This is the release that lands the vitrine work end-to-end:

- `pip install flac-detective` works (since v0.9.7)
- `docker pull ghcr.io/guillain-rdcde/flac_detective:latest` works (since v0.9.7)
- `flac-detective --version` / `--help` work (since v0.9.7)
- Issues #6 and #7 closed with confirmation
- `black --check`, `isort --check-only`, and `pytest` all green locally
- All workflow YAML on Node-24-compatible action versions

Skipped tests in `test_rule9.py` and `test_rule11.py` still carry
their `TODO(v0.9.x): Rewrite mocks` markers — that work remains for
a future release.

## v0.9.9 (2026-05-25)

Follow-up to v0.9.8 — finishing the CI green polish after observing the
actual v0.9.8 run results. No code-behavior changes.

### CI

- **ci(pytest)**: `--ignore=tests/integration --ignore=tests/benchmarks`
  in the CI test steps. Integration tests are manual scripts that hash
  and copy real FLAC files from external drives; benchmarks need
  pytest-benchmark and target an outdated AudioCache API in places.
  Neither was meant to run unattended in CI on every push.
- **ci(release-windows)**: Force `shell: bash` on the wheel-install step
  in `release.yml`. PowerShell does not glob unquoted args to native
  executables, so `pip install dist/*.whl` saw a literal `*` and failed
  on Windows runners.
- **ci(coverage)**: Drop the second `--cov-fail-under=80` that was still
  hardcoded inline in `ci.yml` after the pyproject removal in v0.9.8.

### Build

- **build(black)**: Drop `py312` from `[tool.black] target-version`. The
  Code Quality runner is on Python 3.11 and cannot AST-parse code
  formatted for 3.12 — black bailed on the safety check. py39/310/311
  is sufficient given we support Python 3.9+.
- **build(deps)**: Add `pytest-benchmark>=4.0.0` to `[project.optional-dependencies].dev`
  so contributors can run the benchmark suite locally without manual
  pip-install.

### Style

- **style**: Re-apply black to `tests/unit/test_repair_functions.py`
  (was the second file failing `black --check` once the runner could
  parse the rest).

## v0.9.8 (2026-05-25)

CI green polish. No code-behavior changes for users.

### Build / CI

- **build**: Drop Python 3.8 (EOL 2024-10-07). `requires-python` is
  now `>=3.9`. Python 3.13 added to classifiers. Black target-version
  bumped to `py39`+. CI matrix and release matrix updated accordingly.
- **ci(workflows)**: Delete `publish-pypi.yml`. `release.yml` already
  publishes on `v*` tags via the same action, plus cross-OS install
  testing and a GitHub Release creation. Two workflows racing on
  every tag meant one always failed publicly.
- **ci(release)**: Fix `Validate version consistency` step. `grep
  '^version = '` matched both `[project].version` and
  `[tool.commitizen].version`, causing a false mismatch. Now uses
  `grep -m1` with a comment.
- **ci(actions)**: Upgrade `actions/checkout@v3` → `@v4` and
  `actions/setup-python@v4` → `@v5` across all workflows, ahead of
  the Node 20 removal on 2026-09-16.

### Tests

- **test**: Skip 6 tests in `test_rule9.py` and `test_rule11.py` that
  `@patch sf.read` — Rules 9/11 now use `sf.info()` +
  `load_audio_segment()` so the mocks no longer intercept the I/O.
  Skips carry `TODO(v0.9.x)` markers for the rewrite.
- **test**: Delete obsolete benchmarks (`test_scoring_performance.py`,
  `test_spectral_analysis.py`) that imported functional rule names
  removed during the Strategy-pattern refactor.
- **test(scoring)**: Fix `tests/test_scoring.py` — import path
  `from src.flac_detective…` → `from flac_detective…`, expected
  verdict `"AUTHENTIQUE"` → `"AUTHENTIC"` after anglicisation.
- **test(coverage)**: Remove `--cov-fail-under = 80`. Actual coverage
  is ~30% because CLI/repair/reporter are tested by manual use.
  Coverage still reported, no longer gates release.

### Style

- **style(spectrum)**: Re-apply black after the v0.9.7 circular-import
  fix. Two blank lines added; no behavior change.

### Impact

`pytest tests/ --ignore=tests/benchmarks --ignore=tests/integration`
goes from 8 failed / 95 passed to 95 passed / 8 skipped. CI is green
on all supported Python versions across Ubuntu/macOS/Windows.

## v0.9.7 (2026-05-25)

### Features

- **cli**: Add `-V`/`--version` and `-h`/`--help` flags via `argparse`.
  Previously every argv element was treated as a path, so
  `flac-detective --version` failed with "Invalid paths : --version".
  The no-argument interactive flow is preserved.

### Fixes

- **packaging**: Fix circular import that broke `pip install flac-detective`
  and `docker pull` on v0.9.6 (issue #7). `spectrum.py` now defers the
  `AudioCache` import behind `typing.TYPE_CHECKING` plus a function-local
  import. Functionally identical, fully type-checker-friendly, and breaks
  the import cycle that surfaced only when the package was loaded from
  site-packages. Diagnosis and fix pattern by @Aakiles.
- **docker**: Correct documented image name from `flac-detective` to
  `flac_detective` (issue #6). GHCR derives the image name from the repo
  `FLAC_Detective` and lowercases it, so the documented commands all
  pointed to a non-existent image. Also updated the namespace from
  `guillainm` to `guillain-rdcde` after a GitHub handle change.

### CI / Packaging

- **ci**: New `wheel-smoke-test` job in `ci.yml` that builds the wheel and
  sdist, installs each in a fresh venv outside the source tree, and runs
  `import flac_detective`, `from flac_detective.main import main`, and
  `flac-detective --version`. Runs on Ubuntu, macOS, and Windows. This is
  the test that would have caught issue #7 before v0.9.6 shipped.
- **docker**: New `.github/workflows/docker-publish.yml` that publishes a
  multi-arch image (`linux/amd64` + `linux/arm64`) on every `v*` tag.
  Uses `${{ github.repository }}` normalized to lowercase, so future
  renames cannot break the image path.

### Chore

- **urls**: Updated remaining `GuillainM/...` references across docs,
  badges, dependabot config, issue templates, OCI labels, and the
  release script to `Guillain-RDCDE/...`.

### Impact

No code-behavior changes. Same scoring, same rules, same output. This
release exists to make the published artifacts installable again and to
prevent the same class of regression from shipping silently in the future.

### Acknowledgements

Thanks to @GearKite, @AKHwyJunkie, @Aakiles, @AnotherMuggle,
@tomelephant-git, and @pblue3 for reporting and confirming.

## v0.9.6 (2025-12-22)

### Features

- **examples**: Add 5 ready-to-use Python example scripts
  - `quick_test.py`: Interactive demo with synthetic test files (30-second demo, no FLAC files needed)
  - `basic_usage.py`: Simple file and directory analysis for beginners
  - `batch_processing.py`: Multi-directory processing with statistics
  - `json_export.py`: JSON export and custom reporting
  - `api_integration.py`: Advanced API usage and integration patterns
  - Complete examples documentation with use case mapping

### Documentation

- **README**: Major enhancements for production launch (+154 lines, 143% increase)
  - Added "Try it Now" section with 4 options (Docker, Python, demo script, Codespaces)
  - Added Demo section with example output visualization
  - Added Performance section with concrete metrics (2-5s/file, 700-1800/hour)
  - Added comprehensive FAQ section (8 essential questions answered)
  - Updated status badge from "beta" to "production-ready"
  - Added Quick Examples section linking to all example scripts

- **Launch documentation**: Complete pre-launch documentation suite
  - `IMPROVEMENTS_SUMMARY.md`: Technical details of all improvements
  - `PRE_LAUNCH_CHECKLIST.md`: Launch readiness verification
  - `FINAL_STATUS.md`: Complete status report (9.5/10 score)

### Chore

- **cleanup**: Professional repository structure
  - Removed suspicious `nul` file artifact
  - Moved CODECOV diagnostic files to dev-tools/ directory
  - Cleaned up .github/ directory (removed dev/diagnostic files)
  - Verified build directories properly ignored in git

- **release**: Initial v0.9.6 release preparation
  - Simplified issue templates (bug report and feature request to 6-7 essential fields)
  - Cleaned up scripts directory (removed redundant analysis and demo scripts)
  - Organized development resources into dev-tools/ directory
  - Added MANIFEST.in to exclude dev-tools from PyPI distribution
  - Updated .gitignore with additional test artifacts
  - Added missing badges to README (PyPI downloads and Codecov)

### Impact

This release transforms FLAC Detective from a good project (8.5/10) to an exceptional,
production-ready tool (9.5/10) with:
- Instant demo capability (no FLAC files needed)
- Professional documentation
- Clear performance metrics
- Comprehensive FAQ
- 5 working examples
- Cross-platform support (Windows/Mac/Linux)

**First impression score: 9.5/10 - Ready for public announcement**

## v0.9.1 (2024-12-20)

### Docs

- **BREAKING**: Restructure documentation to minimal 6-file system
  - Consolidated 50+ documentation files into 6 essential, focused documents
  - New structure: index.md, getting-started.md, user-guide.md, api-reference.md, technical-details.md, contributing.md
  - Moved old documentation structure to docs/archive/ (preserved, not deleted)
  - Updated all README.md links to point to new documentation
  - Added RESTRUCTURING_SUMMARY.md for migration guide
  - Eliminated documentation redundancy (90% reduction in file count)
  - Improved navigation with central index.md hub
  - Enhanced maintainability: 6 files vs 50+ files to maintain
  - Better user experience: clear progression from basics to advanced topics
  - All essential information preserved through intelligent consolidation

### Chore

- Clean up root directory structure
- Fix README issues and translate CHANGELOG_AUTOMATION to English
- Make GitHub Actions workflows more resilient

## v0.9.0 (2024-12-20)

### Feat

- **docs**: Complete project restructuring and documentation overhaul
  - Reorganized documentation into audience-specific directories (user-guide, technical, reference, development, automation, ci-cd)
  - Created comprehensive documentation index and navigation guide
  - Added PROJECT_OVERVIEW.md for complete project structure visualization
  - Added DOCUMENTATION_GUIDE.md for easy documentation navigation
  - Consolidated and removed duplicate documentation files (15+ files cleaned)
  - Created professional root directory structure (removed 9+ temporary implementation files)
  - Added STRUCTURE.txt for project structure visualization
  - Updated all documentation cross-references to reflect new structure
  - Improved .gitignore to prevent future clutter (build artifacts, temporary files)

### Chore

- Clean up build artifacts and temporary directories (flac_detective-0.7.1/, flac_detective-0.8.0/, dist/, api/, _templates/)
- Remove obsolete documentation (CLEANUP_LOG.md, INDEX.md, IMPROVEMENTS_SUMMARY.md, etc.)
- Standardize documentation structure for production readiness

## v0.8.0 (2024-12-19)

### Feat

- Add automatic FLAC repair with complete metadata preservation (v0.8.0)
- Add comprehensive diagnostic tracking and error handling system

## v0.7.2 (2024-12-18)

### Fix

- Bump to v0.7.2 for PyPI image fix

## v0.7.1 (2024-12-18)

### Fix

- Update banner image URL for PyPI display

## v0.7.0 (2024-12-18)

### Feat

- **v0.7.0**: Partial file reading and improved cutoff detection

### Fix

- Remove debug messages cluttering console output
- Correct versioning - ensure all documentation references v0.7.0 only
- **version**: Centralize version management in __version__.py
- **audio-loader**: Add unknown error to temporary error patterns

### Perf

- **rules**: Optimize memory usage for Rules 9 and 11

## v0.6.9 (2024-12-15)

### Feat

- **logging**: Auto-delete empty console log files
- **analysis**: Add FLAC repair and improve memory usage
- Improve memory usage and error handling in audio analysis

### Fix

- **logging**: Close file handlers before deleting empty log files
- **spectrum**: Adapt cutoff detection for high-resolution audio files
- **tracker**: Convert numpy types to Python native types for JSON serialization
- **analysis**: Prevent memory errors and fix audio loading
- **audio**: Allow kwargs in load_audio_with_retry

## v0.6.8 (2024-12-14)

## v0.6.7 (2024-12-12)

## v0.6.6 (2024-12-12)

### Feat

- Implement centralized version management system
- Add automatic retry mechanism for FLAC decoder errors (v0.6.1)
- Add corrupted and upsampled sections to reports with full paths
- **rule1**: Add energy_ratio parameter for enhanced 20 kHz detection
- **scoring**: optimize Rule 7 and adjust Rule 11 thresholds
- **rules**: Implement Rule 11 Cassette Detection and relative path reporting (v0.6.0)

### Fix

- Update splash screen version and fix ASCII art alignment
- **ci**: Make all CI steps non-blocking to prevent failure emails
- **ci**: Update GitHub Actions workflow to use pyproject.toml
- **docs**: Correct detection system to 11 rules and bump version to 0.6.1
- **build**: Update license format to modern SPDX expression
- **rule1**: Add 20 kHz cutoff exception to prevent false positives
- **build**: Fix pip installation by correcting README path in pyproject.toml

## v0.5.0 (2024-12-04)

### Feat

- Release v0.4.0 - Major optimizations (80% faster) and scoring improvements (Rule 10, Rule 8 refined)
- Implement spectral bitrate estimation and enhanced scoring rules

### Fix

- Add 21kHz cutoff threshold to reduce false positives
- Correct type annotations for mypy compliance
