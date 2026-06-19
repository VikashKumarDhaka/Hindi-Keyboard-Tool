"""Suggestion panel showing transliteration options."""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QScrollArea
from PySide6.QtCore import Signal, Qt
from typing import List, Tuple


class SuggestionPanel(QWidget):
    """
    Horizontal panel displaying translation suggestions with click integration.
    Emits signals when suggestions are selected.
    """
    suggestion_selected = Signal(str, str)  # (roman_word, hindi_word)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_roman = ""
        self.selected_index = -1
        self.suggestion_buttons = []
        self.suggestions = []
        self.init_ui()

    def init_ui(self):
        """Initialize the suggestion panel UI."""
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(5)

        # Scroll area for horizontal overflow
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:horizontal {
                height: 8px;
                background-color: #1e1e1e;
            }
            QScrollBar::handle:horizontal {
                background-color: #454545;
                border-radius: 4px;
            }
        """)

        self.scroll_content = QWidget()
        self.scroll_layout = QHBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(5, 2, 5, 2)
        self.scroll_layout.setSpacing(8)
        self.scroll_layout.setAlignment(Qt.AlignLeft)

        self.scroll_area.setWidget(self.scroll_content)
        self.main_layout.addWidget(self.scroll_area)

        self.setStyleSheet("""
            QWidget {
                background-color: #1a1a1a;
                border: 1px solid #333333;
                border-radius: 3px;
            }
        """)

    def set_suggestions(self, roman_word: str, suggestions: List[Tuple[str, str]]):
        """
        Populate the panel with suggestion buttons.
        
        Args:
            roman_word: The Roman input being suggested for
            suggestions: List of (roman, devanagari) tuples
        """
        self.current_roman = roman_word
        self.suggestions = suggestions
        self.selected_index = -1
        self.suggestion_buttons = []
        
        # Clear existing buttons
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not suggestions:
            self.setVisible(False)
            return

        # Create buttons for each suggestion
        btn_style = """
            QPushButton {
                background-color: #333333;
                color: #ffffff;
                border: 1px solid #454545;
                border-radius: 3px;
                padding: 6px 12px;
                font-size: 11px;
                font-family: 'Arial Unicode MS', 'Segoe UI';
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #0078d4;
                border-color: #0078d4;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """
        
        for roman_suggestion, hindi_suggestion in suggestions:
            btn = QPushButton(hindi_suggestion)
            btn.setStyleSheet(btn_style)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, r=roman_suggestion, h=hindi_suggestion:
                self._emit_selection(r, h)
            )
            self.scroll_layout.addWidget(btn)
            self.suggestion_buttons.append((btn, roman_suggestion, hindi_suggestion))

        self.scroll_layout.addStretch()
        self.setVisible(True)

    def _emit_selection(self, roman: str, hindi: str):
        """Emit the selection signal."""
        self.suggestion_selected.emit(roman, hindi)

    def move_selection(self, direction: int):
        """Navigate suggestion selection with keyboard."""
        self.selected_index += direction
        self.selected_index = max(0, min(self.selected_index, len(self.suggestion_buttons) - 1))
        self._highlight_selected()

    def _highlight_selected(self):
        """Highlight the currently selected suggestion button."""
        for i, (btn, _, _) in enumerate(self.suggestion_buttons):
            if i == self.selected_index:
                btn.setStyleSheet(btn.styleSheet() + "; background-color: #0078d4;")
            else:
                btn.setStyleSheet(btn.styleSheet().replace("background-color: #0078d4;", ""))

    def get_selected_suggestion(self) -> Tuple[str, str]:
        """Get the currently selected suggestion."""
        if 0 <= self.selected_index < len(self.suggestion_buttons):
            _, roman, hindi = self.suggestion_buttons[self.selected_index]
            return roman, hindi
        return "", ""
