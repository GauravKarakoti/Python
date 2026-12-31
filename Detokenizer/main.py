import spacy
from detokenizer_class import detokenizer
dt = detokenizer()
sentence = "I am the man, who dont dont know. And who won't. be doing"
nlp = spacy.load("en_core_web_sm")
spaCy_tokenized = nlp(sentence)
string_tokens = [a.text for a in spaCy_tokenized]
detokenized_sentence = dt.get_sentence(string_tokens)
list_of_words = dt(string_tokens)
print("Sentence: ", sentence)
print("Detokenized Sentence: ", detokenized_sentence)
print("String Tokens: ", string_tokens)
print("List of Words: ", list_of_words)