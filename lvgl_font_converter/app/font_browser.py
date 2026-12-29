from PySide6.QtCore import Qt, Signal, QRect, QSize
from PySide6.QtGui import QFontDatabase, QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QLabel,
    QPushButton, QComboBox, QLineEdit, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QMessageBox, QSpinBox, QStyledItemDelegate,
    QStyle, QStyleOptionViewItem, QApplication
)
from fontTools.ttLib import TTFont


BLOCKS = {
    "Basic Latin (0020–007F)": (0x0020, 0x007F),
    "Latin-1 Supplement (00A0–00FF)": (0x00A0, 0x00FF),
    "Latin Extended-A (0100–017F)": (0x0100, 0x017F),
    "Greek and Coptic (0370–03FF)": (0x0370, 0x03FF),
    "Cyrillic (0400–04FF)": (0x0400, 0x04FF),
    "Hebrew (0590–05FF)": (0x0590, 0x05FF),
    "Arabic (0600–06FF)": (0x0600, 0x06FF),
    "General Punctuation (2000–206F)": (0x2000, 0x206F),
    "Currency Symbols (20A0–20CF)": (0x20A0, 0x20CF),
    "Arrows (2190–21FF)": (0x2190, 0x21FF),
    "Math Operators (2200–22FF)": (0x2200, 0x22FF),
    "Miscellaneous Symbols (2600–26FF)": (0x2600, 0x26FF),
    "Dingbats (2700–27BF)": (0x2700, 0x27BF),
    "Private Use Area E000–F8FF": (0xE000, 0xF8FF),
    "Common icon region F000–F8FF": (0xF000, 0xF8FF),
    "Supplementary PUA-A F0000–FFFFD": (0xF0000, 0xFFFFD),
    "Supplementary PUA-B 100000–10FFFD": (0x100000, 0x10FFFD),
}


def compact_ranges(codepoints):
    values = sorted(set(codepoints))
    if not values:
        return []
    result = []
    start = previous = values[0]
    for cp in values[1:]:
        if cp == previous + 1:
            previous = cp
        else:
            result.append(format_range(start, previous))
            start = previous = cp
    result.append(format_range(start, previous))
    return result


def format_range(start, end):
    if start == end:
        return f"0x{start:X}"
    return f"0x{start:X}-0x{end:X}"


class GlyphCellDelegate(QStyledItemDelegate):
    """Paint the glyph with the loaded font and its codepoint with the UI font."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.family = ""
        self.preview_loaded = False

    def paint(self, painter, option, index):
        cp = index.data(Qt.UserRole)
        if cp is None:
            return super().paint(painter, option, index)

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)

        present = bool(index.data(Qt.UserRole + 1))
        rect = option.rect
        painter.save()

        if present and self.preview_loaded and self.family:
            glyph_font = QFont(self.family)
            glyph_font.setPixelSize(23)
            painter.setFont(glyph_font)
            painter.setPen(option.palette.text().color())
            glyph = chr(cp)
        else:
            glyph_font = QFont("Segoe UI")
            glyph_font.setPixelSize(22)
            painter.setFont(glyph_font)
            painter.setPen(QColor("#9299a3"))
            glyph = "□" if not present else "◇"

        glyph_rect = QRect(rect.left() + 2, rect.top() + 1,
                           rect.width() - 4, rect.height() - 17)
        painter.drawText(glyph_rect, Qt.AlignCenter, glyph)

        code_font = QFont("Segoe UI")
        code_font.setPixelSize(9)
        painter.setFont(code_font)
        painter.setPen(option.palette.text().color())
        code_rect = QRect(rect.left() + 1, rect.bottom() - 17,
                          rect.width() - 2, 16)
        painter.drawText(code_rect, Qt.AlignCenter, f"U+{cp:04X}")
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(58, 58)


class FontBrowser(QWidget):
    ranges_added = Signal(list)

    def __init__(self):
        super().__init__()
        self.font_path = None
        self.cmap = set()
        self._qt_font_id = -1
        self._glyph_delegate = GlyphCellDelegate(self)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        group = QGroupBox("Visual character selector")
        root = QVBoxLayout(group)

        controls = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItems(["Unicode grid (all codepoints)", "Font glyph browser (existing glyphs)"])
        self.mode.currentIndexChanged.connect(self.refresh_grid)
        self.block = QComboBox()
        self.block.addItems(BLOCKS.keys())
        self.block.currentIndexChanged.connect(self.refresh_grid)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search codepoint, e.g. F005, or paste a character")
        self.search.returnPressed.connect(self.search_codepoint)
        controls.addWidget(QLabel("Mode:"))
        controls.addWidget(self.mode, 2)
        controls.addWidget(QLabel("Block:"))
        controls.addWidget(self.block, 2)
        controls.addWidget(self.search, 2)
        root.addLayout(controls)

        paging = QHBoxLayout()
        self.prev_page = QPushButton("◀ Previous")
        self.prev_page.clicked.connect(lambda: self.page_spin.setValue(max(1, self.page_spin.value() - 1)))
        self.next_page = QPushButton("Next ▶")
        self.next_page.clicked.connect(lambda: self.page_spin.setValue(self.page_spin.value() + 1))
        self.page_spin = QSpinBox()
        self.page_spin.setRange(1, 1)
        self.page_spin.valueChanged.connect(self.refresh_grid)
        self.page_label = QLabel("Page 1")
        paging.addWidget(self.prev_page)
        paging.addWidget(self.next_page)
        paging.addStretch()
        paging.addWidget(QLabel("Page:"))
        paging.addWidget(self.page_spin)
        paging.addWidget(self.page_label)
        root.addLayout(paging)

        self.grid = QTableWidget()
        self.grid.setColumnCount(12)
        self.grid.setRowCount(0)
        self.grid.horizontalHeader().hide()
        self.grid.verticalHeader().hide()
        self.grid.horizontalHeader().setDefaultSectionSize(54)
        self.grid.verticalHeader().setDefaultSectionSize(48)
        self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grid.setItemDelegate(self._glyph_delegate)
        self.grid.setMinimumHeight(230)
        root.addWidget(self.grid)

        footer = QHBoxLayout()
        self.info = QLabel("Add and select a font source to inspect its glyphs.")
        self.info.setStyleSheet("color:#68717d;")
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Custom range, e.g. 0x20-0x7E,0xF000-0xF0FF")
        self.add_custom = QPushButton("Add custom range")
        self.add_custom.clicked.connect(self.add_custom_range)
        self.add_selected = QPushButton("Add selected glyphs")
        self.add_selected.clicked.connect(self.add_selected_glyphs)
        footer.addWidget(self.info, 2)
        footer.addWidget(self.range_edit, 2)
        footer.addWidget(self.add_custom)
        footer.addWidget(self.add_selected)
        root.addLayout(footer)
        layout.addWidget(group)

    def load_font(self, path):
        self.font_path = path
        try:
            font = TTFont(path, lazy=True)
            cmap = set()
            for table in font["cmap"].tables:
                cmap.update(table.cmap.keys())
            font.close()
            self.cmap = cmap
        except Exception as exc:
            self.cmap = set()
            self._glyph_delegate.preview_loaded = False
            self._glyph_delegate.family = ""
            self.info.setText(f"Could not read character map: {exc}")
            self.refresh_grid()
            return

        # Load the actual source font into Qt. Without this, private-use codepoints
        # can silently render using an unrelated system font's glyphs.
        if self._qt_font_id >= 0:
            QFontDatabase.removeApplicationFont(self._qt_font_id)
            self._qt_font_id = -1
        self._glyph_delegate.family = ""
        self._glyph_delegate.preview_loaded = False
        self._qt_font_id = QFontDatabase.addApplicationFont(path)
        families = QFontDatabase.applicationFontFamilies(self._qt_font_id) if self._qt_font_id >= 0 else []
        if families:
            self._glyph_delegate.family = families[0]
            self._glyph_delegate.preview_loaded = True
            self.info.setText(
                f"{len(cmap):,} mapped codepoints · previewing {families[0]}"
            )
        else:
            self.info.setText(
                f"{len(cmap):,} mapped codepoints · Qt cannot preview this font file; "
                "use TTF/OTF for an accurate glyph preview"
            )
        self.grid.viewport().update()
        self.refresh_grid()

    def refresh_grid(self):
        if self.block.currentText() not in BLOCKS:
            return
        start, end = BLOCKS[self.block.currentText()]
        if self.mode.currentIndex() == 1:
            all_cps = sorted(cp for cp in self.cmap if start <= cp <= end)
        else:
            all_cps = list(range(start, end + 1))
        page_size = 512
        page_count = max(1, (len(all_cps) + page_size - 1) // page_size)
        current_page = min(self.page_spin.value(), page_count)
        if self.page_spin.maximum() != page_count:
            self.page_spin.blockSignals(True)
            self.page_spin.setRange(1, page_count)
            self.page_spin.setValue(current_page)
            self.page_spin.blockSignals(False)
        self.page_label.setText(f"of {page_count} · {len(all_cps):,} codepoints")
        self.prev_page.setEnabled(current_page > 1)
        self.next_page.setEnabled(current_page < page_count)
        offset = (current_page - 1) * page_size
        cps = all_cps[offset:offset + page_size]
        cols = self.grid.columnCount()
        rows = (len(cps) + cols - 1) // cols
        self.grid.clear()
        self.grid.setRowCount(rows)
        for index, cp in enumerate(cps):
            row, col = divmod(index, cols)
            try:
                glyph = chr(cp)
                if cp < 0x20 or cp == 0x7F or (0xD800 <= cp <= 0xDFFF):
                    glyph = "·"
            except ValueError:
                glyph = "·"
            item = QTableWidgetItem("")
            present = cp in self.cmap
            item.setToolTip(f"U+{cp:04X}" + (" · present in font" if present else " · not found in font"))
            item.setData(Qt.UserRole, cp)
            item.setData(Qt.UserRole + 1, present)
            self.grid.setItem(row, col, item)
        self.grid.resizeRowsToContents()
        self.grid.viewport().update()

    def search_codepoint(self):
        query = self.search.text().strip()
        if not query:
            return
        try:
            if query.upper().startswith("U+"):
                cp = int(query[2:], 16)
            elif query.lower().startswith("0x"):
                cp = int(query, 16)
            elif len(query) == 1:
                cp = ord(query)
            else:
                cp = int(query, 16)
            if not 0 <= cp <= 0x10FFFF:
                raise ValueError("Codepoint outside Unicode range.")
            self.range_edit.setText(f"0x{cp:X}")
            self.info.setText(f"Search result: U+{cp:04X} ({chr(cp) if cp >= 32 else 'control character'})")
        except Exception:
            QMessageBox.warning(self, "Invalid search", "Enter a character or hexadecimal codepoint such as F005.")

    def add_selected_glyphs(self):
        cps = []
        for item in self.grid.selectedItems():
            cp = item.data(Qt.UserRole)
            if cp is not None:
                cps.append(cp)
        if not cps:
            QMessageBox.information(self, "Nothing selected", "Select one or more cells in the character grid.")
            return
        self.ranges_added.emit(compact_ranges(cps))

    def add_custom_range(self):
        raw = self.range_edit.text().strip()
        if not raw:
            return
        try:
            parts = []
            for token in raw.split(","):
                token = token.strip()
                if "=>" in token:
                    # lv_font_conv mapping: source codepoint/range => destination codepoint.
                    left, right = token.split("=>", 1)
                    self._parse_range(left)
                    self._parse_cp(right)
                    parts.append(f"{left.strip()}=>{right.strip()}")
                else:
                    start, end = self._parse_range(token)
                    parts.append(format_range(start, end))
            self.ranges_added.emit(parts)
            self.range_edit.clear()
        except Exception as exc:
            QMessageBox.warning(self, "Invalid range", str(exc))

    @classmethod
    def _parse_range(cls, value):
        value = value.strip()
        if "-" in value:
            a, b = value.split("-", 1)
            start, end = cls._parse_cp(a), cls._parse_cp(b)
        else:
            start = end = cls._parse_cp(value)
        if start > end:
            raise ValueError(f"Range start exceeds end: {value}")
        return start, end

    @staticmethod
    def _parse_cp(value):
        value = value.strip()
        if value.upper().startswith("U+"):
            cp = int(value[2:], 16)
        elif value.lower().startswith("0x"):
            cp = int(value, 16)
        else:
            cp = int(value, 10)
        if not 0 <= cp <= 0x10FFFF:
            raise ValueError(f"Invalid Unicode codepoint: {value}")
        return cp
