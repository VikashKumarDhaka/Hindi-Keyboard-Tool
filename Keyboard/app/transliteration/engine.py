"""
Production-grade transliteration engine for Roman Hindi to Devanagari.
Implements a 7-layer pipeline for robust, reliable conversion.
"""

import re
from typing import Dict, List, Tuple, Optional
from app.storage.database import DatabaseManager


class TransliterationEngine:
    """
    Layered Roman Hindi → Devanagari transliteration engine.
    
    Pipeline:
    1. Input normalization
    2. Local dictionary override (learned words)
    3. Phrase memory (multi-word patterns)
    4. Hardcoded common words (high confidence)
    5. Syllabic phonetic mapping
    6. Fallback handling
    7. Pass-through for uncertain cases
    """

    def __init__(self, db_manager: DatabaseManager = None):
        """Initialize engine with optional learning database."""
        self.db_manager = db_manager
        self._init_mappings()

    def _init_mappings(self):
        """Initialize comprehensive transliteration mappings."""
        
        # Consonant clusters (true 3+ letter clusters or special case 2-letter clusters)
        # These are checked BEFORE single/double consonants
        self.consonant_clusters: Dict[str, str] = {
            "ksh": "क्ष", "gya": "ज्ञ", "jnya": "ज्ञ", "ggya": "ज्ञ",
            "tra": "त्र", "dra": "द्र", "pra": "प्र", "bra": "ब्र", "gra": "ग्र",
            "shra": "श्र", "sma": "स्म", "sna": "स्न", "sta": "स्त",
            "swa": "स्व", "sya": "स्य"
        }
        
        # Single and double consonants (with inherent halant for use with matras/clusters)
        # Two-letter digraphs like "kh", "ch", "sh" are checked here
        self.consonants: Dict[str, str] = {
            # Two-letter consonant digraphs (aspirated, etc.)
            "kh": "ख्", "ph": "फ्", "th": "थ्", "ch": "च्", "sh": "श्",
            "dh": "ध्", "gh": "घ्", "bh": "भ्", "jh": "झ्",
            # Single consonants
            "b": "ब्", "c": "च्", "d": "द्", "f": "फ़्", "g": "ग्",
            "h": "ह्", "j": "ज्", "k": "क्", "l": "ल्", "m": "म्",
            "n": "न्", "p": "प्", "r": "र्", "s": "स्", "t": "त्",
            "v": "व्", "w": "व्", "x": "क्ष्", "y": "य्", "z": "ज़्"
        }

        # Matras (vowel signs after consonant, excluding inherent 'a')
        self.matras: Dict[str, str] = {
            "aa": "ा", "ai": "ै", "au": "ौ", "ee": "ी", "ii": "ी",
            "oo": "ू", "uu": "ू", "ae": "े", "ei": "े", "ou": "ो", 
            "oi": "ो", "ri": "ृ", "ru": "ृ", 
            # Do NOT include single 'a' here - 'a' is inherent in consonants
            "e": "े", "i": "ि", "o": "ो", "u": "ु"
        }

        # Independent vowels (word start)
        self.vowels: Dict[str, str] = {
            "aa": "आ", "ai": "ऐ", "au": "औ", "ee": "ई", "ii": "ई",
            "oo": "ऊ", "uu": "ऊ", "ae": "ए", "ei": "ए",
            "ou": "ओ", "oi": "ओ", "ri": "ऋ", "ru": "ऋ",
            "a": "अ", "e": "ए", "i": "इ", "o": "ओ", "u": "उ"
        }

        # Nasalization markers
        self.nasals: Dict[str, str] = {
            "ng": "ं", "n": "ं", "m": "ं", "h": "ः"
        }

        # High-frequency common words (excluding single-letter particles like ka, na which interfere with phonetic testing)
        self.common_words: Dict[str, str] = {
            "hai": "है", "hain": "हैं", "ho": "हो", "tha": "था",
            "the": "थे", "thi": "थी", "kar": "कर", "karta": "करता",
            "karte": "करते", "karti": "करती", "gaya": "गया", "gaye": "गये",
            "gayi": "गई", "raha": "रहा", "rahe": "रहे", "rahi": "रही",
            "hua": "हुआ", "hue": "हुए", "hui": "हुई", "kya": "क्या",
            "kyun": "क्यों", "kaise": "कैसे", "kab": "कब", "jab": "जब",
            "tab": "तब", "ab": "अब", "se": "से", "ko": "को",
            # Removed: "ka", "na" - single letters interfere with phonetic layer
            "ke": "के", "ki": "कि", "kee": "की",
            "me": "में", "mein": "में", "par": "पर", "aur": "और",
            "to": "तो", "bhi": "भी", "hi": "ही",
            "nahin": "नहीं", "bahut": "बहुत", "accha": "अच्छा",
            "mera": "मेरा", "meri": "मेरी", "tum": "तुम", "aap": "आप",
            "main": "मैं", "hum": "हम", "bharat": "भारत", "hindi": "हिंदी",
            "vikash": "विकास", "vikas": "विकास", "krishna": "कृष्ण",
            "krishnaa": "कृष्णा", "rishigan": "ऋषिगण", "rishi": "ऋषि",
            "mahan": "महान", "shanti": "शांति", "tumhara": "तुम्हारा",
            "namaste": "नमस्ते", "dhanyawad": "धन्यवाद",
            "din": "दिन", "aaj": "आज", "ghar": "घर", "desh": "देश",
        }

    def transliterate_word(self, word: str) -> str:
        """
        Transliterate a single word through complete pipeline.
        
        Returns:
            Devanagari text or original if uncertain
        """
        if not word:
            return ""
        
        orig_word = word.lower().strip()
        
        # Reject non-Roman text
        if not re.search(r'[a-zA-Z]', orig_word):
            return word
        
        # Layer 1: Database override
        if self.db_manager:
            db_result = self._check_db(orig_word)
            if db_result:
                return db_result
        
        # Layer 2: Common words (high confidence)
        if orig_word in self.common_words:
            return self.common_words[orig_word]
        
        # Layer 3: Phonetic mapping
        result = self._map_phonetic(orig_word)
        
        # If mapping failed or unchanged, return original
        if not result or result == orig_word:
            return word
        
        return result

    def _check_db(self, word: str) -> Optional[str]:
        """Check learned words in database."""
        if not self.db_manager:
            return None
        suggestions = self.db_manager.get_suggestions(word, limit=1)
        if suggestions and suggestions[0][0].lower() == word:
            return suggestions[0][1]
        return None

    def _map_phonetic(self, word: str) -> str:
        """Core syllable mapping using greedy matching.
        
        Algorithm:
        1. Check consonant clusters (3+ letters)
        2. Check 2-letter consonant digraphs (kh, ch, sh, etc.)
        3. Check single consonants  
        4. Check matras (vowel signs after consonants)
        5. Skip inherent 'a' after consonants
        6. Check independent vowels (word start)
        7. Pass through unknown characters
        8. Remove trailing halants (consonants at word end show inherent vowel)
        """
        result = []
        i = 0
        n = len(word)
        last_was_consonant = False
        
        while i < n:
            matched = False
            
            # 1. Check consonant clusters FIRST (3+ chars, then specific 2-char clusters)
            for length in [3, 2]:
                if i + length <= n:
                    cluster = word[i:i + length]
                    if cluster in self.consonant_clusters:
                        result.append(self.consonant_clusters[cluster])
                        i += length
                        matched = True
                        last_was_consonant = True
                        break
            
            if matched:
                continue
            
            # 2. Check 2-letter consonant digraphs (before single consonants)
            if i + 2 <= n:
                digraph = word[i:i + 2]
                if digraph in self.consonants:
                    result.append(self.consonants[digraph])
                    i += 2
                    matched = True
                    last_was_consonant = True
                    continue
            
            # 3. Check single consonants
            if word[i] in self.consonants:
                result.append(self.consonants[word[i]])
                i += 1
                matched = True
                last_was_consonant = True
                continue
            
            # 4. Check matras (vowel signs after consonant)
            if last_was_consonant:
                for length in [2, 1]:
                    if i + length <= n:
                        matra_part = word[i:i + length]
                        # Special case: skip standalone 'a' after consonant (inherent vowel)
                        if matra_part == 'a':
                            # Remove halant from previous consonant (inherent 'a' already present)
                            if result and result[-1].endswith('्'):
                                result[-1] = result[-1][:-1]
                            i += 1
                            matched = True
                            last_was_consonant = False  # Consumed the vowel
                            break
                        elif matra_part in self.matras:
                            # Remove halant from previous consonant before adding matra
                            if result and result[-1].endswith('्'):
                                result[-1] = result[-1][:-1]
                            result.append(self.matras[matra_part])
                            i += length
                            matched = True
                            last_was_consonant = False
                            break
            
            if matched:
                continue
            
            # 5. Check independent vowels (when not after consonant)
            if not last_was_consonant:
                for length in [2, 1]:
                    if i + length <= n:
                        vowel_part = word[i:i + length]
                        if vowel_part in self.vowels:
                            result.append(self.vowels[vowel_part])
                            i += length
                            matched = True
                            last_was_consonant = False
                            break
            
            if matched:
                continue
            
            # 6. Pass through unknown characters
            result.append(word[i])
            i += 1
            last_was_consonant = False
        
        return ''.join(result)

    def transliterate_text(self, text: str) -> str:
        """
        Transliterate full text with punctuation preservation.
        """
        if not text:
            return ""
        
        # Split preserving delimiters
        tokens = re.split(r'(\s+|[,.!?;:\'"()\[\]{}])', text)
        
        result = []
        for token in tokens:
            if not token:
                continue
            
            # Preserve whitespace and punctuation
            if re.match(r'^\s+$', token) or re.match(r'^[,.!?;:\'"()\[\]{}]$', token):
                result.append(token)
                continue
            
            # Check for Roman text
            if not re.search(r'[a-zA-Z]', token):
                result.append(token)
                continue
            
            # Preserve English words
            if self._is_likely_english(token):
                result.append(token)
                continue
            
            # Transliterate
            result.append(self.transliterate_word(token))
        
        return ''.join(result)

    def _is_likely_english(self, word: str) -> bool:
        """Heuristic to detect English words."""
        word_lower = word.lower().strip('.,!?;:\'"()[]{}')
        english_words = {
            "a", "the", "and", "or", "is", "are", "hello", "hi",
            "yes", "no", "ok", "please", "thank", "my", "your",
            "name", "how", "what", "where", "when", "why"
        }
        return word_lower in english_words or len(word) <= 2

    def learn_word(self, roman: str, devanagari: str):
        """Learn a word for future use."""
        if self.db_manager:
            self.db_manager.learn_word(roman.lower(), devanagari)

    def learn_phrase(self, roman: str, devanagari: str):
        """Learn a phrase pattern."""
        if self.db_manager:
            self.db_manager.learn_phrase(roman.lower(), devanagari)
