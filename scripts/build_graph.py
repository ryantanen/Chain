#!/usr/bin/env python3
"""
Builds a high-coverage compound-word and two-word-phrase graph from:
  1. WordNet 2-word English lemmas (filtered by Zipf frequency to drop Latin/jargon)
  2. Closed English compounds extracted from wordfreq top 50k
  3. Curated everyday, sports, and modern two-word phrases (e.g. "pick six")
Plus curated daily puzzles with verified BFS Par scores for ChainPar.
"""
import json
import os
from collections import defaultdict, deque
from nltk.corpus import wordnet as wn
from wordfreq import top_n_list, zipf_frequency

BLOCKED_PARTS = {
    "con", "pro", "pre", "sub", "dis", "mis", "per", "com", "par", "ter",
    "ver", "ant", "ion", "ing", "ers", "est", "ful", "ity", "ous", "ive",
    "ate", "ish", "ism", "ist", "ize", "ess", "ent", "ble", "ary", "ory",
    "dom", "let", "non", "mal", "ben", "uni", "tri", "bio", "geo", "eco",
    "neo", "iso", "pan", "syn", "sym", "dia", "ana", "epi", "hyp", "met",
    "mon", "pol", "tel", "the", "and", "for", "not", "but", "are", "was",
    "has", "had", "her", "his", "its", "our", "she", "you", "who", "how",
    "why", "all", "any", "can", "did", "get", "got", "may", "now", "own",
    "too", "use", "yet", "nor", "via", "etc", "ere", "tho", "thy", "yon",
    "oft", "aye", "nay", "yea", "ugh", "hmm", "ooh", "aah", "aha", "huh",
    "wow", "yay", "meh", "duh", "hey", "bye", "les", "des", "del", "los",
    "las", "san", "van", "von", "der", "den", "das", "die", "und", "sur",
    "aux", "son", "ton", "que", "qui", "une", "inc", "ltd", "llc", "org",
    "net", "gov", "edu", "www", "http", "inter", "intra", "ultra", "hyper",
    "micro", "macro", "multi", "trans", "counter", "extra", "infra", "quasi",
    "semi", "anti", "auto", "meta", "mega", "mini", "mono", "omni", "para",
    "poly", "post", "tele", "vice", "pseudo", "crypto", "cyber", "electro",
    "hydro", "neuro", "proto", "psycho", "retro", "socio", "thermo",
    "able", "ible", "ment", "ness", "ward", "wise", "less", "hood", "some",
    "self", "ever", "more", "most", "much", "very", "just", "only", "also",
    "even", "than", "then", "that", "this", "with", "from", "into", "onto",
    "upon", "here", "there", "where", "when", "what", "which", "while",
    "whose", "whom", "been", "being", "have", "does", "done", "will",
    "would", "could", "should", "shall", "might", "must", "need", "their",
    "them", "they", "these", "those", "your", "ours", "mine", "hers", "him",
}

ALLOW_SHORT = {
    "sun", "ice", "hot", "dog", "cat", "car", "bus", "box", "key", "cup",
    "tea", "bar", "bed", "red", "air", "sea", "sky", "fly", "day", "war",
    "art", "bag", "bat", "bay", "bee", "big", "bow", "boy", "bug", "cab",
    "can", "cap", "cow", "cry", "cut", "dam", "den", "die", "dig", "dry",
    "ear", "egg", "end", "eye", "fan", "far", "fat", "fig", "fin", "fit",
    "fix", "fog", "fox", "fry", "fun", "fur", "gap", "gas", "gem", "gin",
    "god", "gum", "gun", "gut", "gym", "ham", "hat", "hay", "hen", "hit",
    "hog", "hop", "hub", "hug", "hut", "ink", "inn", "jam", "jar", "jaw",
    "jay", "jet", "job", "jog", "joy", "jug", "keg", "kid", "kin", "kit",
    "lab", "lap", "law", "lay", "led", "leg", "lid", "lie", "lip", "lit",
    "log", "lot", "low", "mad", "man", "map", "mat", "mix", "mob", "mop",
    "mud", "mug", "nap", "net", "new", "nod", "nut", "oak", "oar", "oat",
    "odd", "oil", "old", "one", "opt", "orb", "owl", "pad", "pal", "pan",
    "pat", "paw", "pay", "pea", "peg", "pen", "pet", "pie", "pig", "pin",
    "pit", "pod", "pop", "pot", "pro", "pub", "pug", "pun", "pup", "rag",
    "ram", "rap", "rat", "raw", "ray", "rib", "rig", "rim", "rip", "rob",
    "rod", "row", "rub", "rug", "rum", "run", "rut", "sad", "saw", "set",
    "sin", "sip", "sit", "six", "ski", "sly", "sob", "son", "sow", "soy",
    "spa", "spy", "sub", "sum", "tab", "tag", "tan", "tap", "tar", "tax",
    "ten", "tie", "tin", "tip", "toe", "ton", "top", "tow", "toy", "try",
    "tub", "tug", "two", "van", "vat", "vet", "vow", "wag", "wax", "way",
    "web", "wed", "wet", "wig", "win", "wit", "wok", "zoo", "out", "off",
}

# Everyday, modern, sports, and pop-culture phrases not always in WordNet
CURATED_PHRASES = [
    # Sports & Games
    ("pick", "six"), ("pick", "up"), ("pick", "pocket"), ("pick", "axe"),
    ("pick", "me"), ("pick", "off"), ("pick", "out"), ("pick", "over"),
    ("ice", "pick"), ("tooth", "pick"), ("guitar", "pick"), ("nit", "pick"),
    ("draft", "pick"), ("first", "pick"), ("top", "pick"), ("lock", "pick"),
    ("six", "pack"), ("six", "feet"), ("six", "flags"), ("six", "string"),
    ("deep", "six"), ("big", "six"), ("final", "four"), ("sweet", "sixteen"),
    ("elite", "eight"), ("free", "throw"), ("slam", "dunk"), ("home", "run"),
    ("grand", "slam"), ("hat", "trick"), ("red", "card"), ("yellow", "card"),
    ("first", "down"), ("touch", "down"), ("field", "goal"), ("extra", "point"),
    ("hail", "mary"), ("fast", "break"), ("full", "court"), ("box", "out"),
    ("time", "out"), ("power", "play"), ("penalty", "box"), ("photo", "finish"),
    ("dark", "horse"), ("wild", "card"), ("game", "winner"), ("bench", "press"),
    ("dead", "lift"), ("pull", "up"), ("push", "up"), ("sit", "up"),
    ("warm", "up"), ("cool", "down"), ("lay", "up"), ("tip", "off"),
    ("kick", "off"), ("face", "off"), ("play", "off"), ("walk", "off"),
    ("shut", "out"), ("knock", "out"), ("strike", "out"), ("foul", "ball"),
    ("fly", "ball"), ("ground", "ball"), ("curve", "ball"), ("fast", "ball"),
    ("hole", "in"), ("par", "three"), ("par", "four"), ("par", "five"),
    ("golf", "cart"), ("golf", "club"), ("golf", "ball"), ("golf", "course"),
    ("tee", "box"), ("tee", "time"), ("tee", "shot"), ("green", "jacket"),
    ("world", "series"), ("super", "bowl"), ("world", "cup"), ("march", "madness"),
    ("fantasy", "football"), ("fantasy", "league"), ("draft", "day"), ("game", "day"),
    ("game", "plan"), ("game", "show"), ("game", "over"), ("game", "boy"),
    ("board", "game"), ("video", "game"), ("card", "game"), ("mind", "game"),
    ("word", "game"), ("end", "game"), ("fair", "game"), ("home", "game"),

    # Everyday & Pop Culture
    ("ice", "cream"), ("cream", "cheese"), ("cheese", "cake"), ("cake", "walk"),
    ("coffee", "table"), ("coffee", "shop"), ("coffee", "cup"), ("coffee", "bean"),
    ("table", "tennis"), ("tennis", "court"), ("court", "room"), ("room", "service"),
    ("hot", "dog"), ("dog", "park"), ("park", "bench"), ("press", "box"),
    ("box", "office"), ("office", "chair"), ("high", "school"), ("school", "bus"),
    ("bus", "stop"), ("stop", "sign"), ("sign", "language"), ("credit", "card"),
    ("show", "time"), ("time", "zone"), ("black", "hole"), ("red", "carpet"),
    ("green", "tea"), ("tea", "bag"), ("gold", "rush"), ("rush", "hour"),
    ("hour", "glass"), ("paper", "clip"), ("key", "chain"), ("chain", "reaction"),
    ("fast", "food"), ("food", "court"), ("food", "truck"), ("fire", "truck"),
    ("truck", "stop"), ("star", "wars"), ("front", "page"), ("page", "turner"),
    ("rock", "star"), ("pop", "star"), ("movie", "star"), ("peanut", "butter"),
    ("butter", "knife"), ("apple", "pie"), ("pie", "chart"), ("bar", "code"),
    ("code", "red"), ("french", "fry"), ("deep", "end"), ("blind", "date"),
    ("date", "night"), ("night", "owl"), ("early", "bird"), ("cold", "war"),
    ("civil", "war"), ("cup", "cake"), ("walk", "out"), ("out", "law"),
    ("law", "suit"), ("suit", "case"), ("case", "study"), ("study", "hall"),
    ("hall", "pass"), ("pass", "word"), ("word", "play"), ("play", "ground"),
    ("ground", "hog"), ("hog", "wild"), ("wild", "fire"), ("fire", "alarm"),
    ("alarm", "clock"), ("clock", "work"), ("work", "out"), ("burn", "out"),
    ("check", "out"), ("check", "in"), ("sign", "up"), ("log", "in"),
    ("stand", "up"), ("wake", "up"), ("break", "up"), ("make", "up"),
    ("grow", "up"), ("show", "up"), ("set", "up"), ("clean", "up"),
    ("dress", "up"), ("mix", "up"), ("hang", "up"), ("back", "up"),
    ("give", "up"), ("look", "up"), ("pop", "up"), ("start", "up"),
    ("step", "up"), ("turn", "up"), ("wind", "up"), ("wrap", "up"),
    ("sun", "flower"), ("flower", "pot"), ("pot", "luck"), ("luck", "charm"),
    ("snow", "ball"), ("ball", "room"), ("ball", "park"), ("moon", "light"),
    ("light", "house"), ("house", "boat"), ("star", "fish"), ("fish", "bowl"),
    ("fish", "tank"), ("black", "bird"), ("bird", "cage"), ("bed", "room"),
    ("room", "mate"), ("rain", "bow"), ("tooth", "brush"), ("brush", "fire"),
    ("water", "fall"), ("water", "park"), ("back", "pack"), ("pack", "rat"),
    ("key", "board"), ("board", "walk"), ("side", "walk"), ("walk", "way"),
    ("road", "trip"), ("trip", "wire"), ("dream", "team"), ("team", "work"),
    ("heart", "break"), ("break", "down"), ("down", "town"), ("town", "hall"),
    ("best", "friend"), ("friend", "zone"), ("zone", "out"), ("first", "class"),
    ("class", "room"), ("red", "flag"), ("flag", "ship"), ("ship", "wreck"),
    ("green", "light"), ("light", "bulb"), ("light", "year"), ("light", "speed"),
    ("black", "friday"), ("friday", "night"), ("night", "club"), ("club", "house"),
    ("house", "party"), ("party", "line"), ("line", "up"), ("up", "date"),
    ("out", "side"), ("side", "kick"), ("side", "bar"), ("bar", "stool"),
    ("stool", "pigeon"), ("pigeon", "hole"), ("hole", "card"), ("card", "shark"),
    ("shark", "tank"), ("tank", "top"), ("top", "hat"), ("hat", "box"),
    ("top", "secret"), ("secret", "agent"), ("agent", "orange"), ("orange", "juice"),
    ("juice", "box"), ("soda", "pop"), ("pop", "corn"), ("corn", "dog"),
    ("corn", "bread"), ("bread", "box"), ("soap", "opera"), ("opera", "house"),
    ("white", "house"), ("green", "house"), ("tree", "house"), ("dog", "house"),
    ("fire", "house"), ("glass", "house"), ("safe", "house"), ("open", "house"),
    ("full", "house"), ("power", "house"), ("power", "plant"), ("house", "plant"),
    ("plant", "life"), ("life", "boat"), ("life", "guard"), ("life", "line"),
    ("life", "style"), ("life", "time"), ("time", "line"), ("time", "table"),
    ("time", "machine"), ("machine", "gun"), ("gun", "fire"), ("gun", "shot"),
    ("shot", "glass"), ("wine", "glass"), ("sun", "glass"), ("eye", "glass"),
    ("eye", "ball"), ("eye", "brow"), ("eye", "candy"), ("candy", "bar"),
    ("candy", "cane"), ("sugar", "cane"), ("sugar", "rush"), ("sugar", "cube"),
    ("ice", "cube"), ("ice", "box"), ("ice", "age"), ("stone", "age"),
    ("stone", "cold"), ("cold", "brew"), ("cold", "case"), ("cold", "play"),
    ("cold", "turkey"), ("cold", "feet"), ("big", "foot"), ("foot", "ball"),
    ("foot", "print"), ("blue", "print"), ("blue", "berry"), ("blue", "bird"),
    ("blue", "cheese"), ("blue", "moon"), ("blue", "sky"), ("sky", "line"),
    ("sky", "light"), ("sky", "dive"), ("dive", "bar"), ("dive", "bomb"),
    ("time", "bomb"), ("bomb", "shell"), ("shell", "fish"), ("shell", "game"),
    ("sea", "shell"), ("sea", "food"), ("sea", "horse"), ("horse", "power"),
    ("horse", "shoe"), ("shoe", "box"), ("shoe", "lace"), ("shoe", "horn"),
    ("french", "horn"), ("french", "toast"), ("french", "press"), ("french", "door"),
    ("door", "bell"), ("door", "knob"), ("door", "mat"), ("door", "step"),
    ("door", "way"), ("front", "door"), ("back", "door"), ("trap", "door"),
    ("next", "door"), ("door", "stop"), ("pit", "stop"), ("rest", "stop"),
    ("full", "stop"), ("stop", "watch"), ("stop", "light"), ("watch", "dog"),
    ("watch", "tower"), ("clock", "tower"), ("water", "tower"), ("bell", "tower"),
]


def build_graph():
    edges = defaultdict(set)

    # 1. WordNet two-word English lemmas (filtered by Zipf frequency)
    wn_count = 0
    for syn in wn.all_synsets():
        for lemma in syn.lemmas():
            name = lemma.name().lower()
            if name.count("_") != 1:
                continue
            a, b = name.split("_")
            if not (a.isalpha() and b.isalpha() and a.isascii() and b.isascii()):
                continue
            if len(a) < 2 or len(b) < 2 or len(a) > 14 or len(b) > 14 or a == b:
                continue
            # Require both words to be genuine everyday English words (strips Latin/obscure jargon)
            za = zipf_frequency(a, "en")
            zb = zipf_frequency(b, "en")
            if za < 3.9 or zb < 3.9:
                continue
            # Skip function-word-only pairs like "of the", "in a"
            if a in {"the", "and", "for", "with", "from", "that", "this", "his", "her", "its", "our", "your", "their"}:
                continue
            if b in {"the", "and", "for", "with", "from", "that", "this", "his", "her", "its", "our", "your", "their"}:
                continue
            if b not in edges[a]:
                edges[a].add(b)
                wn_count += 1

    # 2. Closed English compounds from wordfreq top 120,000 + all WordNet single-word lemmas
    top_words = top_n_list("en", 120000)
    wn_single_words = {
        lemma.name().lower()
        for syn in wn.all_synsets()
        for lemma in syn.lemmas()
        if "_" not in lemma.name()
    }
    alpha_words = {
        w for w in (set(top_words) | wn_single_words)
        if w.isalpha() and w.isascii() and w.islower() and len(w) >= 3
    }
    valid_parts = set()
    for w in alpha_words:
        if len(w) == 3:
            if w in ALLOW_SHORT:
                valid_parts.add(w)
        else:
            if w in BLOCKED_PARTS:
                continue
            if zipf_frequency(w, "en") >= 4.2:
                valid_parts.add(w)

    closed_count = 0
    for w in alpha_words:
        if len(w) < 6 or len(w) > 16:
            continue
        # Must either be a real WordNet dictionary word or reasonably common in wordfreq (>= 2.0)
        if w not in wn_single_words and zipf_frequency(w, "en") < 2.0:
            continue
        if w.endswith("s") and w[:-1] in alpha_words:
            continue
        if w.endswith("ed") and (w[:-2] in alpha_words or w[:-1] in alpha_words):
            continue
        if w.endswith("ing") and (w[:-3] in alpha_words or (w[:-3] + "e") in alpha_words):
            continue
        if w.endswith("ly") and w[:-2] in alpha_words:
            continue

        best_split = None
        best_score = -1.0
        for i in range(3, len(w) - 2):
            p1, p2 = w[:i], w[i:]
            if p1 in valid_parts and p2 in valid_parts and p1 != p2:
                if p2.endswith("s") and len(p2) > 3 and p2[:-1] in valid_parts and p2 not in {
                    "glass", "grass", "press", "cross", "class", "dress", "chess", "brass",
                    "bless", "stress", "news", "lens", "pass", "mass", "boss", "loss",
                    "moss", "toss", "kiss", "miss", "hiss", "less", "mess", "fuss",
                }:
                    continue
                score = min(zipf_frequency(p1, "en"), zipf_frequency(p2, "en"))
                if score > best_score:
                    best_score = score
                    best_split = (p1, p2)

        if best_split:
            p1, p2 = best_split
            if p2 not in edges[p1]:
                edges[p1].add(p2)
                closed_count += 1

    # 3. Curated everyday / sports / modern phrases
    curated_count = 0
    for a, b in CURATED_PHRASES:
        a, b = a.lower().strip(), b.lower().strip()
        if a and b and a != b and b not in edges[a]:
            edges[a].add(b)
            curated_count += 1

    rev_edges = defaultdict(set)
    for a, bs in edges.items():
        for b in bs:
            rev_edges[b].add(a)

    all_nodes = set(edges.keys()) | set(rev_edges.keys())
    total_edges = sum(len(v) for v in edges.values())
    print(f"Graph built: {len(all_nodes)} nodes, {total_edges} directed edges "
          f"(WordNet: {wn_count}, closed: {closed_count}, curated: {curated_count})")
    print(f"Sample check — pick -> {sorted(edges['pick'])[:15]}")

    def shortest_path(start, end, max_depth=7):
        if start == end:
            return [start]
        q = deque([(start, [start])])
        visited = {start}
        while q:
            cur, path = q.popleft()
            if len(path) - 1 >= max_depth:
                continue
            for nxt in sorted(edges.get(cur, ())):
                if nxt == end:
                    return path + [nxt]
                if nxt not in visited:
                    visited.add(nxt)
                    q.append((nxt, path + [nxt]))
        return None

    def count_paths_up_to(start, end, max_steps, limit=15):
        found = []
        q = deque([(start, [start])])
        while q and len(found) < limit:
            cur, path = q.popleft()
            if len(path) - 1 >= max_steps:
                continue
            for nxt in edges.get(cur, ()):
                if nxt in path:
                    continue
                if nxt == end:
                    found.append(path + [nxt])
                    if len(found) >= limit:
                        break
                elif len(path) < max_steps:
                    q.append((nxt, path + [nxt]))
        return found

    candidate_pairs = [
        ("snow", "service"),
        ("gold", "glass"),
        ("hot", "bench"),
        ("coffee", "court"),
        ("high", "language"),
        ("sun", "house"),
        ("ice", "walk"),
        ("credit", "time"),
        ("fast", "yard"),
        ("red", "sign"),
        ("pick", "pack"),
        ("front", "box"),
        ("night", "bird"),
        ("paper", "line"),
        ("star", "tank"),
        ("fire", "watch"),
        ("moon", "way"),
        ("peanut", "fly"),
        ("green", "pot"),
        ("alarm", "place"),
        ("apple", "chart"),
        ("key", "reaction"),
        ("dream", "work"),
        ("road", "wire"),
        ("sweet", "brush"),
        ("blue", "cake"),
        ("rock", "aid"),
        ("world", "board"),
        ("golf", "jacket"),
        ("slam", "ball"),
        ("blind", "club"),
        ("french", "bell"),
        ("sugar", "age"),
        ("tooth", "truck"),
        ("time", "gun"),
    ]

    puzzles = []
    seen_pairs = set()
    for start, end in candidate_pairs:
        if (start, end) in seen_pairs:
            continue
        sp = shortest_path(start, end, max_depth=6)
        if not sp:
            continue
        par = len(sp) - 1
        if par < 3 or par > 5:
            continue
        if any(zipf_frequency(w, "en") < 4.3 for w in sp):
            continue
        alt_paths = count_paths_up_to(start, end, par + 1, limit=12)
        if len(alt_paths) < 2:
            continue
        seen_pairs.add((start, end))
        puzzles.append({
            "id": f"{start}-{end}",
            "start": start,
            "end": end,
            "par": par,
            "optimalPath": sp,
            "altPathCount": len(alt_paths),
        })

    # Auto-mine more crisp Par 3–4 daily puzzles from high-frequency hubs
    hub_nodes = sorted(
        [n for n in all_nodes if len(edges.get(n, ())) >= 6 and len(rev_edges.get(n, ())) >= 4 and zipf_frequency(n, "en") >= 5.0 and len(n) >= 3],
        key=lambda x: -zipf_frequency(x, "en")
    )[:90]

    for i, s in enumerate(hub_nodes):
        if len(puzzles) >= 60:
            break
        for e in hub_nodes[(i * 11 + 17) % len(hub_nodes):] + hub_nodes[:(i * 11 + 17) % len(hub_nodes)]:
            if s == e or (s, e) in seen_pairs:
                continue
            sp = shortest_path(s, e, max_depth=5)
            if not sp:
                continue
            par = len(sp) - 1
            if par not in (3, 4):
                continue
            if any(zipf_frequency(w, "en") < 4.7 for w in sp):
                continue
            alt_paths = count_paths_up_to(s, e, par + 1, limit=12)
            if len(alt_paths) >= 3:
                seen_pairs.add((s, e))
                puzzles.append({
                    "id": f"{s}-{e}",
                    "start": s,
                    "end": e,
                    "par": par,
                    "optimalPath": sp,
                    "altPathCount": len(alt_paths),
                })
                break

    print(f"Generated {len(puzzles)} verified daily puzzles:")
    for p in puzzles[:10]:
        print(f"  {p['start'].upper()} -> {p['end'].upper()} (Par {p['par']}): {' -> '.join(p['optimalPath'])}")

    os.makedirs("/home/ubuntu/repos/chainpar/src/data", exist_ok=True)
    adj = {k: sorted(v) for k, v in sorted(edges.items()) if v}
    with open("/home/ubuntu/repos/chainpar/src/data/graph.json", "w") as f:
        json.dump(adj, f, separators=(",", ":"))
    with open("/home/ubuntu/repos/chainpar/src/data/puzzles.json", "w") as f:
        json.dump(puzzles, f, indent=2)

    graph_kb = os.path.getsize("/home/ubuntu/repos/chainpar/src/data/graph.json") / 1024
    print(f"Wrote src/data/graph.json ({graph_kb:.1f} KB) and src/data/puzzles.json ({len(puzzles)} puzzles)")


if __name__ == "__main__":
    build_graph()
