"""Development examples for previously unsupported notation; human review pending."""
import pytest
from analyze import analyze_text

@pytest.mark.parametrize('phrase,text,span',[
 ('a piece of＋不可算名詞','She gave me a piece of useful information.','a piece of useful information'),
 ('make certain (that... 〔of ～ ; wh-...〕)','Please make certain that the door is locked.','make certain that the door is locked'),
 ('make certain (that... 〔of ～ ; wh-...〕)','We must make certain of the facts.','make certain of the facts'),
 ('make certain (that... 〔of ～ ; wh-...〕)','Please make certain where the meeting is.','make certain where the meeting is'),
 ('make sure （that ...〔of ～ ; wh- ...〕）','Please make sure that the door is locked.','make sure that the door is locked'),
 ('make sure （that ...〔of ～ ; wh- ...〕）','Please make sure of the facts.','make sure of the facts'),
 ('make sure （that ...〔of ～ ; wh- ...〕）','Please make sure where the meeting is.','make sure where the meeting is'),
 ('(on (the) one hand ～,) on the other hand ...','On the other hand, it is expensive.','On the other hand, it is expensive'),
 ('(on (the) one hand ～,) on the other hand ...','On the one hand, it is cheap; on the other hand, it is fragile.','On the one hand, it is cheap; on the other hand, it is fragile'),
 ('all the 比較級 (...)','The news made the result all the more surprising.','all the more surprising'),
 ('all the 比較級 (...)','I like it all the better.','all the better'),
 ('～ one thing, ... another','Knowing the rules is one thing; applying them is another.','Knowing the rules is one thing; applying them is another'),
 ('the number of ～ （複数形）','The number of students increased.','The number of students'),
 ('for one thing ～ (, for another ...)','For one thing, it is cheap.','For one thing, it is cheap'),
 ('for one thing ～ (, for another ...)','For one thing, it is cheap; for another, it is durable.','For one thing, it is cheap; for another, it is durable'),
 ('drop in (on 人 ; at 場所)','We dropped in on the new teacher.','dropped in on the new teacher'),
 ('drop in (on 人 ; at 場所)','We dropped in at the local office.','dropped in at the local office'),
 ('regard A as B','The plants were regarded as poisonous.','were regarded as poisonous'),
 ('regard A as B','They regarded the new teacher as a hero.','regarded the new teacher as a hero'),
 ('play a part 〔role〕 in ～','They play an increasing part in the new system.','play an increasing part in the new system'),
])
def test_notation_positive(phrase,text,span):
    data=analyze_text(text,set(),{phrase})
    assert [m['text'] for m in data['phrase_matches']]==[span]
    m=data['phrase_matches'][0]
    assert text[m['start_char']:m['end_char']]==span

@pytest.mark.parametrize('phrase,text',[
 ('a piece of＋不可算名詞','She gave me a piece of the books.'),
 ('the number of ～ （複数形）','The number of a student increased.'),
 ('all the 比較級 (...)','All the interesting stories were read.'),
 ('all the 比較級 (...)','All the best students attended.'),
 ('(on (the) one hand ～,) on the other hand ...','On the other hand, the red cars.'),
 ('for one thing ～ (, for another ...)','For one thing, the blue sky.'),
 ('～ one thing, ... another','One thing stood beside another.'),
 ('regard A as B','The plants were regarded. As poisonous as these plants are, avoid them.'),
 ('play a part 〔role〕 in ～','They play an increasing game in the park.'),
])
def test_notation_negative(phrase,text):
    assert analyze_text(text,set(),{phrase})['phrase_matches']==[]
