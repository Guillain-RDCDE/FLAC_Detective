"""The second round of speed work: each faster path gives the numbers of the one it replaced.

Every comparison here is an equality, not a tolerance, except the SBR
coherence, whose complex products a platform may round one bit apart.
"""

from __future__ import annotations

import gc
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from scipy.fft import dct
from scipy.ndimage import median_filter

from flac_detective.analysis import spectrum
from flac_detective.analysis.audio_cache import AudioCache
from flac_detective.analysis.audio_formats import flac_equivalent_size
from flac_detective.analysis.integrity import _pcm_bytes
from flac_detective.analysis.mono import mono_mix, shared_mono
from flac_detective.analysis.new_scoring import codec_grids, sbr
from flac_detective.analysis.new_scoring.rowfilter import (
    _MEDIAN_9,
    _MEDIAN_9_KEEPS,
    _MERGE_8_8,
    _SAMPLED_SHAPES,
    _SORT_4,
    _SORT_8,
    _compare_exchange,
    _kth_of_two_sorted,
    row_median,
    sampled_row_median,
)
from flac_detective.analysis.new_scoring.rules.cassette import _segment_in_memory
from flac_detective.analysis.quality import (
    ClippingDetector,
    DCOffsetDetector,
    SilenceDetector,
    scan_quality_in_one_pass,
)

# ------------------------------------------------------------------ networks


def _zero_one_inputs(count):
    """Every 0/1 input: a network that sorts these sorts everything."""
    numbers = np.arange(1 << count)
    return ((numbers[None, :] >> np.arange(count)[:, None]) & 1).astype(np.float32)


@pytest.mark.parametrize("network", [_SORT_4, _SORT_8], ids=["four", "eight"])
def test_the_sorting_networks_sort_every_zero_one_input(network):
    count = 1 + max(max(pair) for pair in network)
    planes = _zero_one_inputs(count)
    expected = np.sort(planes, axis=0)
    _compare_exchange(planes, network)
    np.testing.assert_array_equal(planes, expected)


def test_the_merge_network_merges_every_pair_of_sorted_zero_one_runs():
    runs = np.array([[0.0] * (8 - ones) + [1.0] * ones for ones in range(9)], dtype=np.float32)
    first, second = np.meshgrid(np.arange(9), np.arange(9), indexing="ij")
    planes = np.concatenate([runs[first.ravel()].T, runs[second.ravel()].T]).copy()
    expected = np.sort(planes, axis=0)
    _compare_exchange(planes, _MERGE_8_8)
    np.testing.assert_array_equal(planes, expected)


def test_the_median_network_finds_the_median_of_every_zero_one_input():
    planes = _zero_one_inputs(9)
    expected = np.sort(planes, axis=0)[4]
    pruned = planes.copy()
    _compare_exchange(planes, _MEDIAN_9)
    _compare_exchange(pruned, _MEDIAN_9, _MEDIAN_9_KEEPS)
    np.testing.assert_array_equal(planes[4], expected)
    np.testing.assert_array_equal(pruned[4], expected)


@pytest.mark.parametrize("seed", range(20))
def test_the_kth_of_two_sorted_runs_is_the_kth_of_them_together(seed):
    rng = np.random.default_rng(seed)
    length = int(rng.choice([4, 8, 16]))
    a = np.sort(np.round(rng.standard_normal((length, 3, 50)), 1), axis=0)
    b = np.sort(np.round(rng.standard_normal((length, 3, 50)), 1), axis=0)
    together = np.sort(np.concatenate([a, b]), axis=0)
    for k in (1, length, length + 1, 2 * length):
        np.testing.assert_array_equal(_kth_of_two_sorted(a, b, k), together[k - 1])


# -------------------------------------------------------------- row medians


@pytest.mark.parametrize("seed", range(60))
def test_sampled_row_median_is_the_row_median_at_the_kept_bins(seed):
    rng = np.random.default_rng(seed)
    size, every = _SAMPLED_SHAPES[seed % len(_SAMPLED_SHAPES)]
    rows = int(rng.choice([1, 2, 7, 255, 256, 257, 600]))
    cols = int(rng.integers(1, 200))
    dtype = (np.float32, np.float64)[(seed // 3) % 2]
    values = np.abs(rng.standard_normal((rows, cols))).astype(dtype)
    if seed % 4 == 0:
        values = np.round(values, 1)  # ties
    if seed % 7 == 0:
        values[:, cols // 2 :] = 0.0  # digital silence
    expected = row_median(values, size)[:, ::every]
    got = sampled_row_median(values, size, every)
    assert got.dtype == expected.dtype and got.shape == expected.shape
    np.testing.assert_array_equal(got, expected)


@pytest.mark.parametrize("size, every", [(17, 4), (5, 2), (33, 16), (9, 1), (8, 4)])
def test_sampled_row_median_serves_any_other_shape_the_slow_way(size, every):
    values = np.abs(np.random.default_rng(size).standard_normal((5, 90)))
    np.testing.assert_array_equal(
        sampled_row_median(values, size, every), row_median(values, size)[:, ::every]
    )


def test_sampled_row_median_leaves_non_finite_rows_to_the_filter():
    values = np.abs(np.random.default_rng(0).standard_normal((4, 80)))
    values[1, 10] = np.nan
    values[2, 40] = np.inf
    np.testing.assert_array_equal(
        sampled_row_median(values, 9, 4), row_median(values, 9)[:, ::4], strict=True
    )
    assert sampled_row_median(np.empty((0, 5)), 9, 4).shape == (0, 2)


@pytest.mark.parametrize("rows", [1, 3, 256, 257, 700])
@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_row_median_of_nine_is_the_2d_filter_bit_for_bit(rows, dtype):
    rng = np.random.default_rng(rows)
    for cols in (1, 4, 9, 123):
        values = np.round(rng.standard_normal((rows, cols)), 2).astype(dtype)
        expected = median_filter(values, size=(1, 9), mode="nearest")
        got = row_median(values, 9)
        assert got.dtype == expected.dtype
        np.testing.assert_array_equal(got, expected)


def test_local_median_holds_the_medians_of_the_gathered_windows():
    rng = np.random.default_rng(5)
    for size, every in _SAMPLED_SHAPES:
        spec = np.abs(rng.standard_normal((300, 131)))
        half = size // 2
        centres = np.arange(0, spec.shape[1], every)
        padded = np.pad(spec, ((0, 0), (half, half)), mode="edge")
        windows = padded[:, centres[:, None] + np.arange(size)[None, :]]
        medians = np.partition(windows, half, axis=-1)[..., half]
        index = np.minimum(np.round(np.arange(spec.shape[1]) / every).astype(int), len(centres) - 1)
        np.testing.assert_array_equal(
            codec_grids.local_median(spec, size, every), medians[:, index]
        )


# ---------------------------------------------------------------- codec grids


def _fold_then_dct(blocks, sample_rate, band):
    """``mdct_magnitudes`` as it was written: concatenate, convert, transform."""
    n = blocks.shape[1] // 2
    h = n // 2
    a, b, c, d = blocks[:, :h], blocks[:, h:n], blocks[:, n : n + h], blocks[:, n + h :]
    folded = np.concatenate([-c[:, ::-1] - d, a - b[:, ::-1]], axis=1).astype(np.float64)
    lo = max(1, int(band[0] / (sample_rate / 2) * n))
    hi = min(n, int(band[1] / (sample_rate / 2) * n))
    return np.abs(dct(folded, type=4, axis=1)[:, lo:hi] / 2)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("length", [256, 512, 2048])
def test_mdct_magnitudes_are_those_of_the_plain_fold(dtype, length):
    rng = np.random.default_rng(length)
    blocks = rng.standard_normal((37, length)).astype(dtype)
    kept = blocks.copy()
    got = codec_grids.mdct_magnitudes(blocks, 44100, codec_grids.ANALYSIS_BAND_HZ)
    np.testing.assert_array_equal(
        got, _fold_then_dct(kept, 44100, codec_grids.ANALYSIS_BAND_HZ), strict=True
    )
    np.testing.assert_array_equal(blocks, kept)  # the caller's blocks are not written to


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("ref_size", [9, 17, 33])
def test_hole_fractions_are_those_of_the_gathered_frames(dtype, ref_size):
    rng = np.random.default_rng(ref_size)
    length = 512
    window = np.sin(np.pi * (np.arange(length) + 0.5) / length).astype(dtype)
    segment = rng.standard_normal(length + 4000).astype(dtype)
    segment[1000:1400] *= 1e-4
    kept = segment.copy()
    offsets = np.sort(rng.choice(4000, size=300, replace=False))
    got = codec_grids.hole_fractions(segment, offsets, window, 44100, ref_size)

    blocks = kept[offsets[:, None] + np.arange(length)[None, :]] * window[None, :]
    spec = _fold_then_dct(blocks, 44100, codec_grids.ANALYSIS_BAND_HZ)
    ref = codec_grids.local_median(spec, ref_size, 8 if ref_size >= 17 else 4)
    expected = (spec < ref * 10 ** (-codec_grids.HOLE_DEPTH_DB / 20)).mean(axis=1)
    np.testing.assert_array_equal(got, expected, strict=True)
    np.testing.assert_array_equal(segment, kept)
    assert codec_grids.hole_fractions(np.zeros_like(segment), offsets, window, 44100, 9) is None


# ------------------------------------------------------------- SBR coherence


def _coherence_shift_by_shift(mono, sample_rate):
    """``sbr._coherence_at`` as it was written: every shift gathers its own subbands."""
    x = np.asarray(mono, dtype=np.float32)
    window = np.hanning(sbr.STFT_SIZE).astype(np.float32)
    total = (len(x) - sbr.STFT_SIZE) // sbr.STFT_HOP
    starts = np.linspace(
        0, total - sbr.SEGMENT_FRAMES, min(sbr.N_SEGMENTS, total // sbr.SEGMENT_FRAMES)
    ).astype(int)
    frames = (starts[:, None] + np.arange(sbr.SEGMENT_FRAMES)[None, :]).ravel()
    index = frames[:, None] * sbr.STFT_HOP + np.arange(sbr.STFT_SIZE)[None, :]
    spec = np.fft.rfft(x[index] * window[None, :], axis=1)[:, : sbr.QMF_BANDS]
    spec = spec.astype(np.complex64).reshape(len(starts), sbr.SEGMENT_FRAMES, sbr.QMF_BANDS)
    alternate = np.where(np.arange(sbr.SEGMENT_FRAMES) % 2 == 0, 1.0, -1.0).astype(np.float32)
    alternate = alternate[None, :, None]
    width = sample_rate / sbr.STFT_SIZE
    k_lo = int(sbr.HIGH_BAND_HZ[0] / width)
    k_hi = int(min(sbr.HIGH_BAND_HZ[1], sample_rate / 2 - 1000) / width)
    best = (float("nan"), -1)
    for shift in range(*sbr.SHIFT_RANGE):
        ks = np.arange(max(k_lo, shift + 2), k_hi)
        if ks.size == 0:
            continue
        high = spec[:, :, ks]
        low = spec[:, :, ks - shift] * (alternate if shift % 2 else 1.0)
        e_high = np.sum(np.abs(high) ** 2, axis=1)
        e_low = np.sum(np.abs(low) ** 2, axis=1)
        coherence = np.abs(np.sum(high * np.conj(low), axis=1)) / (np.sqrt(e_high * e_low) + 1e-20)
        live = e_high > sbr.MIN_ENERGY
        if not live.any():
            continue
        value = float(np.median(coherence[live]))
        if not np.isfinite(best[0]) or value > best[0]:
            best = (value, shift)
    return best


@pytest.mark.parametrize("copied_from", [None, 20, 31])
def test_sbr_coherence_is_the_one_read_shift_by_shift(copied_from):
    rng = np.random.default_rng(11)
    rate = 44100
    n = rate * 12
    spectrum_ = np.fft.rfft(rng.standard_normal(n))
    width = rate / n
    if copied_from is not None:  # the top of the band is a copy of the bottom
        offset = int(copied_from * rate / sbr.STFT_SIZE / width)
        top, end = int(12000 / width), int(18000 / width)
        spectrum_[top:end] = spectrum_[top - offset : end - offset]
    mono = np.fft.irfft(spectrum_, n)
    mono /= np.max(np.abs(mono))
    got = sbr._coherence_at(mono, rate)
    expected = _coherence_shift_by_shift(mono, rate)
    if copied_from is not None:  # with no copy, no shift stands out
        assert got[1] == expected[1] == copied_from
    assert got[0] == pytest.approx(expected[0], rel=1e-5)


# ------------------------------------------------------------------ mono mix


@pytest.mark.parametrize("channels", range(1, 11))
@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_mono_mix_is_the_mean_of_the_channels_bit_for_bit(channels, dtype):
    rng = np.random.default_rng(channels)
    data = (rng.standard_normal((5000, channels)) * 10.0 ** rng.uniform(-6, 2, (5000, 1))).astype(
        dtype
    )
    np.testing.assert_array_equal(mono_mix(data), np.mean(data, axis=1), strict=True)
    reordered = np.asfortranarray(data)
    np.testing.assert_array_equal(mono_mix(reordered), np.mean(reordered, axis=1), strict=True)


def test_mono_mix_leaves_what_is_not_decoded_audio_to_numpy():
    integers = np.arange(12, dtype=np.int16).reshape(6, 2)
    np.testing.assert_array_equal(mono_mix(integers), np.mean(integers, axis=1), strict=True)
    half = np.ones((4, 2), dtype=np.float16)
    np.testing.assert_array_equal(mono_mix(half), np.mean(half, axis=1), strict=True)


def test_shared_mono_is_computed_once_per_array_and_cannot_be_written():
    data = np.random.default_rng(0).standard_normal((1000, 2))
    first = shared_mono(data)
    assert shared_mono(data) is first
    np.testing.assert_array_equal(first, np.mean(data, axis=1))
    with pytest.raises(ValueError, match="read-only"):
        first[0] = 1.0
    other = data.copy()
    assert shared_mono(other) is not first
    np.testing.assert_array_equal(shared_mono(data), first)  # recomputed, same values


def test_shared_mono_does_not_outlive_the_array_it_was_mixed_from():
    from flac_detective.analysis import mono

    data = np.ones((100, 2))
    shared_mono(data)
    assert mono._held is not None
    del data
    gc.collect()
    assert mono._held is None


# ------------------------------------------------------------- spectrum bands


@pytest.mark.parametrize("seed", range(30))
def test_bins_are_the_ones_a_comparison_of_every_frequency_selects(seed):
    rng = np.random.default_rng(seed)
    rate = int(rng.choice([8000, 44100, 48000, 96000, 192000]))
    frequencies = np.fft.rfftfreq(int(rng.choice([2, 3, 64, 4096, 44100, 100001])), 1 / rate)
    for _ in range(40):
        low = float(rng.choice([rng.uniform(-10, rate / 2 + 10), rng.choice(frequencies)]))
        high = low + float(rng.choice([0.0, 1000.0, rng.uniform(0, rate / 2)]))
        start, stop = spectrum._bins(frequencies, low, high)
        np.testing.assert_array_equal(
            np.arange(start, stop), np.flatnonzero((frequencies >= low) & (frequencies < high))
        )
        start, stop = spectrum._bins(frequencies, low, high, closed=True)
        np.testing.assert_array_equal(
            np.arange(start, stop), np.flatnonzero((frequencies >= low) & (frequencies <= high))
        )


# ------------------------------------------------ what is read from the decode

_CONTAINERS = [
    ("flac", "PCM_16"),
    ("flac", "PCM_24"),
    ("wav", "PCM_16"),
    ("wav", "PCM_24"),
    ("wav", "PCM_32"),
    ("wav", "PCM_U8"),
    ("wav", "FLOAT"),
    ("aiff", "PCM_16"),
]


def _audio(rng, frames, channels, kind):
    x = rng.uniform(-1.0, 1.0, (frames, channels))
    if kind == "padded" and frames > 6000:
        x[:3000] = 0.0
        x[-2500:] = 1e-5
    elif kind == "silent":
        x[:] = 0.0
    elif kind == "offset":
        x = x * 1e-3 + 0.0123
    return x


def _scan(path, decoded):
    """The scan's result and the progress it reported."""
    events: list = []
    result = scan_quality_in_one_pass(
        path,
        ClippingDetector(),
        DCOffsetDetector(),
        SilenceDetector(),
        on_scan=lambda *event: events.append(event),
        decoded=decoded,
    )
    return result, events


@pytest.mark.parametrize("extension, subtype", _CONTAINERS)
def test_the_quality_scan_reads_the_same_from_the_decode_as_from_the_file(
    tmp_path, extension, subtype
):
    rng = np.random.default_rng(len(subtype))
    for channels in (1, 2, 3):
        for frames in (1, 5000, 16384, 16385, 50003):
            for kind in ("full", "padded", "silent", "offset"):
                path = tmp_path / f"q{channels}_{frames}_{kind}.{extension}"
                sf.write(path, _audio(rng, frames, channels, kind), 44100, subtype=subtype)
                from_file, from_file_events = _scan(path, None)
                decoded, _rate = AudioCache(path).get_full_audio()
                from_decode, from_decode_events = _scan(path, decoded)
                case = (channels, frames, kind)
                assert from_file is not None, case
                assert repr(from_decode) == repr(from_file), case
                assert from_decode_events == from_file_events, case


@pytest.mark.parametrize("extension, subtype", _CONTAINERS)
def test_the_flac_size_is_the_same_from_the_decode_as_from_the_file(tmp_path, extension, subtype):
    rng = np.random.default_rng(len(extension))
    for channels in (1, 2):
        for frames in (1, 4000, (1 << 16) + 77):
            t = np.arange(frames)[:, None] / 44100
            x = 0.5 * np.sin(2 * np.pi * 440 * t * (1 + np.arange(channels)))
            x = x + 0.2 * rng.uniform(-1, 1, (frames, channels))
            path = tmp_path / f"s{channels}_{frames}.{extension}"
            sf.write(path, x, 44100, subtype=subtype)
            decoded, _rate = AudioCache(path).get_full_audio()
            from_file = flac_equivalent_size(path)
            assert from_file, (channels, frames)
            assert flac_equivalent_size(path, decoded) == from_file, (channels, frames)


@pytest.mark.parametrize("bits", [8, 16, 24])
def test_pcm_bytes_are_the_low_bytes_of_each_sample(bits):
    rng = np.random.default_rng(bits)
    chunk = rng.uniform(-1, 1, (5000, 2))
    chunk[:3] = [[-1.0, -1.0], [0.999, -0.999], [0.0, 0.0]]
    chunk = np.rint(chunk * (1 << (bits - 1))).clip(-(1 << (bits - 1)), (1 << (bits - 1)) - 1)
    chunk = chunk / (1 << (bits - 1))
    ints = np.rint(chunk * float(1 << (bits - 1))).astype("<i4")
    expected = ints.reshape(-1, 1).view(np.uint8)[:, : bits // 8].tobytes()
    assert _pcm_bytes(chunk, bits) == expected


def test_the_cassette_segment_is_the_one_the_file_gives(tmp_path):
    rng = np.random.default_rng(2)
    path = tmp_path / "c.flac"
    sf.write(path, rng.uniform(-1, 1, (44100 * 3 + 123, 2)), 44100, subtype="PCM_16")
    info = sf.info(path)
    whole, _rate = sf.read(path, always_2d=True)
    for start_sec, duration_sec in ((0.0, 1.0), (1.25, 1.5), (2.5, 30.0)):
        start = int(start_sec * info.samplerate)
        with sf.SoundFile(path) as handle:
            handle.seek(start)
            expected = handle.read(int(duration_sec * info.samplerate), always_2d=True)
        got = _segment_in_memory(whole, info, start_sec, duration_sec)
        assert got is not None
        np.testing.assert_array_equal(got, expected, strict=True)
    # Anything but the whole file at the dtype it is read at is refused.
    assert _segment_in_memory(whole[:-1], info, 0.0, 1.0) is None
    assert _segment_in_memory(whole.astype(np.float32), info, 0.0, 1.0) is None
    assert _segment_in_memory(whole[:, 0], info, 0.0, 1.0) is None
    assert _segment_in_memory(None, info, 0.0, 1.0) is None
    assert _segment_in_memory(whole, SimpleNamespace(frames=1, channels=2), 0.0, 1.0) is None
