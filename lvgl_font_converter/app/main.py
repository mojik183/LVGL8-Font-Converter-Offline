import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QProcess, QProcessEnvironment
from PySide6.QtGui import QFont, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFileDialog, QMessageBox,
    QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QGroupBox,
    QPushButton, QLabel, QLineEdit, QSpinBox, QComboBox, QCheckBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QListWidget,
    QListWidgetItem, QPlainTextEdit, QHeaderView, QAbstractItemView,
    QSplitter, QProgressBar, QStatusBar, QToolButton
)

from font_browser import FontBrowser
from converter import build_command, find_engine, find_node, describe_command


APP_NAME = "LVGL Font Converter"
APP_VERSION = "0.1.0"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1180, 820)
        self.sources = []  # [{"path": str, "ranges": [str]}]
        self.process = None
        self._build_ui()
        self._apply_style()
        self._refresh_source_table()
        self._update_command_preview()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("LVGL Font Converter")
        title.setObjectName("appTitle")
        subtitle = QLabel("Offline desktop font conversion · LVGL 8")
        subtitle.setObjectName("subtitle")
        header.addWidget(title)
        header.addSpacing(12)
        header.addWidget(subtitle)
        header.addStretch()
        self.engine_status = QLabel("Engine: checking…")
        self.engine_status.setObjectName("statusPill")
        header.addWidget(self.engine_status)
        outer.addLayout(header)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)

        self._build_fonts_tab()
        self._build_options_tab()
        self._build_console_tab()

        actions = QHBoxLayout()
        self.command_button = QPushButton("Copy command")
        self.command_button.clicked.connect(self.copy_command)
        self.run_button = QPushButton("Convert")
        self.run_button.setObjectName("primaryButton")
        self.run_button.clicked.connect(self.start_conversion)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_conversion)
        actions.addWidget(self.command_button)
        actions.addStretch()
        actions.addWidget(self.stop_button)
        actions.addWidget(self.run_button)
        outer.addLayout(actions)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready")

        self._connect_option_signals()
        self._check_engine()

    def _build_fonts_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        source_group = QGroupBox("Font sources")
        source_layout = QVBoxLayout(source_group)
        top = QHBoxLayout()
        self.add_font_button = QPushButton("Add font…")
        self.add_font_button.clicked.connect(self.add_fonts)
        self.remove_font_button = QPushButton("Remove selected")
        self.remove_font_button.clicked.connect(self.remove_font)
        top.addWidget(self.add_font_button)
        top.addWidget(self.remove_font_button)
        top.addStretch()
        source_layout.addLayout(top)

        self.source_table = QTableWidget(0, 2)
        self.source_table.setHorizontalHeaderLabels(["Font file", "Selected ranges"])
        self.source_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.source_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.source_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.source_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.source_table.itemSelectionChanged.connect(self._source_changed)
        source_layout.addWidget(self.source_table)
        layout.addWidget(source_group, 1)

        self.browser = FontBrowser()
        self.browser.ranges_added.connect(self.add_ranges_to_selected_source)
        layout.addWidget(self.browser, 2)

        self.tabs.addTab(tab, "Fonts & characters")

    def _build_options_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        basic = QGroupBox("Output settings")
        form = QFormLayout(basic)

        self.size_spin = QSpinBox()
        self.size_spin.setRange(1, 512)
        self.size_spin.setValue(16)
        self.size_spin.setSuffix(" px")
        form.addRow("Font size:", self.size_spin)

        self.bpp_combo = QComboBox()
        self.bpp_combo.addItems(["1", "2", "3", "4"])
        self.bpp_combo.setCurrentText("4")
        form.addRow("Bits per pixel:", self.bpp_combo)

        self.format_combo = QComboBox()
        self.format_combo.addItem("LVGL C source (lvgl)", "lvgl")
        self.format_combo.addItem("Binary font (bin)", "bin")
        self.format_combo.addItem("Glyph dump (dump)", "dump")
        form.addRow("Output format:", self.format_combo)

        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Choose output .c file…")
        output_row = QWidget()
        output_layout = QHBoxLayout(output_row)
        output_layout.setContentsMargins(0, 0, 0, 0)
        output_layout.addWidget(self.output_edit)
        browse_output = QPushButton("Browse…")
        browse_output.clicked.connect(self.choose_output)
        output_layout.addWidget(browse_output)
        form.addRow("Output file:", output_row)

        self.font_name_edit = QLineEdit()
        self.font_name_edit.setPlaceholderText("Defaults to output filename")
        form.addRow("LVGL font variable:", self.font_name_edit)

        self.lv_include_edit = QLineEdit()
        self.lv_include_edit.setPlaceholderText("e.g. lvgl.h")
        form.addRow("LVGL include path:", self.lv_include_edit)

        self.fallback_edit = QLineEdit()
        self.fallback_edit.setPlaceholderText("NULL or another lv_font_t variable")
        form.addRow("Fallback font:", self.fallback_edit)

        self.symbols_edit = QLineEdit()
        self.symbols_edit.setPlaceholderText("Optional literal characters for the last font source")
        form.addRow("Additional symbols (last font):", self.symbols_edit)

        self.align_combo = QComboBox()
        self.align_combo.addItems(["1", "4", "8", "16", "32", "64", "128", "256", "512", "1024"])
        form.addRow("Bitmap alignment:", self.align_combo)

        layout.addWidget(basic)

        flags = QGroupBox("Conversion options")
        grid = QGridLayout(flags)
        self.no_compress = QCheckBox("Disable compression")
        self.no_prefilter = QCheckBox("Disable XOR prefilter")
        self.no_kerning = QCheckBox("Disable kerning")
        self.fast_kern = QCheckBox("Force fast kerning format")
        self.autohint_off = QCheckBox("Disable autohinting")
        self.autohint_strong = QCheckBox("Strong autohinting")
        self.lcd = QCheckBox("LCD horizontal")
        self.lcd_v = QCheckBox("LCD vertical")
        self.color_info = QCheckBox("Use glyph color information")
        self.full_info = QCheckBox("Full debug information")
        self.relative_path = QCheckBox("Relative project paths")
        for i, widget in enumerate([
            self.no_compress, self.no_prefilter, self.no_kerning,
            self.fast_kern, self.autohint_off, self.autohint_strong,
            self.lcd, self.lcd_v, self.color_info, self.full_info,
            self.relative_path
        ]):
            grid.addWidget(widget, i // 2, i % 2)
        layout.addWidget(flags)

        advanced_note = QLabel(
            "Advanced engine arguments are shown in the generated command. "
            "Options that are not applicable to LVGL 8 are intentionally excluded."
        )
        advanced_note.setObjectName("muted")
        advanced_note.setWordWrap(True)
        layout.addWidget(advanced_note)
        layout.addStretch()

        self.tabs.addTab(tab, "Conversion options")

    def _build_console_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Live conversion output"))
        bar.addStretch()
        clear = QPushButton("Clear")
        clear.clicked.connect(lambda: self.console.clear())
        bar.addWidget(clear)
        layout.addLayout(bar)

        self.command_preview = QLineEdit()
        self.command_preview.setReadOnly(True)
        self.command_preview.setPlaceholderText("Generated command will appear here")
        layout.addWidget(QLabel("Command preview"))
        layout.addWidget(self.command_preview)

        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.console.setObjectName("console")
        self.console.setPlaceholderText("Conversion output will appear here…")
        layout.addWidget(self.console, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.tabs.addTab(tab, "Console")

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #f5f6f8; color: #20242a; font-size: 10pt; }
            QGroupBox { background: white; border: 1px solid #dce0e6; border-radius: 7px;
                        margin-top: 10px; padding: 10px; font-weight: 600; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTableWidget {
                background: white; border: 1px solid #d5d9df; border-radius: 5px; padding: 5px;
            }
            QPushButton { background: white; border: 1px solid #cbd1d9; border-radius: 5px;
                          padding: 7px 12px; }
            QPushButton:hover { background: #edf2f8; }
            QPushButton:disabled { color: #9ba2aa; }
            QPushButton#primaryButton { background: #2463a6; color: white; border: none; font-weight: 600; }
            QPushButton#primaryButton:hover { background: #1d548f; }
            QTabWidget::pane { border: 1px solid #dce0e6; background: #fff; border-radius: 6px; }
            QTabBar::tab { background: #e9ecf1; padding: 8px 15px; margin-right: 3px; }
            QTabBar::tab:selected { background: white; }
            QLabel#appTitle { font-size: 18pt; font-weight: 700; }
            QLabel#subtitle, QLabel#muted { color: #6d7682; }
            QLabel#statusPill { background: #e7edf5; border-radius: 10px; padding: 5px 9px; color: #31577d; }
            QPlainTextEdit#console { background: #15191f; color: #d8e0e8; font-family: Consolas, monospace; }
        """)

    def _connect_option_signals(self):
        widgets = [
            self.size_spin, self.bpp_combo, self.format_combo, self.output_edit, self.font_name_edit,
            self.lv_include_edit, self.fallback_edit, self.symbols_edit, self.align_combo,
            self.no_compress, self.no_prefilter, self.no_kerning, self.fast_kern,
            self.autohint_off, self.autohint_strong, self.lcd, self.lcd_v,
            self.color_info, self.full_info, self.relative_path
        ]
        for widget in widgets:
            if isinstance(widget, QLineEdit):
                widget.textChanged.connect(self._update_command_preview)
            elif isinstance(widget, QSpinBox):
                widget.valueChanged.connect(self._update_command_preview)
            elif isinstance(widget, QComboBox):
                widget.currentTextChanged.connect(self._update_command_preview)
            else:
                widget.stateChanged.connect(self._update_command_preview)

    def _check_engine(self):
        engine = find_engine()
        node = find_node()
        if engine and node:
            self.engine_status.setText("Engine: ready")
            self.engine_status.setStyleSheet("background:#e4f4e8;color:#216b37;padding:5px 9px;border-radius:10px;")
        else:
            self.engine_status.setText("Engine: not installed")
            self.engine_status.setToolTip("Run setup_engine.bat and install Node.js, or bundle node.exe.")
            self.engine_status.setStyleSheet("background:#fff1dc;color:#86540b;padding:5px 9px;border-radius:10px;")

    def add_fonts(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select font files", "", "Font files (*.ttf *.otf *.woff *.woff2);;All files (*.*)"
        )
        for path in paths:
            if not any(s["path"] == path for s in self.sources):
                self.sources.append({"path": path, "ranges": []})
        self._refresh_source_table()
        if self.sources:
            self.source_table.selectRow(len(self.sources) - 1)
        self._update_command_preview()

    def remove_font(self):
        row = self.source_table.currentRow()
        if 0 <= row < len(self.sources):
            del self.sources[row]
            self._refresh_source_table()
            self._update_command_preview()

    def _refresh_source_table(self):
        self.source_table.setRowCount(len(self.sources))
        for row, source in enumerate(self.sources):
            self.source_table.setItem(row, 0, QTableWidgetItem(source["path"]))
            ranges = ", ".join(source["ranges"]) if source["ranges"] else "(no ranges selected)"
            self.source_table.setItem(row, 1, QTableWidgetItem(ranges))
        if self.sources and self.source_table.currentRow() < 0:
            self.source_table.selectRow(0)

    def _source_changed(self):
        row = self.source_table.currentRow()
        if 0 <= row < len(self.sources):
            self.browser.load_font(self.sources[row]["path"])

    def add_ranges_to_selected_source(self, ranges):
        row = self.source_table.currentRow()
        if row < 0 or row >= len(self.sources):
            QMessageBox.information(self, "Select a font", "Add and select a font source first.")
            return
        for value in ranges:
            if value not in self.sources[row]["ranges"]:
                self.sources[row]["ranges"].append(value)
        self._refresh_source_table()
        self.source_table.selectRow(row)
        self._update_command_preview()
        self.statusBar().showMessage(f"Added {len(ranges)} range(s) to selected font.", 4000)

    def choose_output(self):
        output_format = self.format_combo.currentData()
        if output_format == "dump":
            path = QFileDialog.getExistingDirectory(self, "Choose glyph dump directory")
        else:
            filter_text = "C source (*.c)" if output_format == "lvgl" else "Binary font (*.bin)"
            path, _ = QFileDialog.getSaveFileName(self, "Save font output", "", filter_text)
            if path:
                extension = ".c" if output_format == "lvgl" else ".bin"
                if not path.lower().endswith(extension):
                    path += extension
        if path:
            self.output_edit.setText(path)

    def _options(self):
        return {
            "size": self.size_spin.value(),
            "bpp": int(self.bpp_combo.currentText()),
            "format": self.format_combo.currentData(),
            "output": self.output_edit.text().strip(),
            "font_name": self.font_name_edit.text().strip(),
            "lv_include": self.lv_include_edit.text().strip(),
            "fallback": self.fallback_edit.text().strip(),
            "symbols": self.symbols_edit.text(),
            "align": int(self.align_combo.currentText()),
            "no_compress": self.no_compress.isChecked(),
            "no_prefilter": self.no_prefilter.isChecked(),
            "no_kerning": self.no_kerning.isChecked(),
            "fast_kern": self.fast_kern.isChecked(),
            "autohint_off": self.autohint_off.isChecked(),
            "autohint_strong": self.autohint_strong.isChecked(),
            "lcd": self.lcd.isChecked(),
            "lcd_v": self.lcd_v.isChecked(),
            "color_info": self.color_info.isChecked(),
            "full_info": self.full_info.isChecked(),
            "relative_path": self.relative_path.isChecked(),
        }

    def _update_command_preview(self):
        try:
            args = build_command(self.sources, self._options(), validate=False)
            node = find_node() or "node"
            script = find_engine() or "lv_font_conv.js"
            self.command_preview.setText(describe_command(node, script, args))
        except Exception as exc:
            self.command_preview.setText(f"Command preview unavailable: {exc}")

    def copy_command(self):
        QApplication.clipboard().setText(self.command_preview.text())
        self.statusBar().showMessage("Command copied.", 3000)

    def start_conversion(self):
        if self.process and self.process.state() != QProcess.NotRunning:
            return
        if not self.sources:
            QMessageBox.warning(self, "No font", "Add at least one font file.")
            return
        if not self.output_edit.text().strip():
            QMessageBox.warning(self, "No output", "Choose an output .c file.")
            return
        if any(not s["ranges"] for s in self.sources):
            QMessageBox.warning(self, "Missing ranges", "Every font source needs at least one character range.")
            return
        engine, node = find_engine(), find_node()
        if not engine or not node:
            QMessageBox.critical(
                self, "Conversion engine not found",
                "Install Node.js and run setup_engine.bat in the project folder. "
                "See README.md for offline packaging instructions."
            )
            return
        try:
            args = build_command(self.sources, self._options(), validate=True)
        except Exception as exc:
            QMessageBox.warning(self, "Invalid settings", str(exc))
            return

        output_path = Path(self.output_edit.text()).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        self.console.appendPlainText("$ " + describe_command(node, engine, args))
        self.console.appendPlainText("")
        self.tabs.setCurrentWidget(self.tabs.widget(2))
        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("DEBUG", "*")
        self.process.setProcessEnvironment(env)
        self.process.setProgram(node)
        self.process.setArguments([engine] + args)
        self.process.setWorkingDirectory(str(Path(engine).parent))
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)
        self.run_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.progress.setVisible(True)
        self.statusBar().showMessage("Converting…")
        self.process.start()

    def _read_stdout(self):
        if self.process:
            data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
            if data:
                self.console.moveCursor(self.console.textCursor().End)
                self.console.insertPlainText(data)
                self.console.ensureCursorVisible()

    def _read_stderr(self):
        if self.process:
            data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
            if data:
                self.console.moveCursor(self.console.textCursor().End)
                self.console.insertPlainText(data)
                self.console.ensureCursorVisible()

    def _process_finished(self, exit_code, exit_status):
        self._read_stdout()
        self._read_stderr()
        self.run_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.progress.setVisible(False)
        if exit_code == 0:
            self.console.appendPlainText("\n[Finished successfully]")
            self.statusBar().showMessage("Conversion completed.", 8000)
        else:
            self.console.appendPlainText(f"\n[Conversion failed: exit code {exit_code}]")
            self.statusBar().showMessage(f"Conversion failed (exit code {exit_code}).", 8000)

    def _process_error(self, error):
        self.console.appendPlainText(f"\n[Process error] {self.process.errorString()}")
        self.run_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.progress.setVisible(False)

    def stop_conversion(self):
        if self.process and self.process.state() != QProcess.NotRunning:
            self.process.kill()
            self.console.appendPlainText("\n[Stopped by user]")

    def closeEvent(self, event):
        if self.process and self.process.state() != QProcess.NotRunning:
            self.process.kill()
            self.process.waitForFinished(1500)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 9))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
