"""Word lists and guess scoring."""

import random
from collections import Counter
from enum import Enum
from functools import lru_cache
from pathlib import Path

MIN_LENGTH = 5
MAX_LENGTH = 8

DATA_DIR = Path(__file__).parent / "data"


class LetterStatus(str, Enum):
    CORRECT = "correct"  # right letter, right spot (green)
    PRESENT = "present"  # in the word, wrong spot (yellow)
    ABSENT = "absent"  # not in the word (gray)


@lru_cache(maxsize=1)
def dictionary() -> frozenset[str]:
    """All acceptable guesses (5-8 letters), lowercase."""
    with open(DATA_DIR / "dictionary.txt") as f:
        return frozenset(line.strip() for line in f if line.strip())


@lru_cache(maxsize=None)
def answers(length: int) -> tuple[str, ...]:
    """Curated list of common, non-plural answer words of the given length."""
    with open(DATA_DIR / f"answers_{length}.txt") as f:
        words = tuple(line.strip() for line in f if line.strip())
    valid = dictionary()
    # Every answer must also be guessable.
    return tuple(w for w in words if len(w) == length and w in valid)


def random_answer(length: int) -> str:
    return random.choice(answers(length))


def is_valid_word(word: str) -> bool:
    return word.lower() in dictionary()


def score_guess(guess: str, answer: str) -> list[LetterStatus]:
    """Return per-letter feedback, handling repeated letters like Wordle.

    Exact matches are claimed first; remaining answer letters are then
    handed out left-to-right as "present". A letter guessed more times than
    it appears in the answer is marked absent for the extra occurrences.
    """
    guess = guess.lower()
    answer = answer.lower()
    if len(guess) != len(answer):
        raise ValueError("guess and answer must be the same length")

    result = [LetterStatus.ABSENT] * len(guess)
    remaining = Counter()

    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            result[i] = LetterStatus.CORRECT
        else:
            remaining[a] += 1

    for i, g in enumerate(guess):
        if result[i] is LetterStatus.CORRECT:
            continue
        if remaining[g] > 0:
            result[i] = LetterStatus.PRESENT
            remaining[g] -= 1

    return result
