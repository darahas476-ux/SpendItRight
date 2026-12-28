import re, json
import pandas as pd

posts = pd.read_csv("data/final_posts.csv")
tr = posts[posts["split"] == "train"].copy()

STOP = {
    "official","video","full","new","latest","song","songs","2020","2021","2022","2023","2024",
    "creator","shorts","short","viral","trending","status","whatsapp","youtube","india","indian",
    "hindi","tamil","telugu","punjabi","malayalam","kannada","bengali","marathi","english",
    "episode","part","live","stream","channel","subscribe","like","share","comment","watch",
    "with","from","this","that","your","what","when","best","more","here","only","very","make",
    "piyush","gaurav","mashura","suhana","taarak","modi","rahul","gandhi","nibhaana","saathiya",
    "saath","anupama","rishta","carryminati","bhuvan","sourav","joshi","elvish","fukra"
}

from collections import Counter
creator_topics = {}
for cid, grp in tr.groupby("creator_id"):
    blob = " ".join((grp["title"].fillna("") + " " + grp["tags"].fillna("").str.replace("|", " ", regex=False)).tolist()).lower()
    words = [w for w in re.findall(r"[a-z]{3,}", blob) if w not in STOP]
    top = [w for w, _ in Counter(words).most_common(15)]
    creator_topics[cid] = " ".join(top)

with open("data/artifacts/creator_topics.json", "w", encoding="utf-8") as f:
    json.dump(creator_topics, f, indent=2)
print(f"Saved real topic profiles for {len(creator_topics)} creators!")
