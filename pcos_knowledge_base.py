"""Small, curated PCOS educational knowledge base for PCOS Compass.

Content is a plain-language summary of the linked sources, not a complete guideline.
Review source pages periodically before production use.
"""
import re

DOCUMENTS = [
    {
        "source_id": "S1",
        "title": "2025 International evidence-based recommendations for PCOS in adolescents",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11899933/",
        "excerpt": (
            "For adolescents, the guideline describes diagnosis as requiring both menstrual irregularities "
            "(interpreted according to time since menarche) and clinical or biochemical hyperandrogenism, "
            "after considering other conditions that can cause similar features. Adolescents with only one "
            "feature may be considered at increased risk and followed over time. Ovarian ultrasound morphology "
            "and AMH should not be used to diagnose PCOS during adolescence. The authors note that evidence "
            "in adolescents is limited and shared decision-making is important."
        ),
        "keywords": "adolescent teenager teen puberty young people diagnosis ultrasound amh periods menstrual irregularity androgen hyperandrogenism first period menarche",
    },
    {
        "source_id": "S2",
        "title": "2023 International Evidence-based Guideline for PCOS",
        "url": "https://academic.oup.com/jcem/article/108/10/2447/7242360",
        "excerpt": (
            "The international guideline emphasizes using a diagnostic algorithm and considering the person's "
            "life stage. In adolescents, cycle patterns need to be interpreted in relation to time since the "
            "first menstrual period. In adults, diagnosis generally considers a combination of ovulatory "
            "dysfunction, clinical or biochemical androgen excess, and polycystic ovarian morphology, while "
            "excluding other explanations. AMH should not be used as a single diagnostic test."
        ),
        "keywords": "international guideline adult diagnosis criteria irregular cycles ovulation androgens testosterone amh ultrasound evaluation diagnostic algorithm",
    },
    {
        "source_id": "S3",
        "title": "NICHD: PCOS symptoms",
        "url": "https://www.nichd.nih.gov/health/topics/pcos/conditioninfo/symptoms",
        "excerpt": (
            "PCOS-related features can include irregular or absent periods, increased facial or body hair, "
            "persistent acne, oily skin, and darkened or thickened skin patches. Symptoms vary, and some "
            "features can overlap with normal puberty in adolescents. A symptom by itself does not establish "
            "a PCOS diagnosis."
        ),
        "keywords": "symptoms acne hair growth hirsutism hair loss oily skin dark skin patches periods irregular menstruation missed periods puberty",
    },
    {
        "source_id": "S4",
        "title": "NICHD: How PCOS is diagnosed",
        "url": "https://www.nichd.nih.gov/health/topics/pcos/conditioninfo/diagnose",
        "excerpt": (
            "There is no single symptom that establishes PCOS. Healthcare professionals review menstrual "
            "patterns, signs or laboratory evidence of androgen excess, and other possible causes. Diagnostic "
            "approaches differ by age and life stage; current adult criteria should not simply be applied to adolescents."
        ),
        "keywords": "diagnosis testing doctor diagnosis blood tests clinician rule out other conditions adult adolescent symptoms",
    },
    {
        "source_id": "S5",
        "title": "NICHD: PCOS overview and treatment",
        "url": "https://www.nichd.nih.gov/health/topics/pcos",
        "excerpt": (
            "PCOS is a set of reproductive and metabolic features associated with hormonal differences. "
            "Care is individualized and may address the symptoms and health concerns a person is experiencing. "
            "A healthcare professional can discuss options based on the person's age, goals, history, and needs."
        ),
        "keywords": "treatment management medication options metformin birth control care symptoms health concerns",
    },
    {
        "source_id": "S6",
        "title": "2025 International evidence-based recommendations for PCOS in adolescents — lifestyle",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11899933/",
        "excerpt": (
            "For adolescents with PCOS, the guideline supports healthy lifestyle habits while emphasizing "
            "that no one specific diet or type of exercise is recommended over others. Sustainable choices "
            "should reflect the adolescent's preferences and circumstances. A healthy lifestyle can support "
            "health even when weight does not change. Guidance should be sensitive, avoid weight stigma, and "
            "avoid overly restrictive or nutritionally unbalanced eating patterns. Adolescents should be "
            "supported in making healthy choices without assuming that weight loss is necessary."
        ),
        "keywords": "lifestyle healthy habits nutrition eating diet food balanced restrictive weight stigma movement physical activity exercise fitness wellbeing adolescent teenager teen sustainable preferences",
    },

]


STOPWORDS = {"a", "an", "and", "are", "can", "do", "does", "for", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "the", "to", "what", "when", "with", "you", "your", "pcos"}


def _tokens(text):
    return {
        token for token in re.findall(r"[a-z0-9]+", (text or "").lower())
        if token not in STOPWORDS
    }


def retrieve_knowledge(query, limit=4):
    """Return the most relevant curated source excerpts using transparent keyword overlap."""
    query_tokens = _tokens(query)
    if not query_tokens and "pcos" in (query or "").lower():
        return [DOCUMENTS[4]]
    scored = []
    for doc in DOCUMENTS:
        searchable = _tokens(doc["title"] + " " + doc["keywords"] + " " + doc["excerpt"])
        score = len(query_tokens & searchable)
        # Give a modest boost for matching distinctive query terms in the keyword map.
        keyword_tokens = _tokens(doc["keywords"])
        score += 2 * len(query_tokens & keyword_tokens)
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [doc for _, doc in scored[:max(1, min(int(limit), 4))]]
