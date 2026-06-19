import sys
import os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from app.ui.main_window import MainWindow

def main():
    # Enable High DPI scaling for modern Windows displays (4K, High Scale)
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
    
    app = QApplication(sys.argv)
    app.setApplicationName("HindiTranslitOffline")
    app.setApplicationDisplayName("Offline Hindi Transliteration Tool")
    
    # Force dark theme style if needed, though we already styled components
    app.setStyle("Fusion")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
