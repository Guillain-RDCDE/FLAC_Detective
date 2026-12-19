"""The main FLAC Detective window: pick → scan → triage table → per-file detail.

A thin Qt shell over the analysis pipeline. All heavy lifting happens in
:class:`flac_detective.gui.worker.AnalysisWorker`; this module is layout, the
results table, the detail card, and report export via the existing reporters.

The look is driven by :mod:`flac_detective.gui.style` — light, calm, spacious.
"""

from __future__ import annotations

import os
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..__version__ import __version__
from ..analysis.audio_formats import (
    NATIVE_SUFFIXES,
    PROBE_SUFFIXES,
    discover_audio_files,
    is_analysable_lossless,
)
from ..cli.discovery import create_non_flac_result
from ..presentation import plain_explanation, verdict_plain
from ..reporting.common import MD5_MISMATCH_ADVICE, md5_mismatch
from ..reporting.evidence import deciding_evidence
from ..update_check import OPT_OUT_ENV
from ..updater import consume_install_report
from . import style

if TYPE_CHECKING:  # imported lazily at runtime (heavy scipy / matplotlib imports)
    from .spectrum_view import SpectrumView
    from .worker import AnalysisWorker, UpdateCheckWorker, UpdateInstallWorker

# NOTE: the heavy modules — the analysis stack (scipy, ~4.5s) via .worker, the
# plotting (matplotlib, ~1.5s) via .spectrum_view, and the reporters — are
# imported lazily, inside the methods that first need them. This keeps the
# window itself near-instant to show; the cost is paid on first analyse/select,
# where a short wait reads as work, not as a slow launch.

# Extensions the GUI accepts as a dropped/selected FILE: the native formats and
# every probe-able container (a lossy one is then reported, not analysed). The
# same sets the CLI reads, so the two front ends cannot drift apart.
_AUDIO_GLOB_EXTS = tuple(sorted(NATIVE_SUFFIXES | PROBE_SUFFIXES))

# The STREAMINFO MD5 check, beside the verdict (analysis/integrity.py).
_MD5_LABEL = {
    "verified": "Verified",
    "mismatch": "Mismatch — damaged copy",
    "not_set": "Not set by the encoder",
    "not_checked": "Not checked",
}

_HIRES_LABEL = {
    "UPSAMPLED": "Upsampled",
    "PADDED_DEPTH": "Padded depth",
    "UPSAMPLED_AND_PADDED": "Upsampled + padded",
    "GENUINE_HIRES": "Genuine hi-res",
    "NOT_HIRES": "—",
    "UNKNOWN": "—",
    "": "—",
}

# A deliberately lean triage table — the technical numbers live in the detail
# card on the right, not repeated as columns here.
_COLUMNS = ["Verdict", "File", "Score", "Hi-Res"]
_COL_VERDICT, _COL_FILE, _COL_SCORE, _COL_HIRES = 0, 1, 2, 3


def _num_item(value: float) -> QTableWidgetItem:
    """A right-aligned table item that sorts numerically, not lexically."""
    item = QTableWidgetItem()
    item.setData(Qt.ItemDataRole.DisplayRole, value)
    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    item.setForeground(QColor(style.TEXT_SECONDARY))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


def _text_item(text: str, *, secondary: bool = False) -> QTableWidgetItem:
    """A non-editable text table item."""
    item = QTableWidgetItem(text)
    if secondary:
        item.setForeground(QColor(style.TEXT_SECONDARY))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


class MainWindow(QMainWindow):
    """Top-level window: target picker, progress, results table, detail card."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FLAC Detective")
        self.resize(1180, 760)
        self.setMinimumSize(900, 560)
        self.setAcceptDrops(True)

        self._targets: list[Path] = []
        self._results: list[dict[str, Any]] = []
        self._worker: AnalysisWorker | None = None
        self._advanced = False  # easy mode by default — hide the plumbing
        self._selected: dict[str, Any] | None = None

        self._build_ui()
        self._set_running(False)
        self._show_empty_detail()
        self._apply_mode()

        # One small request to PyPI, once a day, off the UI thread; the header
        # gets a link if there is a newer release and nothing happens otherwise.
        # Not even started when the user opted out (FLAC_DETECTIVE_NO_UPDATE_CHECK),
        # which is also how the test suite keeps a thread out of its windows.
        self._update_worker: UpdateCheckWorker | None = None
        self._install_worker: UpdateInstallWorker | None = None
        self._latest_version = ""
        # A deferred (Windows) install from last time left its result: show it once.
        report = consume_install_report()
        if report:
            self._summary_label.setText(str(report.get("message", "")))
        if not os.environ.get(OPT_OUT_ENV, "").strip():
            from .worker import UpdateCheckWorker as _Worker

            self._update_worker = _Worker(self)
            self._update_worker.notice.connect(self._on_update_notice)
            self._update_worker.start()

    def closeEvent(self, event) -> None:
        """Let the update threads finish before Qt tears them down with the window."""
        worker = self._update_worker
        if worker is not None and worker.isRunning():
            worker.wait(3000)
        installer = self._install_worker
        if installer is not None and installer.isRunning():
            # pip is mid-flight: give it the time it needs rather than kill it.
            installer.wait(15 * 60 * 1000)
        super().closeEvent(event)

    def _on_update_notice(self, text: str) -> None:
        latest = text.split("available: ", 1)[-1].split(" ", 1)[0]
        self._latest_version = latest
        self._update_label.setText(
            f'<a href="https://pypi.org/project/flac-detective/" '
            f'style="color:{style.ACCENT}">Update available: v{latest}</a>'
        )
        self._update_label.setToolTip(text)
        self._update_label.show()
        self._update_button.setText(f"Install v{latest}")
        self._update_button.show()

    # ------------------------------------------------------------ update install
    def _confirm_install(self) -> bool:
        """Ask before touching the install; a test overrides this."""
        from ..updater import install_method, manual_hint, upgrade_command

        method = install_method()
        command = upgrade_command(method, target=self._latest_version or None)
        if command is None:
            QMessageBox.information(
                self,
                "Update",
                "This copy is not updated from inside the app.\n\nTo update: "
                + manual_hint(method),
            )
            return False
        answer = QMessageBox.question(
            self,
            "Install the update?",
            f"Install FLAC Detective v{self._latest_version} now?\n\n"
            f"This runs:  {' '.join(command)}\n\n"
            "The app keeps working during the install; restart it afterwards to use "
            "the new version.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return bool(answer == QMessageBox.StandardButton.Yes)

    def _start_install(self) -> None:
        if self._install_worker is not None and self._install_worker.isRunning():
            return
        if not self._confirm_install():
            return
        from .worker import UpdateInstallWorker

        self._update_button.setEnabled(False)
        self._update_button.setText("Installing…")
        self._summary_label.setText("Installing the update…")
        self._install_worker = UpdateInstallWorker(self, target=self._latest_version)
        self._install_worker.line.connect(self._on_install_line)
        self._install_worker.done.connect(self._on_install_done)
        self._install_worker.start()

    def _on_install_line(self, line: str) -> None:
        if line.strip():
            self._summary_label.setText(f"Installing the update… {line.strip()[:120]}")

    def _on_install_done(self, ok: bool, deferred: bool, message: str) -> None:
        self._summary_label.setText(message)
        if deferred:
            # Windows: pip runs once the app has exited. Offer to exit now.
            self._update_button.setText("Installs when the app closes")
            self._update_button.setEnabled(False)
            answer = QMessageBox.question(
                self,
                "Close to install",
                message + "\n\nClose FLAC Detective now so the update can install?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.close()
            return
        if ok:
            self._update_button.setText("Installed — restart the app")
            self._update_button.setEnabled(False)
            QMessageBox.information(self, "Update installed", message)
        else:
            self._update_button.setText(f"Install v{self._latest_version}")
            self._update_button.setEnabled(True)
            QMessageBox.warning(self, "Update not installed", message)

    # ---------------------------------------------------------------- UI build
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        root.addLayout(self._build_header())
        root.addLayout(self._build_toolbar())

        # Drop / status hint + thin progress bar.
        self._target_label = QLabel("Drop a folder or audio files here, or use the buttons above.")
        self._target_label.setObjectName("secondary")
        root.addWidget(self._target_label)

        self._progress = QProgressBar()
        self._progress.setTextVisible(False)
        root.addWidget(self._progress)

        # Main split: results table | detail card.
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(14)
        splitter.addWidget(self._build_table())
        splitter.addWidget(self._build_detail())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([680, 460])
        root.addWidget(splitter, stretch=1)

        self._summary_label = QLabel("")
        self._summary_label.setObjectName("summary")
        root.addWidget(self._summary_label)

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        title = QLabel("FLAC Detective")
        title.setObjectName("title")
        version = QLabel(f"v{__version__}")
        version.setObjectName("secondary")
        header.addWidget(title)
        header.addWidget(version)
        # Hidden until the update check (see __init__) finds a newer release.
        self._update_label = QLabel("")
        self._update_label.setObjectName("secondary")
        self._update_label.setTextFormat(Qt.TextFormat.RichText)
        self._update_label.setOpenExternalLinks(True)
        self._update_label.hide()
        header.addWidget(self._update_label)
        # Installs the update from inside the app (pip or pipx, see updater.py);
        # hidden with the label, confirmed by a dialog before anything runs.
        self._update_button = QPushButton("Install update")
        self._update_button.setObjectName("secondary")
        self._update_button.clicked.connect(self._start_install)
        self._update_button.hide()
        header.addWidget(self._update_button)
        header.addStretch(1)
        return header

    def _build_toolbar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(10)

        self._pick_folder_btn = QPushButton("Choose folder…")
        self._pick_folder_btn.clicked.connect(self._choose_folder)
        self._pick_files_btn = QPushButton("Choose files…")
        self._pick_files_btn.clicked.connect(self._choose_files)
        bar.addWidget(self._pick_folder_btn)
        bar.addWidget(self._pick_files_btn)

        bar.addSpacing(8)
        sample_lbl = QLabel("Sample")
        sample_lbl.setObjectName("secondary")
        bar.addWidget(sample_lbl)
        self._duration_spin = QDoubleSpinBox()
        self._duration_spin.setRange(5.0, 120.0)
        self._duration_spin.setValue(30.0)
        self._duration_spin.setSuffix(" s")
        # Not "higher = more robust": that claim was measured false on 2026-09-07
        # (issue #8). A longer sample reads more of the track, not the same audio
        # better, and a verdict that changes with this number is sitting on a
        # reading boundary. Every published accuracy figure was taken at 30 s.
        self._duration_spin.setToolTip(
            "Seconds of audio read per window (three windows per file). "
            "Every published figure was measured at 30 s. A longer sample reads "
            "different audio, not the same audio better: if a verdict changes "
            "with this number, the reading sits on a boundary."
        )
        bar.addWidget(self._duration_spin)

        self._deep_check = QCheckBox("Deep scan")
        self._deep_check.setToolTip(
            "This is not an on/off switch for the ML rule (Rule 12, the CNN). With "
            "the [ml] extra installed, the CNN always runs on files the fast rules "
            "leave in doubt. Deep scan extends it to the files they clear at once, "
            "which is where high-bitrate MP3 and Apple AAC transcodes hide "
            "(a normal scan already reads ffmpeg AAC, Vorbis, Opus and HE-AAC v2). Slower."
        )
        bar.addWidget(self._deep_check)

        self._advanced_check = QCheckBox("Advanced")
        self._advanced_check.setToolTip(
            "Show the plumbing: numeric scores, sample rate / bit depth / cutoff, and the "
            "per-rule reasoning. Off = plain-language verdicts and actions."
        )
        self._advanced_check.toggled.connect(self._on_advanced_toggled)
        bar.addWidget(self._advanced_check)

        bar.addStretch(1)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("danger")
        self._cancel_btn.clicked.connect(self._cancel_analysis)
        self._export_btn = QPushButton("Export…")
        self._export_btn.clicked.connect(self._export_report)
        self._analyse_btn = QPushButton("Analyse")
        self._analyse_btn.setObjectName("primary")
        self._analyse_btn.clicked.connect(self._start_analysis)
        bar.addWidget(self._cancel_btn)
        bar.addWidget(self._export_btn)
        bar.addWidget(self._analyse_btn)
        return bar

    def _build_table(self) -> QWidget:
        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setSortingEnabled(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(40)
        self._table.itemSelectionChanged.connect(self._on_row_selected)

        header = self._table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(_COL_VERDICT, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(_COL_FILE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(_COL_SCORE, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(_COL_HIRES, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setColumnWidth(_COL_SCORE, 80)
        # Worst offenders first; the user can re-sort by clicking any header.
        self._table.sortByColumn(_COL_SCORE, Qt.SortOrder.DescendingOrder)
        return self._table

    def _build_detail(self) -> QWidget:
        """The right-hand card: a stacked empty-state / file-detail view."""
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumWidth(360)
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)

        self._detail_stack = QStackedWidget()
        outer.addWidget(self._detail_stack)

        # --- empty state ---------------------------------------------------
        empty = QWidget()
        empty_l = QVBoxLayout(empty)
        empty_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph = QLabel("🔎")
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph.setStyleSheet("font-size: 40px;")
        hint = QLabel("Select a file")
        hint.setObjectName("title")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Its verdict, metadata and spectrum appear here.")
        sub.setObjectName("secondary")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_l.addWidget(glyph)
        empty_l.addSpacing(6)
        empty_l.addWidget(hint)
        empty_l.addWidget(sub)
        self._detail_stack.addWidget(empty)

        # --- populated detail (scrollable) --------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        d = QVBoxLayout(body)
        d.setContentsMargins(20, 20, 20, 20)
        d.setSpacing(12)

        self._detail_name = QLabel("")
        self._detail_name.setObjectName("title")
        self._detail_name.setWordWrap(True)
        d.addWidget(self._detail_name)

        self._detail_path = QLabel("")
        self._detail_path.setObjectName("secondary")
        self._detail_path.setWordWrap(True)
        d.addWidget(self._detail_path)

        self._verdict_pill = QLabel("")
        self._verdict_pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        d.addWidget(self._verdict_pill)

        # metadata grid
        self._meta_grid = QGridLayout()
        self._meta_grid.setHorizontalSpacing(18)
        self._meta_grid.setVerticalSpacing(8)
        self._meta_grid.setColumnStretch(1, 1)
        d.addLayout(self._meta_grid)

        d.addSpacing(4)
        spectrum_lbl = QLabel("SPECTRUM")
        spectrum_lbl.setObjectName("sectionLabel")
        d.addWidget(spectrum_lbl)
        # The matplotlib-backed SpectrumView is created lazily on first file
        # selection (see _populate_detail) so launch never pays the import.
        self._spectrum: SpectrumView | None = None
        self._spectrum_holder = QVBoxLayout()
        self._spectrum_holder.setContentsMargins(0, 0, 0, 0)
        d.addLayout(self._spectrum_holder)

        reasons_lbl = QLabel("WHY")
        reasons_lbl.setObjectName("sectionLabel")
        d.addWidget(reasons_lbl)
        self._reasons = QTextEdit()
        self._reasons.setReadOnly(True)
        self._reasons.setFrameShape(QFrame.Shape.NoFrame)
        d.addWidget(self._reasons)

        d.addStretch(1)
        scroll.setWidget(body)
        self._detail_stack.addWidget(scroll)
        return card

    def _show_empty_detail(self) -> None:
        self._detail_stack.setCurrentIndex(0)

    # ------------------------------------------------------------ drag & drop
    def dragEnterEvent(self, event) -> None:
        """Accept drags that carry file/folder URLs."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        """Set dropped folders/files as the scan targets."""
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()]
        paths = [p for p in paths if p.exists()]
        if paths:
            self._set_targets(paths)

    # ------------------------------------------------------------- target pick
    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder to scan")
        if folder:
            self._set_targets([Path(folder)])

    def _choose_files(self) -> None:
        audio_filter = "Audio (" + " ".join(f"*{ext}" for ext in _AUDIO_GLOB_EXTS) + ")"
        files, _ = QFileDialog.getOpenFileNames(
            self, "Choose audio files", "", f"{audio_filter};;All files (*)"
        )
        if files:
            self._set_targets([Path(f) for f in files])

    def scan_now(self, paths: list[Path]) -> None:
        """Set the targets and start at once (paths given on the command line,
        e.g. by the Explorer right-click entry)."""
        paths = [p for p in paths if p.exists()]
        if paths:
            self._set_targets(paths)
            self._start_analysis()

    def _set_targets(self, paths: list[Path]) -> None:
        self._targets = paths
        if len(paths) == 1 and paths[0].is_dir():
            self._target_label.setText(f"Target:  {paths[0]}")
        else:
            self._target_label.setText(f"Target:  {len(paths)} item(s) selected")

    def _collect_files(self) -> list[Path]:
        """Expand the chosen targets into a flat list of analysable audio files."""
        files: list[Path] = []
        for target in self._targets:
            if target.is_file():
                if target.suffix.lower() in _AUDIO_GLOB_EXTS:
                    files.append(target)
            elif target.is_dir():
                # One walk, every format the CLI would take from the same folder
                # (an .aiff or a Matroska preservation master included), and the
                # lossy files after them so they are reported as rejects.
                analysable, rejects = discover_audio_files(target)
                files.extend(analysable)
                files.extend(rejects)
        # De-duplicate, preserve order.
        seen, unique = set(), []
        for f in files:
            key = str(f).lower()
            if key not in seen:
                seen.add(key)
                unique.append(f)
        return unique

    # --------------------------------------------------------------- analysis
    def _start_analysis(self) -> None:
        if self._worker is not None:
            return
        files = self._collect_files()
        if not files:
            QMessageBox.information(self, "Nothing to analyse", "No audio files in the selection.")
            return

        # The same decision per file as the CLI's: a lossless source is
        # analysed, a lossy one is reported as NON_FLAC. Until v2.0 the rejects
        # of a folder walk were handed to the analyzer, which read an MP3 as a
        # corrupt lossless file instead of saying what it was.
        analysable = [f for f in files if is_analysable_lossless(f)]
        rejects = [f for f in files if f not in analysable]
        self._scan_counts = (len(analysable), len(rejects))

        self._results.clear()
        self._table.setRowCount(0)
        self._show_empty_detail()
        self._summary_label.setText("")
        self._progress.setRange(0, len(analysable))
        self._progress.setValue(0)
        for reject in rejects:
            self._on_result(create_non_flac_result(reject))

        from .worker import AnalysisWorker  # heavy (scipy) — imported on first run

        self._worker = AnalysisWorker(
            analysable, self._duration_spin.value(), self._deep_check.isChecked()
        )
        self._worker.result.connect(self._on_result)
        self._worker.progress.connect(self._on_progress)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_ok.connect(self._on_finished)
        self._set_running(True)
        self._worker.start()

    def _cancel_analysis(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self._target_label.setText("Cancelling… (finishing in-flight files)")

    def _on_progress(self, done: int, total: int) -> None:
        self._progress.setValue(done)
        self._target_label.setText(f"Analysing…  {done} / {total} files")

    def _on_result(self, result: dict[str, Any]) -> None:
        self._results.append(result)
        self._append_row(result)

    def _on_failed(self, message: str) -> None:
        QMessageBox.critical(self, "Analysis failed", message)
        self._teardown_worker()

    def _on_finished(self, cancelled: bool) -> None:
        self._update_summary(cancelled)
        self._teardown_worker()

    def _teardown_worker(self) -> None:
        if self._worker is not None:
            self._worker.wait()
            self._worker = None
        self._set_running(False)

    def _set_running(self, running: bool) -> None:
        self._analyse_btn.setEnabled(not running)
        self._cancel_btn.setVisible(running)
        self._pick_folder_btn.setEnabled(not running)
        self._pick_files_btn.setEnabled(not running)
        self._export_btn.setEnabled(not running and bool(self._results))

    # ------------------------------------------------------------ easy/advanced
    def _on_advanced_toggled(self, checked: bool) -> None:
        self._advanced = checked
        self._apply_mode()

    def _apply_mode(self) -> None:
        """Show/hide the plumbing for the current Easy/Advanced setting."""
        # The numeric Score column is plumbing — hidden in easy mode.
        self._table.setColumnHidden(_COL_SCORE, not self._advanced)
        # Re-render the open detail card so the pill/meta/reasons follow the mode.
        if self._selected is not None:
            self._populate_detail(self._selected)

    # ------------------------------------------------------------ table & view
    def _append_row(self, r: dict[str, Any]) -> None:
        verdict = r.get("verdict", "ERROR")
        text_colour, pill_bg, label = style.verdict_theme(verdict)
        was_sorting = self._table.isSortingEnabled()
        self._table.setSortingEnabled(False)  # avoid re-sort mid-insert shuffling rows

        row = self._table.rowCount()
        self._table.insertRow(row)

        hires = r.get("hires_verdict", "")

        verdict_item = _text_item(label)
        verdict_item.setForeground(QColor(text_colour))
        verdict_item.setBackground(QColor(pill_bg))
        font = verdict_item.font()
        font.setWeight(font.Weight.DemiBold)
        verdict_item.setFont(font)

        file_item = _text_item(r.get("filename", ""))
        file_item.setData(Qt.ItemDataRole.UserRole, r)  # stash result for selection

        cells = {
            _COL_VERDICT: verdict_item,
            _COL_FILE: file_item,
            # A missing score is not 0. 0 is AUTHENTIC, the most reassuring value in
            # the table, so `or 0` displayed an absence as a clean bill of health.
            _COL_SCORE: (
                _num_item(int(r["score"])) if r.get("score") is not None else QTableWidgetItem("—")
            ),
            _COL_HIRES: _text_item(_HIRES_LABEL.get(hires, hires), secondary=True),
        }
        for col, item in cells.items():
            self._table.setItem(row, col, item)

        self._table.setSortingEnabled(was_sorting)

    def _on_row_selected(self) -> None:
        items = self._table.selectedItems()
        if not items:
            return
        file_cell = self._table.item(items[0].row(), _COL_FILE)
        result = file_cell.data(Qt.ItemDataRole.UserRole) if file_cell is not None else None
        if not result:
            return
        self._populate_detail(result)

    # --------------------------------------------------------------- detail
    def _populate_detail(self, r: dict[str, Any]) -> None:
        self._selected = r
        verdict = r.get("verdict", "")
        text_colour, pill_bg, label = style.verdict_theme(verdict)

        self._detail_name.setText(r.get("filename", ""))
        filepath = str(r.get("filepath", ""))
        self._detail_path.setText(str(Path(filepath).parent) if filepath else "")

        # Easy mode hides the 0-150 score; advanced shows it.
        pill_text = (
            f"  {label}  ·  score {r.get('score', 0)}/150  " if self._advanced else f"  {label}  "
        )
        self._verdict_pill.setText(pill_text)
        self._verdict_pill.setStyleSheet(
            f"background: {pill_bg}; color: {text_colour}; font-size: 15px;"
            f" font-weight: 700; border-radius: 13px; padding: 6px 4px;"
        )

        self._fill_meta(r)

        if self._spectrum is None:  # first selection pays the matplotlib import
            from .spectrum_view import SpectrumView

            self._spectrum = SpectrumView()
            self._spectrum.setMinimumHeight(200)
            self._spectrum_holder.addWidget(self._spectrum)
        self._spectrum.clear("Loading spectrum…")
        self._spectrum.show_file(r)

        self._reasons.setHtml(self._reasons_html(r))
        self._detail_stack.setCurrentIndex(1)

    def _fill_meta(self, r: dict[str, Any]) -> None:
        while self._meta_grid.count():
            item = self._meta_grid.takeAt(0)
            w = item.widget() if item is not None else None
            if w is not None:
                w.deleteLater()

        # Sample rate / bit depth / cutoff are plumbing — only in advanced mode.
        if not self._advanced:
            return

        sr = r.get("sample_rate")
        depth = r.get("bit_depth")
        cutoff = r.get("cutoff_freq")
        hires = r.get("hires_verdict", "")
        fields = [
            ("Sample rate", f"{sr / 1000:.1f} kHz" if sr else "—"),
            ("Bit depth", f"{depth}-bit" if depth else "—"),
            (
                "Cutoff",
                f"{cutoff / 1000:.1f} kHz" if isinstance(cutoff, (int, float)) and cutoff else "—",
            ),
            ("Hi-res", _HIRES_LABEL.get(hires, hires) or "—"),
            ("MD5", _MD5_LABEL.get(r.get("md5_check", ""), "—")),
        ]
        for i, (name, value) in enumerate(fields):
            row, col = divmod(i, 2)
            name_lbl = QLabel(name)
            name_lbl.setObjectName("fieldLabel")
            value_lbl = QLabel(value)
            value_lbl.setObjectName("fieldValue")
            cell = QVBoxLayout()
            cell.setSpacing(1)
            cell.addWidget(name_lbl)
            cell.addWidget(value_lbl)
            wrapper = QWidget()
            wrapper.setLayout(cell)
            self._meta_grid.addWidget(wrapper, row, col)

    def _reasons_html(self, r: dict[str, Any]) -> str:
        # Easy mode: one plain-language paragraph + the recommended action — no
        # rule codes, points or per-rule bullets.
        damaged = (
            f"<p style='margin:0 0 10px 0; color:{style.ACCENT}; font-weight:600;'>"
            f"{escape(MD5_MISMATCH_ADVICE)}</p>"
            if md5_mismatch(r)
            else ""
        )
        if not self._advanced:
            explanation = plain_explanation(r) or "No anomaly detected."
            _icon, _label, action = verdict_plain(r.get("verdict", ""))
            html = damaged + f"<p style='margin:0 0 10px 0;'>{explanation}</p>"
            if action:
                html += (
                    f"<p style='margin:0; color:{style.ACCENT}; font-weight:600;'>→ {action}</p>"
                )
            return html

        # Advanced mode: which rule decided and on how many witnesses, then the
        # hi-res note (if any), then the per-rule reasoning bullets.
        #
        # The "why" line came first to the text report (1.13.11, issue #7) and
        # only here in 1.13.13, after issue #8's reporter looked at a `Fake 63`
        # in this panel and had no way to see that one spectral reading was the
        # whole case. The bullets below list every rule that spoke; this line
        # says which ones carried the verdict, and whether they are independent.
        parts = [damaged] if damaged else []
        why = deciding_evidence(r)
        if why:
            parts.append(f"<p style='margin:0 0 10px 0;'><b>Why:</b> {escape(why)}</p>")
        hires = r.get("hires_verdict", "")
        if hires and hires not in ("NOT_HIRES", "UNKNOWN") and r.get("hires_reason"):
            parts.append(
                f"<p style='margin:0 0 10px 0; color:{style.TEXT_SECONDARY};'>"
                f"<i>{r['hires_reason']}</i></p>"
            )
        reason = str(r.get("reason", "") or "No anomaly detected.")
        bullets = "".join(
            f"<li style='margin-bottom:5px;'>{part.strip()}</li>"
            for part in reason.split(" | ")
            if part.strip()
        )
        parts.append(f"<ul style='margin:0; padding-left:18px;'>{bullets}</ul>")
        return "".join(parts)

    def _update_summary(self, cancelled: bool) -> None:
        n = len(self._results)
        fakes = sum(1 for r in self._results if r.get("verdict") == "FAKE_CERTAIN")
        suspicious = sum(1 for r in self._results if r.get("verdict") == "SUSPICIOUS")
        fake_hires = sum(
            1
            for r in self._results
            if r.get("hires_verdict") in ("UPSAMPLED", "PADDED_DEPTH", "UPSAMPLED_AND_PADDED")
        )
        damaged = sum(1 for r in self._results if md5_mismatch(r))
        prefix = "Cancelled" if cancelled else "Done"
        self._target_label.setText(f"{prefix} — {n} file(s) analysed.")
        summary = (
            f"{n} analysed   ·   {fakes} fake   ·   {suspicious} suspicious   ·   "
            f"{fake_hires} fake hi-res"
        )
        if damaged:
            summary += f"   ·   {damaged} damaged (MD5)"
        self._summary_label.setText(summary)
        self._export_btn.setEnabled(bool(self._results))

    # --------------------------------------------------------------- export
    def _export_report(self) -> None:
        if not self._results:
            return
        path, selected = QFileDialog.getSaveFileName(
            self,
            "Export report",
            "flac_report.html",
            "HTML report (*.html);;CSV triage (*.csv);;JSON (*.json)",
        )
        if not path:
            return
        out = Path(path)
        from ..reporting import CSVReporter, HTMLReporter  # imported on first export

        try:
            if out.suffix.lower() == ".csv" or "CSV" in selected:
                CSVReporter().generate_report(self._results, out)
            elif out.suffix.lower() == ".json" or "JSON" in selected:
                import json

                from ..cli.output import json_payload

                # The CLI's document, scan_info included, so a GUI export and a
                # `--format json` run read the same to whatever consumes them.
                n_flac, n_rejects = getattr(self, "_scan_counts", (len(self._results), 0))
                payload = json_payload(self._results, list(self._targets), n_flac, n_rejects)
                with open(out, "w", encoding="utf-8") as fh:
                    json.dump(payload, fh, indent=2, ensure_ascii=False, default=str)
            else:
                HTMLReporter().generate_report(self._results, out)
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))
            return
        QMessageBox.information(self, "Exported", f"Report written to:\n{out}")
