from analyze import analyze_text
word_set = {
    "apple",
    "book",
    "run",
    "take"
}

phrase_set = {
    "take care of",
    "look for"
}
def test_analyze_known_sentence():
   
    result=analyze_text("I was running and took care of my dogs",word_set,phrase_set)
    assert result["found_phrases"]==["take care of"]
    assert result["expected_words"]==["run"]
    assert result["unknown_words"]==["dog"]
    assert result["coverage"]==75.0
def test_analyze_empty_text():
    
    result=analyze_text("",word_set,phrase_set)
    assert result["surface_tokens"]==[]
    assert result["unknown_words"]==[]
    assert result["coverage"]==0
def test_analyze_only_ignored_words():
    
    result=analyze_text("I am in the",word_set,phrase_set,)
    assert result["expected_words"]==[]
    assert result["unknown_words"]==[]
    assert result["coverage"]==0
def test_analyze_repeated_expected_word():
    
    result=analyze_text("I was running and running",word_set,phrase_set,)
    assert result["expected_words"]==["run","run"]
    assert result["expected_word_frequency"] == {"run": 2}
    assert result["coverage"] == 100.0
def test_phrase_words_are_not_counted_as_single_words():
    

    result = analyze_text(
        "I take care of my dog",
        word_set,
        phrase_set,
    )

    assert result["found_phrases"] == ["take care of"]
    assert result["expected_words"] == []
    assert result["unknown_words"] == ["dog"]
    assert result["phrase_frequency"] == {"take care of": 1}
    assert result["coverage"] == 66.7
def test_analyze_only_expected_words():
    
    result=analyze_text(
        "Apple and books",
        word_set,
        phrase_set,
    )
    assert result["found_phrases"]==[]
    assert result["expected_words"]==["apple", "book"]
    assert result["unknown_words"]==[]
    assert result["coverage"]==100.0
def test_analyze_repetead_phrase():
    
    result=analyze_text(
        "I took care of my dog and took care of my cat.",
        word_set,phrase_set,
    )
    assert result["found_phrases"]==[
       
        "take care of"
    ]
    assert result["phrase_frequency"]=={
        "take care of": 2
    } 
    assert result["unknown_words"]==["dog","cat"]
    assert result["coverage"]==66.7
def test_analyze_only_unknown_words():
    result=analyze_text(
        "The dogs chase the cats.",
        word_set,
        phrase_set,
    )
    assert result["expected_words"]==[]
    assert result["unknown_words"]==["dog","chase","cat"]
    assert result["coverage"]==0.0


def test_analyze_uppercase_punctuation_and_numbers():
    
    result=analyze_text(
        "APPLE, books, 123!",
        word_set,
        phrase_set,
    )
    assert result["surface_tokens"]==["apple","books"]
    assert result["expected_words"]==["apple","book"]
    assert result["unknown_words"]==[]
    assert result["coverage"]==100.0
def test_analyze_prper_nouns():
    
    result=analyze_text(
        "John bought a book in London.",
        word_set,
        phrase_set,
    )
    assert result["proper_nouns"]==["john","london"]
    assert result["expected_words"]==["book"]
    assert result["unknown_words"]==["buy"]
    assert result["coverage"]==50.0