"""Whole-utterance conversational equivalents. No substring replacements."""
import re
UZBEK={
    "it is raining cats and dogs":"Yomg‘ir chelaklab quyyapti.",
    "it's raining cats and dogs":"Yomg‘ir chelaklab quyyapti.",
    "let's call it a day":"Buguncha shu yerda to‘xtaylik.",
    "let us call it a day":"Buguncha shu yerda to‘xtaylik.",
    "let's get straight to the point":"To‘g‘ridan to‘g‘ri maqsadga o‘taylik.",
    "it's a piece of cake":"Bu juda oson.",
    "break a leg":"Omad tilayman!",
    "better late than never":"Hechdan ko‘ra kech yaxshi.",
    "i'm all ears":"Qulog‘im sizda.",
    "take your time":"Shoshilmang.",
    "never mind":"Hechqisi yo‘q.",
    "you're welcome":"Arzimaydi.",
    "i can't wait":"Intizor bo‘lib kutyapman.",
    "i'm feeling under the weather":"Biroz mazam yo‘q.",
    "so far so good":"Hozircha hammasi joyida.",
    "let's take a break":"Biroz dam olaylik.",
}

def phrase(line):
    key=re.sub(r'\s+',' ',line.strip().lower().replace('’',"'").replace('‘',"'"))
    if key.endswith('?'):return None
    return UZBEK.get(key.rstrip(' .!…'))
