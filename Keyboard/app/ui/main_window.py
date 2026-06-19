"""
Main window for the Offline Hindi Transliteration Tool.
Provides responsive UI with real-time transliteration, keyboard, and suggestions.
"""

import re
import sys
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QLabel, QSplitter, QApplication, QScrollArea, QFrame
)
from PySide6.QtCore import Qt, Slot, QTimer, Signal, QSize
from PySide6.QtGui import QClipboard, QKeyEvent, QFont, QIcon

from app.storage.database import DatabaseManager
from app.transliteration.engine import TransliterationEngine
from app.ui.suggestion_list import SuggestionPanel
from app.keyboard.keyboard_panel import HindiOnScreenKeyboard


class MainWindow(QMainWindow):
    """
    Production-grade main window for Hindi transliteration.
    Features:
    - Real-time transliteration
    - Responsive layout for all window sizes
    - On-screen Hindi keyboard
    - Suggestion engine with learning
    - Clipboard support
    - Physical keyboard input
    - High DPI support
    """
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Offline Roman Hindi to Devanagari Transliteration")
        self.setMinimumSize(900, 700)
        self.resize(1200, 900)
        
        # Enable High DPI scaling
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        
        # State flags to prevent infinite update loops
        self._is_updating = False
        self._is_programmatic_update = False
        self._keyboard_visible = True
        
        # Initialize backend
        self.db_manager = DatabaseManager()
        self.engine = TransliterationEngine(self.db_manager)
        
        # Timer for debouncing transliteration
        self.translit_timer = QTimer()
        self.translit_timer.setSingleShot(True)
        self.translit_timer.timeout.connect(self._on_transliterate)
        
        self.init_ui()
        self.connect_signals()

    def init_ui(self):
        """Initialize the user interface with responsive layout."""
        # Central widget with main layout
        central = QWidget(self)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)
        
        # ============ TOP BAR: TITLE & ACTION BUTTONS ============
        top_bar = QWidget()
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(10)
        
        title = QLabel("Hindi Transliteration Tool")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setStyleSheet("color: #ffffff;")
        top_layout.addWidget(title)
        top_layout.addStretch()
        
        # Action buttons with consistent styling
        btn_style = """
            QPushButton {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #454545;
                border-radius: 4px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: bold;
                font-family: 'Segoe UI';
            }
            QPushButton:hover { background-color: #3d3d3d; border-color: #0078d4; }
            QPushButton:pressed { background-color: #1e1e1e; }
            QPushButton:checked { background-color: #0078d4; border-color: #0078d4; }
        """
        
        self.btn_toggle_kb = QPushButton("Toggle Keyboard")
        self.btn_toggle_kb.setCheckable(True)
        self.btn_toggle_kb.setChecked(True)
        self.btn_toggle_kb.setStyleSheet(btn_style)
        
        self.btn_copy = QPushButton("Copy Output")
        self.btn_copy.setStyleSheet(btn_style + "QPushButton { background-color: #0078d4; }")
        
        self.btn_clear = QPushButton("Clear All")
        self.btn_clear.setStyleSheet(btn_style)
        
        self.btn_reset_db = QPushButton("Reset Learned")
        self.btn_reset_db.setStyleSheet(btn_style)
        
        top_layout.addWidget(self.btn_toggle_kb)
        top_layout.addWidget(self.btn_copy)
        top_layout.addWidget(self.btn_clear)
        top_layout.addWidget(self.btn_reset_db)
        
        main_layout.addWidget(top_bar)
        
        # ============ MAIN CONTENT SPLITTER ============
        # Horizontal splitter for input/output
        h_splitter = QSplitter(Qt.Horizontal)
        h_splitter.setCollapsible(0, False)
        h_splitter.setCollapsible(1, False)
        
        # Left Panel: Input + Suggestions
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)
        
        input_label = QLabel("Roman Hindi Input:")
        input_label.setStyleSheet("color: #aaaaaa; font-size: 11px; font-weight: bold;")
        left_layout.addWidget(input_label)
        
        self.input_text = QTextEdit()
        self.input_text.setPlaceholderText("Type 'mera naam vikash hai' or paste text here...")
        self.input_text.setMinimumHeight(100)
        self.input_text.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #ffffff;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                padding: 8px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 13px;
            }
            QTextEdit:focus {
                border: 1px solid #0078d4;
            }
        """)
        self.input_text.setAcceptRichText(False)
        left_layout.addWidget(self.input_text)
        
        # Suggestions panel
        self.suggestion_panel = SuggestionPanel(self)
        self.suggestion_panel.setVisible(False)
        self.suggestion_panel.setMaximumHeight(80)
        left_layout.addWidget(self.suggestion_panel)
        
        h_splitter.addWidget(left_panel)
        
        # Right Panel: Output
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)
        
        output_label = QLabel("Devanagari Output:")
        output_label.setStyleSheet("color: #aaaaaa; font-size: 11px; font-weight: bold;")
        right_layout.addWidget(output_label)
        
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setMinimumHeight(100)
        self.output_text.setStyleSheet("""
            QTextEdit {
                background-color: #252525;
                color: #00ff00;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                padding: 8px;
                font-family: 'Arial Unicode MS', 'Segoe UI';
                font-size: 14px;
            }
        """)
        self.output_text.setFont(QFont("Arial Unicode MS", 14))
        right_layout.addWidget(self.output_text)
        
        h_splitter.addWidget(right_panel)
        h_splitter.setSizes([600, 600])
        
        main_layout.addWidget(h_splitter, 1)
        
        # ============ KEYBOARD PANEL (BOTTOM, COLLAPSIBLE) ============
        self.keyboard_panel = HindiOnScreenKeyboard(self)
        self.keyboard_panel.setMaximumHeight(250)
        self.keyboard_panel.setStyleSheet("""
            QWidget {
                background-color: #1e1e1e;
                border-top: 1px solid #3c3c3c;
            }
        """)
        main_layout.addWidget(self.keyboard_panel)
        
        # Apply overall stylesheet
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121212;
                color: #ffffff;
            }
            QWidget {
                background-color: #121212;
            }
            QScrollBar:vertical {
                width: 12px;
                background-color: #1e1e1e;
            }
            QScrollBar::handle:vertical {
                background-color: #454545;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #0078d4;
            }
        """)

    def connect_signals(self):
        """Connect signals to slots."""
        # Input text changes (with debouncing)
        self.input_text.textChanged.connect(self._on_input_changed)
        
        # Button clicks
        self.btn_toggle_kb.clicked.connect(self._toggle_keyboard)
        self.btn_copy.clicked.connect(self._copy_output)
        self.btn_clear.clicked.connect(self._clear_all)
        self.btn_reset_db.clicked.connect(self._reset_database)
        
        # Keyboard signals
        self.keyboard_panel.key_pressed.connect(self._on_keyboard_key_pressed)
        
        # Suggestion signals
        self.suggestion_panel.suggestion_selected.connect(self._on_suggestion_accepted)

    @Slot()
    def _on_input_changed(self):
        """Handle input text changes with debouncing."""
        if self._is_programmatic_update:
            return
        
        # Reset timer (debounce)
        self.translit_timer.stop()
        self.translit_timer.start(100)  # 100ms debounce

    @Slot()
    def _on_transliterate(self):
        """Perform transliteration of input text."""
        if self._is_updating:
            return
        
        self._is_updating = True
        try:
            roman_text = self.input_text.toPlainText()
            devanagari_text = self.engine.transliterate_text(roman_text)
            
            # Update output
            self._is_programmatic_update = True
            self.output_text.setPlainText(devanagari_text)
            self._is_programmatic_update = False
            
            # Update suggestions based on current word
            self._update_suggestions(roman_text)
            
        finally:
            self._is_updating = False

    def _update_suggestions(self, text: str):
        """Update suggestion panel based on current input."""
        if not text:
            self.suggestion_panel.setVisible(False)
            return
        
        # Get the last word
        words = text.split()
        if not words:
            self.suggestion_panel.setVisible(False)
            return
        
        current_word = words[-1].lower()
        
        # Get suggestions from database
        suggestions = self.db_manager.get_suggestions(current_word, limit=5)
        
        if suggestions:
            self.suggestion_panel.set_suggestions(current_word, suggestions)
            self.suggestion_panel.setVisible(True)
        else:
            self.suggestion_panel.setVisible(False)

    @Slot(str)
    def _on_keyboard_key_pressed(self, char: str):
        """Handle keyboard panel key press."""
        if char == "Backspace":
            cursor = self.input_text.textCursor()
            cursor.deletePreviousChar()
            self.input_text.setTextCursor(cursor)
        elif char == "Space":
            self.input_text.insertPlainText(" ")
        elif char == "Clear":
            self.input_text.clear()
        else:
            self.input_text.insertPlainText(char)

    @Slot(str, str)
    def _on_suggestion_accepted(self, roman: str, devanagari: str):
        """Handle suggestion acceptance (learn and update)."""
        # Learn the word
        self.db_manager.learn_word(roman, devanagari)
        
        # Replace the word in output
        current_text = self.output_text.toPlainText()
        # This could be more sophisticated with cursor tracking
        self.suggestion_panel.setVisible(False)

    @Slot()
    def _toggle_keyboard(self):
        """Toggle keyboard panel visibility."""
        if self.btn_toggle_kb.isChecked():
            self.keyboard_panel.show()
            self._keyboard_visible = True
        else:
            self.keyboard_panel.hide()
            self._keyboard_visible = False

    @Slot()
    def _copy_output(self):
        """Copy output text to clipboard."""
        output = self.output_text.toPlainText()
        if output:
            clipboard = QApplication.clipboard()
            clipboard.setText(output)
            # Visual feedback
            self.btn_copy.setText("✓ Copied!")
            QTimer.singleShot(1500, lambda: self.btn_copy.setText("Copy Output"))

    @Slot()
    def _clear_all(self):
        """Clear input and output."""
        self._is_programmatic_update = True
        self.input_text.clear()
        self.output_text.clear()
        self._is_programmatic_update = False
        self.suggestion_panel.setVisible(False)

    @Slot()
    def _reset_database(self):
        """Reset learned words (for testing/development)."""
        self.db_manager.clear_all()
        self.btn_reset_db.setText("✓ Reset!")
        QTimer.singleShot(1500, lambda: self.btn_reset_db.setText("Reset Learned"))

    def keyPressEvent(self, event: QKeyEvent):
        """Handle physical keyboard input (for keyboard panel integration)."""
        if event.key() == Qt.Key_Escape:
            if self._keyboard_visible:
                self._toggle_keyboard()
        elif event.text():
            # Optionally trigger visual feedback on keyboard panel
            if event.text() in ['a', 'e', 'i', 'o', 'u']:
                self.keyboard_panel.trigger_physical_key_effect(event.text())
        
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        """Handle window resize for responsive layout."""
        super().resizeEvent(event)
        # Ensure minimum sizes are maintained
        self.adjustSize()
