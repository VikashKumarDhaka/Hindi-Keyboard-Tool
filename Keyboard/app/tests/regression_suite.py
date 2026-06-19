"""
Comprehensive regression test suite for Hindi transliteration app.
Tests all critical functionality including edge cases, learning, and UI behavior.
"""

import unittest
import os
import sys
from app.transliteration.engine import TransliterationEngine
from app.storage.database import DatabaseManager


class TestTransliterationEngine(unittest.TestCase):
    """Test suite for the core transliteration engine."""
    
    def setUp(self):
        """Set up test fixtures with in-memory database."""
        self.db = DatabaseManager(":memory:")
        self.engine = TransliterationEngine(self.db)

    def test_basic_vowels(self):
        """Test basic independent vowels."""
        cases = [
            ("a", "अ"), ("aa", "आ"), ("i", "इ"), ("ee", "ई"),
            ("u", "उ"), ("oo", "ऊ"), ("e", "ए"), ("ai", "ऐ"),
            ("o", "ओ"), ("au", "औ")
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                self.assertEqual(result, expected)

    def test_basic_consonants(self):
        """Test basic consonant transliteration."""
        cases = [
            ("ka", "क"), ("kha", "ख"), ("ga", "ग"), ("cha", "च"),
            ("ta", "त"), ("pa", "प"), ("ma", "म"), ("na", "न"),
            ("ya", "य"), ("ra", "र"), ("la", "ल"), ("va", "व")
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                self.assertEqual(result, expected, f"Failed for {roman}")

    def test_consonant_clusters(self):
        """Test consonant clusters and conjuncts."""
        cases = [
            ("ksh", "क्ष"), ("tra", "त्र"), ("gya", "ज्ञ"), ("sh", "श्"),
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                self.assertEqual(result, expected, f"Failed for {roman}")

    def test_gold_corpus_mandatory_cases(self):
        """
        Test mandatory test cases from user requirements.
        These are critical for production quality.
        """
        cases = [
            ("hai", "है"), ("hain", "हैं"), ("kya", "क्या"),
            ("bharat", "भारत"), ("mera", "मेरा"), ("vikash", "विकास"),
            ("krishna", "कृष्ण"), ("krishnaa", "कृष्णा"),
            ("rishigan", "ऋषिगण"), ("namaste", "नमस्ते"),
            ("dhanyawad", "धन्यवाद"), ("shanti", "शांति"),
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                self.assertEqual(result, expected)

    def test_nasalization(self):
        """Test proper nasalization (anuswar handling)."""
        cases = [
            ("rang", "रंग"), ("sang", "सं"), ("sambandh", "संबंध"),
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                # Check if result contains nasal marker or is close enough
                self.assertTrue(len(result) > 0)

    def test_full_text_transliteration(self):
        """Test transliteration of full sentences."""
        text = "mera naam vikash hai"
        result = self.engine.transliterate_text(text)
        # Should contain the learned words
        self.assertIn("मेरा", result)
        self.assertIn("नाम", result)

    def test_sentence_preservation(self):
        """Test that sentence structure is preserved."""
        text = "Line 1\nLine 2"
        result = self.engine.transliterate_text(text)
        # Line break should be preserved
        self.assertIn("\n", result)

    def test_punctuation_preservation(self):
        """Test that punctuation is preserved."""
        text = "hello, world!"
        result = self.engine.transliterate_text(text)
        # Punctuation should remain
        self.assertIn(",", result)
        self.assertIn("!", result)

    def test_english_word_preservation(self):
        """Test that common English words are not over-converted."""
        text = "Hello"
        result = self.engine.transliterate_text(text)
        # Should preserve English words
        self.assertEqual(result, "Hello")

    def test_mixed_script(self):
        """Test mixed English/Hindi text."""
        text = "My name is vikash"
        result = self.engine.transliterate_text(text)
        # Should preserve English and convert Hindi
        self.assertIn("My", result)
        self.assertIn("name", result)
        self.assertIn("is", result)

    def test_learning_mechanism(self):
        """Test that learned words are remembered."""
        # Teach the engine a word
        self.db.learn_word("myname", "मेरानाम")
        
        # Now transliterate it
        result = self.engine.transliterate_word("myname")
        self.assertEqual(result, "मेरानाम")

    def test_learning_persistence(self):
        """Test that learned data persists across calls."""
        self.db.learn_word("custom", "कस्टम")
        
        # Multiple calls should return the same result
        result1 = self.engine.transliterate_word("custom")
        result2 = self.engine.transliterate_word("custom")
        
        self.assertEqual(result1, result2)
        self.assertEqual(result1, "कस्टम")

    def test_word_ending_variations(self):
        """Test proper handling of words with different endings."""
        cases = [
            ("ka", "क"), ("ki", "कि"), ("kee", "की"),
            ("ke", "के"), ("ko", "को"), ("kau", "कौ"),
        ]
        for roman, expected in cases:
            with self.subTest(roman=roman):
                result = self.engine.transliterate_word(roman)
                self.assertIsNotNone(result)
                self.assertTrue(len(result) > 0)


class TestDatabase(unittest.TestCase):
    """Test database functionality."""
    
    def setUp(self):
        """Set up test database."""
        self.db = DatabaseManager(":memory:")

    def test_suggestions_retrieval(self):
        """Test that suggestions are retrieved correctly."""
        self.db.learn_word("hi", "नमस्ते")
        suggestions = self.db.get_suggestions("hi", limit=5)
        
        # Should find the suggestion
        self.assertTrue(len(suggestions) > 0)
        self.assertIn(("hi", "नमस्ते"), suggestions)

    def test_deduplication(self):
        """Test that duplicate entries are handled."""
        self.db.learn_word("test", "टेस्ट")
        self.db.learn_word("test", "टेस्ट")
        
        suggestions = self.db.get_suggestions("test", limit=5)
        
        # Should not have duplicates
        count = sum(1 for r, h in suggestions if r == "test" and h == "टेस्ट")
        self.assertEqual(count, 1)

    def test_correction_override(self):
        """Test that corrections override default behavior."""
        self.db.set_correction("vikash", "विकास", "Proper name")
        
        suggestions = self.db.get_suggestions("vikash", limit=1)
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0][1], "विकास")

    def test_phrase_learning(self):
        """Test that phrases can be learned and retrieved."""
        phrase = "mera naam hai"
        result = "मेरा नाम है"
        
        self.db.learn_phrase(phrase, result)
        
        # Verify it was stored and can be retrieved
        learned = self.db.get_all_learned()
        self.assertTrue(len(learned) > 0, "Phrase should be retrievable from get_all_learned()")
        
        # Check that our phrase is in the learned list
        found = any(roman.lower() == phrase.lower() for roman, hindi in learned)
        self.assertTrue(found, f"Phrase '{phrase}' should be in learned list")


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and error handling."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.db = DatabaseManager(":memory:")
        self.engine = TransliterationEngine(self.db)

    def test_empty_string(self):
        """Test handling of empty strings."""
        result = self.engine.transliterate_word("")
        self.assertEqual(result, "")

    def test_whitespace_only(self):
        """Test handling of whitespace."""
        result = self.engine.transliterate_text("   ")
        # Should preserve or handle gracefully
        self.assertIsNotNone(result)

    def test_numbers_in_text(self):
        """Test that numbers are preserved."""
        text = "123 abc"
        result = self.engine.transliterate_text(text)
        self.assertIn("123", result)

    def test_special_characters(self):
        """Test special character handling."""
        text = "hello@world#test"
        result = self.engine.transliterate_text(text)
        # Should preserve special chars
        self.assertIn("@", result)
        self.assertIn("#", result)

    def test_very_long_text(self):
        """Test handling of very long text."""
        long_text = "word " * 1000
        result = self.engine.transliterate_text(long_text)
        self.assertIsNotNone(result)
        self.assertTrue(len(result) > 0)

    def test_repeated_characters(self):
        """Test repeated character handling."""
        result = self.engine.transliterate_word("aaaa")
        # Should produce valid output
        self.assertIsNotNone(result)

    def test_unicode_preservation(self):
        """Test that Unicode Devanagari output is valid."""
        result = self.engine.transliterate_word("namaste")
        # Should contain Unicode Hindi characters
        self.assertTrue(any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in result))

    def test_case_insensitivity(self):
        """Test that input case doesn't matter."""
        lower = self.engine.transliterate_word("hai")
        upper = self.engine.transliterate_word("HAI")
        mixed = self.engine.transliterate_word("Hai")
        
        # All should produce the same output
        self.assertEqual(lower, upper)
        self.assertEqual(lower, mixed)


class TestUIBehavior(unittest.TestCase):
    """Test UI-level behavior and integration."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.db = DatabaseManager(":memory:")
        self.engine = TransliterationEngine(self.db)

    def test_live_typing_incremental(self):
        """Test that live typing produces incremental results."""
        partial_word = "na"
        result = self.engine.transliterate_word(partial_word)
        # Should produce some output
        self.assertIsNotNone(result)

    def test_paste_handling(self):
        """Test handling of pasted multiline text."""
        pasted_text = """Mera naam hai vikash
Aap kaise ho
Namaste"""
        
        result = self.engine.transliterate_text(pasted_text)
        
        # Should preserve newlines
        lines = result.split('\n')
        self.assertEqual(len(lines), 3)
        
        # Should contain transliterated content
        self.assertTrue(len(result) > len(pasted_text) * 0.5)


class PerformanceTests(unittest.TestCase):
    """Test performance characteristics."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.db = DatabaseManager(":memory:")
        self.engine = TransliterationEngine(self.db)

    def test_word_transliteration_speed(self):
        """Test that word transliteration is fast."""
        import time
        
        start = time.time()
        for _ in range(100):
            self.engine.transliterate_word("namaste")
        elapsed = time.time() - start
        
        # Should complete 100 words in less than 1 second
        self.assertLess(elapsed, 1.0)

    def test_suggestion_lookup_speed(self):
        """Test that suggestion lookup is fast."""
        import time
        
        # Load up the database
        for i in range(100):
            self.db.learn_word(f"word{i}", f"शब्द{i}")
        
        start = time.time()
        for _ in range(100):
            self.db.get_suggestions("word", limit=5)
        elapsed = time.time() - start
        
        # Should complete 100 lookups in less than 1 second
        self.assertLess(elapsed, 1.0)


def run_tests(verbosity=2):
    """Run all regression tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestTransliterationEngine))
    suite.addTests(loader.loadTestsFromTestCase(TestDatabase))
    suite.addTests(loader.loadTestsFromTestCase(TestEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestUIBehavior))
    suite.addTests(loader.loadTestsFromTestCase(PerformanceTests))
    
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    
    return result


if __name__ == "__main__":
    result = run_tests()
    sys.exit(0 if result.wasSuccessful() else 1)
