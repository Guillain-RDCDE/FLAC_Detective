# What a competitor reads and we did not — registered 2026-12-18, before the engine runs

Written and committed **before the before- and after-passes run**, per the
convention. Everything below was derived by reading the instruments on files
(probes); no verdict has been computed with the change.

---

## Where this comes from

On 2026-12-12 a correspondent pointed us to **FLAC Verifier**
(github.com/FraysKosher/flac-verifier, Rust, AGPL-3.0), whose comparison page
measures FLAC Detective among other tools. Five of the things it reads, and we
did not, are worth a registration of our own:

1. an **AC-3 / E-AC-3** frame grid (it reports FLAC Detective catching 7.26 % of
   its AC-3 arm);
2. a **WMA** frame grid (67.58 % on its WMA 192 arm);
3. **SBR read on the energy trajectories** of the copied subbands (12.85 % on
   its HE-AAC arm; our own registration of 2026-10-04 measured 6 of 40 on
   HE-AAC v1 at 64 kbps, and said so);
4. a **gain-scaled 16-bit source** in a 24-bit container (0.48 %), and a 16-bit
   source with **low-level dither** in a 24-bit container (0.32 %);
5. the FLAC stream's own **STREAMINFO MD5**, checked against the decoded audio.

Their figures are theirs, on their corpus; we did not reproduce them and do not
cite them as measurements. What we take is the list of blind spots. **No code
was taken**: their licence (AGPL) is not ours (MIT), and every instrument below
was written from a description of the idea, on our own geometry, and calibrated
on our own genuine population.

Not taken, each for a reason measured or stated before: an FFT in single
precision (our readings are calibrated in double), reading only the "45 most
active seconds" (our rules read spread positions on purpose), a conviction on one
evidence family, a conviction per album, the MD5 as a reason to acquit, and a
detector written for one encoder's quirk.

Not attempted, and declared as gaps: **MP2 / Musepack** (a 32-band PQMF
filterbank, which none of our grids models: the `mp2_256` arm below is read by
nothing new and is there to show it), and a gain-scaled 16-bit source **with
1 LSB of TPDF dither** on top (the lattice is filled in; the control arm below
is there to show it).

## What the instruments missed, and why (development set)

Development set: the first 24 of the 34 loud CD tracks of the issue #12 bench
(`fd-r13/i12/dev_genuine.txt`, d01-d24), each through eight codec recipes
(`compet/enc.sh dev`): AC-3 192 and 448 kbps, E-AC-3 256 kbps (ffmpeg), WMA v2
128 and 192 kbps (ffmpeg), HE-AAC v1 64 kbps (fdkaac `-p5`) and through Windows
MediaFoundation (`aac_mf`, checked `HE-AAC` by ffprobe), MP2 256 kbps
(twolame); and the four hi-res recipes of the held-out set below
(`compet/hires_arms.py`). A ninth codec recipe, AC-3 through MediaFoundation
(`ac3_mf`), could not be made: this Windows has no AC-3 encoder transform
("could not find any MFT", at 44.1 and at 48 kHz); it is dropped from both
sets. These files were used to design the instruments and are reported as
development, never as a result.

1. **AC-3 is an MDCT codec on a 256-sample grid.** 512-point blocks, a
   Kaiser-Bessel-derived window with alpha = 5 (the standard's), hop 256. Read
   with Rule 13's machinery on that geometry, on the left and right channels,
   with 40 dB holes. On 16 fine positions the genuine null read 1.6-1.9 on the
   development tracks: a 256-sample grid gives 256 residues and few holes per
   short block, so 16 frames are a noisy estimate. 128 fine positions and a
   triage on the 32 loudest of 96 bring it to 1.14-1.15, and the transcodes
   read **35** (192 kbps), **3.8** (448) and **22** (E-AC-3 256), medians.
2. **WMA v2 is an MDCT codec on a 2048-sample grid**, through a 4096-point sine
   window at 44.1 / 48 kHz. The geometry of Rule 13's own Vorbis reading with
   the window changed: **29** (128 kbps) and **32** (192), medians.
3. **HE-AAC v1 at 64 kbps is under Rule 17's coherence bars.** Without parametric
   stereo the SBR copy is per channel and noisier: the coherence reads a median
   0.28 (fdkaac) and 0.26 (MediaFoundation), max 0.46 / 0.38, against a review
   bar of 0.40. The idea taken: the copy moves with its source. In each segment
   the level of every QMF band, per frame, minus the frame's median level and
   then standardised over time, is correlated with the band p below it; the
   **trajectory curve** is the median correlation for each shift p, and a copy
   at shift p puts a sharp spike in it. The statistic, after three versions that
   failed on genuine files (named below), is the sharpest point of the curve
   (its value over the mean of its neighbours two shifts away) minus the
   sharpest point more than two shifts away. Shifts of 3.5-9.5 kHz, read at the
   decoder's rates above 48 kHz, as the coherence is. Development:
   **0.136** (fdkaac) and **0.123** (MediaFoundation), medians.
4. **A gain or a little dither leaves a 16-bit source detectable in 24 bits.**
   After a gain g, the values used sit on a lattice of step 256 g, which is not
   a power of two unless g is one: read as the median gap between the distinct
   magnitudes used, in octave windows, when the gaps are regular. After a few
   LSB of dither, almost every loud sample sits within 12 LSB of a multiple of
   256: the share is about 0.098 on a genuine 24-bit signal. Both are read on
   the same eight windows `BitDepthDetector` reads, and only when the zero-bit
   count says 24. They feed the hi-res axis only (`PADDED_DEPTH`), never the
   transcode verdict. Development: `gain24_089` lattice 24 of 24 (step 228),
   `gain24_071` 24 of 24 (step 182), `dither24_4` near-grid share 1.000 on 24
   of 24, and the control (`gaintpdf24_control`) 0 of 24 (share 0.093-0.097,
   no lattice): the declared limit.

**Genuine files used during design, declared.** The trajectory statistic was
designed on genuine files as well as on the arms, and three versions were
rejected because of them:

* the raw maximum of the curve: a 78 rpm transfer of the Dust-to-Digital bench,
  **Dock Walsh**, read 0.12 (crackle correlates every band with every other: a
  flat, high curve);
* the maximum over the median: the 80 authentic files of the audit corpus read
  up to 0.19, at the edge of the shift range;
* the sharpness alone: **DJ Katapila, *Trotro instrumental*** (audit corpus,
  authentic 045-08) read 0.215, its curve oscillating.

The final statistic was then checked on the 80 audit authentic and the 137
attested CD tracks (217 files: median 0.003, p99 0.022, max 0.093, Katapila).
Those 217 files are part of the calibration population below: the bars that
follow were set with them known. The AC-3 fine-position count was chosen on the
24 development tracks' own genuine readings (item 1).

## The change

* **Rule 13** takes two more readings while its own and the 2.1 readings stay
  under the hard bar, under the same stationarity guard: the **AC-3 / E-AC-3**
  grid and the **WMA** grid, each on the left and right channels, each with its
  own bars, **at 48 kHz and below only** (neither codec writes above; found in
  calibration, see below). The rule still scores once, the strongest tier any reading reaches
  (25 review, 55 hard), family `mdct`. No existing bar changes.
* **Rule 17** takes the **trajectory** reading when its coherence stays under
  the hard bar, with its own bars, the same tiers, family `sbr`. No existing bar
  changes.
* **The hi-res axis** reads the lattice (gain) and the near-grid share (dither)
  when the zero-bit count says 24; either one makes the file `PADDED_DEPTH`
  (estimated 16 bits), with a reason in its own words. The transcode verdict
  is not touched.
* **Not verdict changes, measured as such by the same passes:**
  * the **STREAMINFO MD5** is checked when the whole file was decoded and
    reported beside the verdict (`md5_check`), never inside it;
  * a **result cache** between scans (off in every pass below, by
    `FLAC_DETECTIVE_NO_CACHE=1`);
  * **speed**: a row-wise running median bit-identical to the 2-D filter it
    replaces, one open per file instead of one per block, Hann windows built
    once per length, the whole-file decode reused when the windows already
    cover the file, single-threaded numeric libraries in worker processes
    (`tests/test_speed_paths.py` pins each equality);
  * **Rule 12's network** in plain PyTorch with the same tensors
    (`cnn_v4_stereo.weights.pt`), because torch 2.16 removed `torch.jit.load`;
    on fixed inputs the logits differ from the TorchScript archive's by at most
    2.8e-4.
* The two-family requirement for a conviction is **unchanged**.

## Derivation (bars calibrated on the genuine population alone)

Labelled genuine: certified 877, wild 146 (2 unreadable), attested 137, v2 59,
bench CDs 34, hi-res (Hyperion 24/192) 26, full-length 12 = **1,289 read**
(trajectory: 1,191; the other 98 have fewer than 128 live cells). AC-3 and WMA
are read on the **1,247** of them at 48 kHz or below.

| statistic | n | genuine median | p99 | p99.9 | max | review / hard bar |
|---|---|---|---|---|---|---|
| AC-3 grid | 1,247 | 1.177 | 1.362 | 1.433 | **1.449** | **1.9 / 2.7** |
| WMA grid | 1,247 | 1.183 | 1.381 | 1.473 | **8.411** | **10.5 / 15.6** |
| SBR trajectory | 1,191 | 0.003 | 0.021 | 0.036 | **0.093** | **0.12 / 0.17** |
| near-grid share (24-bit genuine) | 26 | 0.098 | — | — | 0.100 | **0.97** |

The bars were first set on all 1,289 (AC-3 p99.9 1.459, max 1.494, a 24/192
Hyperion piano track; WMA p99.9 1.567); the 48 kHz limit, found afterwards
(below), was added without moving them. AC-3 is placed as Rule 13's bars are:
review 30-33 % clear of the p99.9, hard 85-88 %.
The other two are placed **above their maxima** (review 25-29 %, hard 83-85 %),
because each maximum is one file far out of its tail:

* **WMA 8.411: Jaipur Kawa Brass Band, *Piya tu ab aaja*** (audit corpus,
  authentic 071-01, a 60 s excerpt; residue 1734). Its own transcodes in the
  audit corpus still read the same residue: MP3 320 1.70, AAC 320 (ffmpeg)
  1.71, AAC 256 (MediaFoundation) 1.78, every one above the rest of the genuine
  tail. The grid is in the source. A WMA stage in its making, or a block-wise
  spectral process (a denoiser on 4096-sample frames would leave the same
  holes): which one, is not known. It stays labelled genuine and stays under
  the bar. The next genuine reading at 48 kHz or below is 1.479.
* **Trajectory 0.093: DJ Katapila, *Trotro instrumental*** (the file named in
  the design section). The next is 0.037.

AC-3's maximum at 48 kHz or below is Red Hot Chili Peppers, *Scar tissue*
(certified), 1.449.

**The 48 kHz limit, found in calibration.** Of the 196 hi-res fakes of the
2026-10-07 registration (attested CD tracks upsampled to 96 and 192 kHz, or
padded), one, Faithless, *God is a DJ* (Sharp remix), upsampled to 192 kHz by
soxr, read **1.909** on the AC-3 grid: over the review bar, on a file that is
genuine on the transcode axis. Neither codec writes above 48 kHz, so above it a
grid reading reads the music; both readings now return nothing there. With the
limit no file of that bench reaches a bar.

**Reproducibility across platforms.** 316 certified files were read on both the
PC (Windows, numpy with OpenBLAS) and the Mac (macOS, Accelerate). The
trajectory and the coherence agree to 1e-6. The AC-3 and WMA readings agree
exactly on 73 % of files and differ by up to 0.26 (AC-3) and 0.21 (WMA), with
a median of 0 and no sign: the triage keeps the 8 best residues of 256 or 2048,
and on a flat curve rounding can change which. Where both were read, the
calibration takes the larger. The margins (0.47 on AC-3 between the p99.9 and the
review bar) cover it; on a codec grid the peak is decisive and the readings
agree.

**At those bars, development arms (24 each):**

| arm | AC-3 ≥ review / hard | WMA ≥ review / hard | trajectory ≥ review / hard |
|---|---|---|---|
| `ac3_192` | 24 / 24 | 0 | 0 |
| `ac3_448` | 22 / 18 (min 1.66) | 0 | 0 |
| `eac3_256` | 24 / 24 | 0 | 0 |
| `wma_128` | 0 | 24 / 23 (min 14.4) | 0 |
| `wma_192` | 0 | 24 / 24 | 0 |
| `heaac1_64` (fdkaac) | 0 | 0 | 20 / 2 |
| `mfheaac_64` (MediaFoundation) | 0 | 0 | 16 / 1 |
| `mp2_256` | 0 | 0 | 0 |

The trajectory reading is weaker than the codec grids: most HE-AAC v1 files
reach review (25 points), few reach hard. A lone review tier stays under the
WARNING threshold (31); it moves a verdict only where another rule already
gave points.

**At those bars, arms already in the repository** (audit corpus, 80 each:
AAC ffmpeg 128/256/320, AAC MediaFoundation 256, MP3 128/192/320/V0/V2, Opus
256, Vorbis q8; v2 exchange, 59 each, nine arms; issue #12 development arms,
34 each): **no AC-3 or WMA reading reaches review** (maxima 1.53, an HE-AAC v2 file, and
1.78, Jaipur's AAC transcode), and the trajectory reaches review only on
HE-AAC v2 (34 of 34, which Rule 17's coherence already reads at hard).

**Stress benches (unlabelled, read in full by the same probe), at the bars
and with the 48 kHz limit:**

| bench | read | AC-3 ≥ review | WMA ≥ review | trajectory ≥ review | 24-bit files: lattice / near-grid ≥ 0.97 |
|---|---|---|---|---|---|
| library sample (one track per album) | 1,712 (1 unreadable) | **0** (max 1.463) | **2** (none ≥ hard) | **2** (none ≥ hard) | 170: **1 / 2** |
| hi-res library files (non-CD rates) | 172 | 0 | 0 | 0 | the same 170 |
| Awesome Tapes From Africa (cassettes) | 302 | 0 (max 1.482) | 0 (max 2.258) | 0 (max 0.064) | 15: 0 / 0 |
| Dust-to-Digital (78 rpm), seeded sample | 600 | 0 (max 1.455) | 0 (max 1.403) | 0 (max 0.062) | — |
| hi-res fakes of 2026-10-07 | 196 | 0 | 0 (max 2.000) | 0 (max 0.009) | 196: 0 / 0 (their padding already reads 16 bits) |

The files over a bar, named before any verdict is computed:

| file | reading |
|---|---|
| Red Hot Chili Peppers, *Torture me* (*Stadium Arcadium*, CD1) | WMA 14.83 |
| Gabor Szabo, *Django* (*Gabor Szabo In Budapest*) | WMA 14.35 |
| Chapelier Fou, *Drawers* (*Kalia*, 2016) | trajectory 0.136 |
| Dirty Elegance, *Madness* (*Ode to Bartleby*, 2008) | trajectory 0.123 |
| Fauve, *4000 Iles* (*4000 îles*, 2014), 24-bit | near-grid share 1.000 |
| Berto Pisano, *Carefree #2* (*La novizia*, 1975), 24-bit | near-grid share 1.000 |
| L'Impératrice, *Vacances* (*Matahari*, édition impériale, 2018), 24-bit | lattice step 242 |

And the two nearest to the near-grid bar, under it: Roberto Musci, *Voices of
the ancient* (*Tower of silence*, 2016), **0.9697** (0.0003 under), and
Portishead, *Strangers* (*Dummy*, vinyl transfer), 0.672. The WMA files read
about 10 times the genuine p99.9, the trajectory files 3 to 4 times; none reaches a hard bar, so none can score
more than 25 points from this change. They stay unlabelled; the verdict will
be reported as computed.

## The held-out test set

40 certified library tracks (an EAC, XLD or CUERipper log reporting an accurate
rip) drawn with a fixed seed (20261218) from the library list, one per album,
44.1 kHz stereo, at least 90 s, none from an album of the issue #12 held-out set
(`compet/draw.py` -> `MAP_test.tsv`, h01-h40). Twelve arms: the eight
development codec recipes, and four hi-res recipes (`compet/hires_arms.py`, the 16-bit
source scaled and written as 24-bit FLAC, a per-file seed from
`crc32(name|arm)`): `gain24_089` (gain 0.89), `gain24_071` (0.71),
`dither24_4` (TPDF dither of ±4 LSB at 24 bits), and the control
`gaintpdf24_control` (gain 0.89 and TPDF dither of 1 LSB). 480 files, encoded
after this registration is committed, and each decoded and checked
(`flac -t`) before the passes.

**No instrument will have read any of the 480**: they are read for the first time by
the after-pass. The sources have been: all 40 are in the library stress bench
read above (as unlabelled files), and one, **h28** (Stendeck, *Sad lovers'
song*), is among the 877 certified files of the calibration.

## Criteria, registered before the passes run

Before = 2.6.1 + README (`a3999f7`); after = the same plus this change only.
`FLACAnalyzer.analyze_file`, default mode, 30 s, result cache off, **torch live
(torch 2.14, which still loads the TorchScript archive the before-engine
needs) and torch absent**.

Corpora: labelled genuine (1,289 readable); development arms (288); the
held-out set (480 + its 40 sources); the audit corpus arms and the 196 hi-res
fakes of 2026-10-07; unlabelled: **every** stress file over a review bar, plus every
24-bit file of the stress benches, plus seeded random controls (200 library,
100 cassettes, 100 78 rpm).

| id | criterion | predicted | refuse if |
|---|---|---|---|
| **C1** | labelled genuine: transcode verdict moves (both modes) | **0** | any |
| **C2** | labelled genuine convicted after | **0** | any |
| **C3** | labelled genuine 24-bit: hi-res verdict moves | **0** | any |
| **C4** | development arms caught (not AUTHENTIC), torch absent, after | `ac3_192` 24, `eac3_256` 24, `wma_192` 24, `wma_128` ≥ 23, `ac3_448` ≥ 18 | any of those under its prediction minus 2 |
| **C5** | held-out AC-3 192 / E-AC-3 256 / WMA 128 / WMA 192 caught, torch absent | ≥ 38 of 40 each | any under 30 |
| **C6** | held-out generalisation, caught torch absent | `ac3_448` ≥ 28, `heaac1_64` and `mfheaac_64`: more than before, reported | reported, not a refusal |
| **C7** | held-out `mp2_256` | **no change** from before (the declared gap) | — |
| **C8** | held-out hi-res: `PADDED_DEPTH` after | `gain24_089` ≥ 38, `gain24_071` ≥ 38, `dither24_4` ≥ 38 of 40; control **0** (the declared limit) | any of the three under 30 |
| **C9** | held-out sources (40) | **0** verdict moves (both axes) | any |
| **C10** | detections lost, any arm, either mode | **0** | any |
| **C11** | unlabelled movers | only the seven files named above (transcode axis: the four WMA and trajectory files; hi-res axis: the three 24-bit files) | any mover outside them |
| **C12** | Rule 12 with the weights file | torch-live verdicts equal before and after on every file where the two engines otherwise agree | any |
| **C13** | MD5 | `mismatch` on no labelled genuine file that `flac -t` passes; the verdict never depends on it | a verdict that moves with it |
| **C14** | cost | measured idle, one file at a time, before and after, on genuine files: reported | — |

C1, C2, C3, C9, C10, C11 or C12 failing refuses the change. C5 or C8 failing
means the reading does not do what it was built for and is not shipped. The
rule audit (`ml/rule_audit.py`) is re-run on the audit corpus with the
after-engine (the CI guard requires the measurement of every scoring rule).

---

## AMENDMENT 1 — 2026-12-18, the genuine population corrected (everything above is as committed in `3595a5f`)

**How it was found, stated first.** The amendment was written after the first
138 rows of the Mac after-pass (torch live) had been read: 10 FAKE_CERTAIN and
4 WARNING among the "attested" CD tracks, every one from *Tidy F.C. Annual 2002*,
Second Half. The corpus note (`fd-attested-cd/CORPUS_NOTE.txt`) says those 15
tracks are an **attested disc of lossy lineage** (the pressed CD was mastered
from lossy material, AccurateRip 15/15): **never a genuine control**. They were
in the calibration population above by my error, counted in "attested 137";
the genuine controls of that corpus are 122.

**What changes.** The labelled genuine population is **1,274** (AC-3 and WMA:
1,232 at 48 kHz or below; trajectory 1,176). Recomputed without the 15:

| statistic | n | median | p99 | p99.9 | max |
|---|---|---|---|---|---|
| AC-3 | 1,232 | 1.177 | 1.362 | 1.434 | 1.449 |
| WMA | 1,232 | 1.184 | 1.381 | 1.473 | 8.411 |
| trajectory | 1,176 | 0.003 | 0.021 | 0.036 | 0.093 |

Equal to the committed figures at the printed precision; the 15 read at most
1.32 (AC-3), 1.27 (WMA), 0.008 (trajectory). **No bar moves.**

**Criteria.** C1, C2 and C3 are read on the 1,274. The 15 Second Half tracks
are reported apart, as the reference case they are: verdict moves before/after,
with the reason. The 2.6.1 engine already convicts most of them (on the 15.5 kHz
wall, Rules 1, 2 and 12); that is not a result of this change and is not
counted for or against it.

**Passes.** No pass result other than those 138 rows had been read. The passes
compute the same files either way; only the accounting above changes.

## AMENDMENT 2 — 2026-12-18, the v2 genuine count corrected (everything above is as committed in `a1f21ea`)

Checking every labelled set against its own notes after Amendment 1: the v2
list was built from the exchange's raw key (59 "genuine"), not from its
adjudications. Three of those are not genuine controls: 0197 (adjudicated a
fake, MP2) and 0386, 0469 (unverifiable), as corrected once already on
2026-09-27 (`ml/exchange/V2_GENUINE_COUNT_CORRECTION_2026-09-27.md`). The
same error, made again. They read 1.17 / 1.12-1.20 (AC-3), 1.19-1.26 (WMA),
0.001-0.011 (trajectory): none is a maximum.

The labelled genuine population is **1,271** (certified 877, wild 144,
attested controls 122, v2 56, bench CDs 34, hi-res 26, full-length 12); AC-3
and WMA on the 1,229 at 48 kHz or below, trajectory on 1,173. Every figure of
the Amendment 1 table is unchanged at its printed precision. No bar moves.
C1, C2 and C3 are read on the 1,271; the three v2 files are reported apart
(0197 among the fakes).

No pass result had been read since Amendment 1.

---

## RESULTS — 2026-12-19 (everything above is as committed in `90285e3`)

Passes: 4,337 files, before (`a3999f7`) and after (the engine as registered),
torch live (2.14) and torch absent (an import shim), default mode, result cache
off; Mac for the local corpora, the PC's files streamed to the Mac and read
there by both engines. 0 crashes, 0 copy failures. Scripts and raw lines are
kept outside the repository (`compet/passes/*.jsonl`).

| id | result | |
|---|---|---|
| C1 | 0 moves of 1,271, both modes | holds |
| C2 | 9 (live) / 6 (absent) labelled genuine files convicted after, **each convicted by the before-engine too**, at the same verdict | not met as written; see below |
| C3 | 0 hi-res moves | holds |
| C4 | absent: `ac3_192` 24, `eac3_256` 24, `ac3_448` 18, `wma_192` 24, `wma_128` 22 | holds (22 ≥ 23 − 2) |
| C5 | absent: `ac3_192` **40**, `eac3_256` **40**, `wma_128` **18**, `wma_192` **22** of 40 | **AC-3 holds; WMA fails (under 30): not shipped** |
| C6 | absent: `ac3_448` 1 → 29; `heaac1_64` 3 → 22, `mfheaac_64` 3 → 19 (live 4 → 26 and 4 → 26) | holds |
| C7 | `mp2_256` 12 → 12 (live 17 → 17) | holds |
| C8 | `gain24_089` 39, `gain24_071` 39, `dither24_4` 40 of 40 `PADDED_DEPTH`; control 0 | holds |
| C9 | held-out sources: 0 moves, both axes (39 read here, h28 among the genuine) | holds |
| C10 | 0 detections lost, any arm (audit, v2, hi-res fakes, dev, held-out), either mode | holds |
| C11 | transcode axis: Gabor Szabo *Django* AUTHENTIC 11 → WARNING 36 (WMA); hi-res axis: Berto Pisano, Fauve, L'Impératrice → `PADDED_DEPTH`. All named. With WMA removed, *Django* reads AUTHENTIC 11 again | holds |
| C12 | Rule 12 points differ on 7 files, all arm files where Rules 13/17 now score (31 → 29/30, see below); none where the engines otherwise agree | holds |
| C13 | no `mismatch` anywhere (genuine: 1,249 verified, 22 no MD5 stored) | holds |
| C14 | 24 genuine files (seed 20261219), idle Mac, one at a time, warm process, best of two alternated runs: before 72.7 s, after 42.2 s (median 2.95 → 1.72 s a file, ratio 0.58) | reported |

**C2.** The criterion was written as "convicted after", meaning "convicted by
this change"; C1 is what measures that, and it holds. The files are known false
positives of 2.6.1, unchanged: fd-exchange-v2 0362, DJ Katapila *Lalokat*, six
Buddha Bar tracks (three without the CNN), Degiheugi *Loneliness is… always around*. The prediction of 0
was wrong because nobody counted 2.6.1's own convictions before registering it.
Not a refusal of this change; reported as not met, and the wording to use next
time is "convicted after and not before".

**C5, WMA.** On the held-out transcodes the WMA reading catches the files at
10.6 to 33, against 14 to 43 on the development set: the held-out music reads
lower, and the review bar (10.5, set above the Jaipur Kawa Brass Band excerpt's
8.4) is too high for it. By the rule registered above, the WMA reading is **not
shipped**: Rule 13 no longer calls it, the bars `WMA_REVIEW`/`WMA_HARD` are
removed, and `codec_grids.wma_ratio` stays for later work. Moving the bar after
reading the held-out set would make that set a calibration set. The shipped
engine was run again on every file where the WMA reading had scored (100: the
four WMA arms, *Django*, RHCP *Torture me*), both modes: each reads the verdict
the before-engine gave. So the WMA arms are, with 2.7.0 as shipped, what they
were with 2.6.1 (held-out absent 8 and 8 of 40, live 13 and 12).

**C12.** The 7 differences are Rule 12's WARNING floor: when the heuristic
score is low it lifts the CNN's points so that the total reaches WARNING (31).
On those files Rule 13 or 17 now scores, the floor is no longer needed, and the
CNN keeps its own 29 or 30. Rule 12's output itself (probability, windows) is
identical.

**Cross-platform.** The AC-3 (and WMA) readings differ between the Mac and the
PC by up to 0.26 near the null (median 0, 73 % identical): the triage keeps the
8 best residues, and rounding changes which. The trajectory and the coherence
agree to 1e-6. Every margin above the genuine maxima is wider than that.

**The rule audit** was re-run on the audit corpus with the shipped engine
(`ml/rule_audit_baseline.csv`); the CI guard passes. Four rows of 960 change
from the committed baseline of 2026-10-05, all fakes (two `aacmf_256` now
convicted, one `aacmf_256` and one `opus_256` lower): each reads the same with
the before-engine in these passes, so the drift is older than this change.
No genuine row moves.
