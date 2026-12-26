"""An inspectable text router. Similarity is evidence, never a probability."""
from collections import Counter
from math import log, sqrt
import re


EXAMPLES = {
    "timeouts": [
        "timeout timeouts timed out deadline missed deadlines",
        "requests expired without a response",
        "how many calls went unanswered",
        "which calls reached the time limit",
    ],
    "rejections": [
        "rejected rejections rejection eligibility declined declines denied",
        "business rules turned down applications",
        "how many applications were refused",
        "count ineligible groups",
    ],
    "latency": [
        "slow latency p95 slower duration delayed slowest",
        "how long did responses take",
        "response time percentile",
        "tail speed of completed calls",
    ],
}
IGNORE = set("a of the how are is did were what many went in without which do show did have".split())


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class Index:
    def __init__(self, documents):
        self.bags = [(tag, tokens(content) - IGNORE) for tag, content in documents]
        df = Counter(token for _, bag in self.bags for token in bag)
        self.idf = {t: 1 + log((1 + len(self.bags)) / (1 + freq)) for t, freq in df.items()}

    def weight(self, words):
        return sum(self.idf[t] ** 2 for t in sorted(words))

    def choose(self, text, minimum=.24, gap=.06):
        q = tokens(text) & self.idf.keys()
        if not q:
            return None
        scores = Counter()
        for tag, bag in self.bags:
            cosine = self.weight(q & bag) / sqrt(self.weight(q) * self.weight(bag))
            scores[tag] = max(scores[tag], cosine)
        best, score = scores.most_common(1)[0]
        runner_up = max((v for k, v in scores.items() if k != best), default=0)
        return best if score >= minimum and score - runner_up >= gap else None


ROUTER = Index((key, sentence) for key, phrases in EXAMPLES.items() for sentence in phrases)
