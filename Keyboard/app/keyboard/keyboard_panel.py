"""Hindi on-screen keyboard panel with responsive layout."""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QGridLayout, QScrollArea
from PySide6.QtCore import Signal, QTimer, Qt
from typing import Dict


class HindiOnScreenKeyboard(QWidget):
    """
    Fully responsive, offline Hindi on-screen keyboard panel.
    Features:
    - Complete Devanagari character set
    - Mouse click support
    - Physical keyboard visual feedback
    - Responsive to window resizing
    - Accessible at all DPI levels
    """
    key_pressed = Signal(str)  # Emits Hindi character or action

    def __init__(self, parent=None):
        super().__init__(parent)
        self.key_buttons: Dict[str, QPushButton] = {}
        self.init_ui()

    def init_ui(self):
        """Initialize keyboard UI with responsive layout."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(6)

        # Scroll area for responsiveness at all resolutions
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #1e1e1e;
            }
            QScrollBar:vertical {
                width: 10px;
                background-color: #1e1e1e;
            }
            QScrollBar::handle:vertical {
                background-color: #454545;
                border-radius: 5px;
            }
        """)
        
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(2, 2, 2, 2)
        container_layout.setSpacing(5)

        # Hindi keyboard layout organized by rows
        
        # Row 1: Independent vowels (स्वर)
        row1_chars = ["अ", "आ", "इ", "ई", "उ", "ऊ", "ए", "ऐ", "ओ", "औ", "ऋ", "अं", "अः"]
        self._create_row(container_layout, row1_chars)
        
        # Row 2: First consonant group (व्यंजन 1)
        row2_chars = ["क", "ख", "ग", "घ", "ङ", "च", "छ", "ज", "झ", "ञ", "ट", "ठ", "ड", "ढ", "ण"]
        self._create_row(container_layout, row2_chars)
        
        # Row 3: Second consonant group (व्यंजन 2)
        row3_chars = ["त", "थ", "द", "ध", "न", "प", "फ", "ब", "भ", "म", "य", "र", "ल", "व"]
        self._create_row(container_layout, row3_chars)
        
        # Row 4: Sibilants and conjuncts
        row4_chars = ["श", "ष", "स", "ह", "क्ष", "त्र", "ज्ञ", "श्र"]
        self._create_row(container_layout, row4_chars)
        
        # Row 5: Matras (vowel signs)
        row5_chars = ["ा", "ि", "ी", "ु", "ू", "े", "ै", "ो", "ौ"]
        self._create_row(container_layout, row5_chars)
        
        # Row 6: Special characters and modifiers
        row6_chars = ["ं", "ः", "ँ", "्", "़", "।", "॥"]
        self._create_row(container_layout, row6_chars)
        
        # Row 7: Control buttons
        control_row = QWidget()
        control_layout = QHBoxLayout(control_row)
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.setSpacing(5)
        
        btn_backspace = QPushButton("←Backspace")
        btn_space = QPushButton("Space")
        btn_clear = QPushButton("Clear")
        
        for btn in [btn_backspace, btn_space, btn_clear]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #444444;
                    color: #ffffff;
                    border: 1px solid #555555;
                    border-radius: 4px;
                    padding: 10px;
                    font-size: 12px;
                    font-weight: bold;
                    min-width: 100px;
                    min-height: 40px;
                }
                QPushButton:hover {
                    background-color: #555555;
                    border-color: #0078d4;
                }
                QPushButton:pressed {
                    background-color: #333333;
                }
            """)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)  # Prevent focus from stealing from input
        
        btn_backspace.clicked.connect(lambda: self.key_pressed.emit("Backspace"))
        btn_space.clicked.connect(lambda: self.key_pressed.emit("Space"))
        btn_clear.clicked.connect(lambda: self.key_pressed.emit("Clear"))
        
        control_layout.addWidget(btn_backspace)
        control_layout.addWidget(btn_space)
        control_layout.addWidget(btn_clear)
        control_layout.addStretch()
        
        self.key_buttons["Backspace"] = btn_backspace
        self.key_buttons["Space"] = btn_space
        self.key_buttons["Clear"] = btn_clear
        
        container_layout.addWidget(control_row)
        
        scroll_area.setWidget(container)
        main_layout.addWidget(scroll_area)

        self.setStyleSheet("""
            QWidget#KeyboardContainer {
                background-color: #1e1e1e;
            }
        """)

    def _create_row(self, parent_layout: QVBoxLayout, chars: list):
        """Create a row of keyboard buttons."""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(4)

        btn_style = """
            QPushButton {
                background-color: #333333;
                color: #ffffff;
                border: 1px solid #454545;
                border-radius: 4px;
                padding: 10px;
                font-size: 14px;
                font-family: 'Arial Unicode MS', 'Segoe UI';
                min-width: 40px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #0078d4;
                border-color: #0078d4;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """

        for char in chars:
            btn = QPushButton(char)
            btn.setStyleSheet(btn_style)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)  # Critical: prevent focus stealing
            btn.clicked.connect(lambda checked=False, c=char: self.key_pressed.emit(c))
            row_layout.addWidget(btn)
            self.key_buttons[char] = btn

        row_layout.addStretch()
        parent_layout.addWidget(row_widget)

    def trigger_physical_key_effect(self, char: str):
        """
        Show visual feedback for physical keyboard input.
        Highlights a button briefly to show the user's key press.
        """
        if char not in self.key_buttons:
            return
        
        btn = self.key_buttons[char]
        original_style = btn.styleSheet()
        
        # Highlight
        btn.setStyleSheet(original_style.replace("#333333", "#0078d4"))
        
        # Reset after 150ms
        QTimer.singleShot(150, lambda: btn.setStyleSheet(original_style))
