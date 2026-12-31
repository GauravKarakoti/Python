#!/usr/bin/env python
import spacy
import string
class detokenizer:
    """This class is an attempt to detokenize spaCy tokenized sentence"""
    def __init__(self, model="en_core_web_sm"):
        self.nlp = spacy.load(model)
    def __call__(self, tokens: list):
        """Call this method to get list of detokenized words"""
        while self._connect_next_token_pair(tokens):
            pass
        return tokens
    def get_sentence(self, tokens: list) -> str:
        """Call this method to get detokenized sentence"""
        return " ".join(self(tokens))
    def _connect_next_token_pair(self, tokens: list):
        i = self._find_first_pair(tokens)
        if i == -1:
            return False
        tokens[i] = tokens[i] + tokens[i+1]
        tokens.pop(i+1)
        return True
    def _find_first_pair(self, tokens):
        if len(tokens) <= 1:
            return -1
        for i in range(len(tokens)-1):
            if self._would_spaCy_join(tokens, i):
                return i
        return -1
    def _would_spaCy_join(self, tokens, index):
        """
        Check whether the sum of lengths of spaCy tokenized words is equal to the length of joined and then spaCy tokenized words...

        In other words, we say we should join only if the join is reversible.
        eg.:
            for the text ["The", "man", "."]
            we would join "man" with "."
            but wouldn't join "The" with "man."
        """
        left_part = tokens[index]
        right_part = tokens[index+1]
        length_before_join = len(self.nlp(left_part)) + len(self.nlp(right_part))
        length_after_join = len(self.nlp(left_part + right_part))
        if self.nlp(left_part)[-1].text in string.punctuation:
            return False
        return length_before_join == length_after_join