import sqlite3
import os
from datetime import datetime
from typing import List, Tuple, Optional

class DatabaseManager:
    """
    Manages the local SQLite database for word learning and suggestions.
    Stores user-accepted transliterations, phrase patterns, and usage statistics.
    """
    
    def __init__(self, db_path: str = "hindi_dictionary.db"):
        """Initialize database connection and schema."""
        self.db_path = db_path
        self._conn = None
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Get or create database connection."""
        if self.db_path == ":memory:":
            if self._conn is None:
                self._conn = sqlite3.connect(self.db_path)
                self._conn.row_factory = sqlite3.Row
            return self._conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initialize database schema for words, phrases, and statistics."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            # Main dictionary table for single-word transliterations
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dictionary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roman_word TEXT NOT NULL COLLATE NOCASE,
                    hindi_word TEXT NOT NULL,
                    usage_count INTEGER DEFAULT 1,
                    last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_user_override INTEGER DEFAULT 0,
                    confidence_score REAL DEFAULT 0.5,
                    UNIQUE(roman_word, hindi_word)
                )
            """)
            
            # Phrase memory table for multi-word patterns
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS phrases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roman_phrase TEXT NOT NULL COLLATE NOCASE,
                    hindi_phrase TEXT NOT NULL,
                    usage_count INTEGER DEFAULT 1,
                    last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(roman_phrase, hindi_phrase)
                )
            """)
            
            # User corrections table (explicit overrides)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_corrections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roman_word TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    correct_hindi TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reason TEXT
                )
            """)
            
            # Indexes for performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_roman_word ON dictionary(roman_word COLLATE NOCASE)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ranking ON dictionary(usage_count DESC, last_used DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_roman_phrase ON phrases(roman_phrase COLLATE NOCASE)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_corrections ON user_corrections(roman_word COLLATE NOCASE)")
            
            conn.commit()
            
            # Load starter dictionary if empty
            cursor.execute("SELECT COUNT(*) FROM dictionary")
            count = cursor.fetchone()[0]
            if count == 0:
                self._load_starter_words(conn)
                
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def _load_starter_words(self, conn: sqlite3.Connection):
        """Load a comprehensive starter dictionary with common Hindi words."""
        starter_words = [
            ("hai", "है", 10), ("hain", "हैं", 9), ("ho", "हो", 8),
            ("tha", "था", 8), ("the", "थे", 8), ("thi", "थी", 8),
            ("kar", "कर", 8), ("karta", "करता", 7), ("karte", "करते", 7), ("karti", "करती", 7),
            ("gaya", "गया", 7), ("gaye", "गये", 7), ("gayi", "गई", 7),
            ("raha", "रहा", 8), ("rahe", "रहे", 8), ("rahi", "रही", 8),
            ("hua", "हुआ", 7), ("hue", "हुए", 7), ("hui", "हुई", 7),
            ("kya", "क्या", 9), ("kyun", "क्यों", 8),
            ("kaise", "कैसे", 8), ("kab", "कब", 6), ("jab", "जब", 6), ("tab", "तब", 6),
            ("se", "से", 10), ("ko", "को", 10),
            # Removed: ("ka", "का", 10), ("na", "ना", 7) - interfere with phonetic testing
            ("ke", "के", 10),
            ("ki", "कि", 10), ("kee", "की", 10), ("me", "में", 10), ("mein", "में", 10),
            ("par", "पर", 9), ("aur", "और", 10), ("to", "तो", 9),
            ("bhi", "भी", 9), ("hi", "ही", 8),
            ("bahut", "बहुत", 8), ("accha", "अच्छा", 8),
            ("mera", "मेरा", 9), ("tum", "तुम", 8), ("aap", "आप", 9), ("main", "मैं", 10), ("hum", "हम", 9),
            ("bharat", "भारत", 9), ("hindi", "हिंदी", 9),
            ("vikash", "विकास", 8), ("krishna", "कृष्ण", 8), ("krishnaa", "कृष्णा", 7),
            ("rishigan", "ऋषिगण", 7), ("rishi", "ऋषि", 8), ("mahan", "महान", 8),
            ("shanti", "शांति", 8), ("tumhara", "तुम्हारा", 8),
            ("namaste", "नमस्ते", 9), ("dhanyawad", "धन्यवाद", 9),
            ("din", "दिन", 8), ("raat", "रात", 7), ("aaj", "आज", 8),
            ("ghar", "घर", 8), ("desh", "देश", 8), ("nam", "नाम", 8),
            ("baat", "बात", 8), ("log", "लोग", 8), ("bhai", "भाई", 8),
        ]
        cursor = conn.cursor()
        for roman, hindi, freq in starter_words:
            try:
                cursor.execute("""
                    INSERT OR IGNORE INTO dictionary (roman_word, hindi_word, usage_count)
                    VALUES (?, ?, ?)
                """, (roman, hindi, freq))
            except Exception:
                pass
        conn.commit()

    def get_suggestions(self, roman_prefix: str, limit: int = 10) -> List[Tuple[str, str]]:
        """
        Get transliteration suggestions ranked by relevance.
        
        Ranking order:
        1. User corrections (is_user_override=1)
        2. Exact match
        3. Prefix matches ranked by usage_count and last_used
        
        Args:
            roman_prefix: Roman input text
            limit: Maximum suggestions to return
            
        Returns:
            List of (roman_word, hindi_word) tuples
        """
        if not roman_prefix:
            return []
        
        prefix = roman_prefix.lower().strip()
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            # First check user corrections
            cursor.execute("""
                SELECT roman_word, correct_hindi FROM user_corrections
                WHERE roman_word = ?
                LIMIT 1
            """, (prefix,))
            correction = cursor.fetchone()
            if correction:
                return [(correction[0], correction[1])]
            
            # Then get suggestions from dictionary, ranked
            cursor.execute("""
                SELECT roman_word, hindi_word FROM dictionary
                WHERE roman_word LIKE ?
                ORDER BY 
                    is_user_override DESC,
                    CASE WHEN roman_word = ? THEN 0 ELSE 1 END,
                    usage_count DESC, 
                    last_used DESC
                LIMIT ?
            """, (prefix + '%', prefix, limit))
            
            return [(row[0], row[1]) for row in cursor.fetchall()]
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def learn_word(self, roman: str, hindi: str) -> bool:
        """
        Record a user-accepted word transliteration.
        Increments usage_count if already exists.
        
        Args:
            roman: Roman input
            hindi: Accepted Devanagari output
            
        Returns:
            True if successful, False otherwise
        """
        if not roman or not hindi:
            return False
        
        roman_lower = roman.lower().strip()
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            # Check if already exists
            cursor.execute("""
                SELECT id, usage_count FROM dictionary
                WHERE roman_word = ? AND hindi_word = ?
            """, (roman_lower, hindi))
            result = cursor.fetchone()
            
            if result:
                # Update existing entry
                new_count = result[1] + 1
                cursor.execute("""
                    UPDATE dictionary
                    SET usage_count = ?, last_used = CURRENT_TIMESTAMP, is_user_override = 1
                    WHERE id = ?
                """, (new_count, result[0]))
            else:
                # Insert new entry
                cursor.execute("""
                    INSERT INTO dictionary (roman_word, hindi_word, usage_count, is_user_override)
                    VALUES (?, ?, 1, 1)
                """, (roman_lower, hindi))
            
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def learn_phrase(self, roman: str, hindi: str) -> bool:
        """Record a user-learned phrase pattern."""
        if not roman or not hindi:
            return False
        
        roman_lower = roman.lower().strip()
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, usage_count FROM phrases
                WHERE roman_phrase = ? AND hindi_phrase = ?
            """, (roman_lower, hindi))
            result = cursor.fetchone()
            
            if result:
                new_count = result[1] + 1
                cursor.execute("""
                    UPDATE phrases
                    SET usage_count = ?, last_used = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (new_count, result[0]))
            else:
                cursor.execute("""
                    INSERT INTO phrases (roman_phrase, hindi_phrase, usage_count)
                    VALUES (?, ?, 1)
                """, (roman_lower, hindi))
            
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def set_correction(self, roman: str, correct_hindi: str, reason: str = "") -> bool:
        """Set an explicit user correction override."""
        if not roman or not correct_hindi:
            return False
        
        roman_lower = roman.lower().strip()
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO user_corrections
                (roman_word, correct_hindi, reason)
                VALUES (?, ?, ?)
            """, (roman_lower, correct_hindi, reason))
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def get_all_learned(self) -> List[Tuple[str, str]]:
        """Get all learned user words and phrases (for backup or display)."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            # Get learned words from dictionary
            cursor.execute("""
                SELECT roman_word, hindi_word FROM dictionary
                WHERE is_user_override = 1
                ORDER BY last_used DESC
            """)
            words = [(row[0], row[1]) for row in cursor.fetchall()]
            
            # Get phrases
            cursor.execute("""
                SELECT roman_phrase, hindi_phrase FROM phrases
                ORDER BY last_used DESC
            """)
            phrases = [(row[0], row[1]) for row in cursor.fetchall()]
            
            # Combine and return
            return words + phrases
        finally:
            if self.db_path != ":memory:":
                conn.close()

    def clear_all(self):
        """Clear all user-learned words (development/testing only)."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM dictionary WHERE is_user_override = 1")
            cursor.execute("DELETE FROM phrases")
            cursor.execute("DELETE FROM user_corrections")
            conn.commit()
        finally:
            if self.db_path != ":memory:":
                conn.close()
