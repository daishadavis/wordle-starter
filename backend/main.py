import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import words
from storage import Game, GameStore

GameStatus = Literal["in_progress", "won", "lost"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = GameStore()
    words.dictionary()  # warm the word list cache
    yield


app = FastAPI(title="Wordle API", lifespan=lifespan)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- dependencies (overridable in tests) ----------

def get_store(request: Request) -> GameStore:
    return request.app.state.store


def get_answer_picker() -> Callable[[int], str]:
    return words.random_answer


# ---------- schemas ----------

class CreateGameRequest(BaseModel):
    word_length: int = Field(5, ge=words.MIN_LENGTH, le=words.MAX_LENGTH)


class GuessRequest(BaseModel):
    guess: str = Field(..., min_length=1, max_length=32)


class LetterFeedback(BaseModel):
    letter: str
    status: words.LetterStatus


class GuessResult(BaseModel):
    word: str
    feedback: list[LetterFeedback]


class GameResponse(BaseModel):
    id: str
    word_length: int
    max_guesses: int
    remaining_guesses: int
    status: GameStatus
    guesses: list[GuessResult]
    answer: str | None = Field(None, description="Revealed only once the game is over")
    created_at: str
    updated_at: str


class GameSummary(BaseModel):
    id: str
    word_length: int
    max_guesses: int
    guess_count: int
    status: GameStatus
    created_at: str
    updated_at: str


class WordValidation(BaseModel):
    word: str
    valid: bool


def to_response(game: Game) -> GameResponse:
    guesses = [
        GuessResult(
            word=g,
            feedback=[
                LetterFeedback(letter=ch, status=st)
                for ch, st in zip(g, words.score_guess(g, game.answer))
            ],
        )
        for g in game.guesses
    ]
    return GameResponse(
        id=game.id,
        word_length=game.word_length,
        max_guesses=game.max_guesses,
        remaining_guesses=game.max_guesses - len(game.guesses),
        status=game.status,
        guesses=guesses,
        answer=game.answer if game.status != "in_progress" else None,
        created_at=game.created_at,
        updated_at=game.updated_at,
    )


def load_game(game_id: str, store: GameStore) -> Game:
    game = store.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found")
    return game


# ---------- routes ----------

@app.get("/")
def read_root():
    return {"message": "Wordle API", "docs": "/docs"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/games", response_model=GameResponse, status_code=201)
def create_game(
    body: CreateGameRequest | None = None,
    store: GameStore = Depends(get_store),
    pick_answer: Callable[[int], str] = Depends(get_answer_picker),
):
    body = body or CreateGameRequest()
    game = store.create(body.word_length, pick_answer(body.word_length).lower())
    return to_response(game)


@app.get("/games", response_model=list[GameSummary])
def list_games(store: GameStore = Depends(get_store)):
    return [
        GameSummary(
            id=g.id,
            word_length=g.word_length,
            max_guesses=g.max_guesses,
            guess_count=len(g.guesses),
            status=g.status,
            created_at=g.created_at,
            updated_at=g.updated_at,
        )
        for g in store.list()
    ]


@app.get("/games/{game_id}", response_model=GameResponse)
def get_game(game_id: str, store: GameStore = Depends(get_store)):
    return to_response(load_game(game_id, store))


@app.delete("/games/{game_id}", status_code=204)
def delete_game(game_id: str, store: GameStore = Depends(get_store)):
    if not store.delete(game_id):
        raise HTTPException(status_code=404, detail="Game not found")


@app.post("/games/{game_id}/guesses", response_model=GameResponse)
def submit_guess(game_id: str, body: GuessRequest, store: GameStore = Depends(get_store)):
    game = load_game(game_id, store)
    if game.status != "in_progress":
        raise HTTPException(status_code=409, detail="Game is already over")

    guess = body.guess.strip().lower()
    if not guess.isascii() or not guess.isalpha():
        raise HTTPException(status_code=422, detail="Guess must contain only letters A-Z")
    if len(guess) != game.word_length:
        raise HTTPException(
            status_code=422, detail=f"Guess must be {game.word_length} letters long"
        )
    if not words.is_valid_word(guess):
        raise HTTPException(status_code=422, detail="Not in word list")

    previous_count = len(game.guesses)
    game.guesses.append(guess)
    if guess == game.answer:
        game.status = "won"
    elif len(game.guesses) >= game.max_guesses:
        game.status = "lost"

    if not store.save_guesses(game, expected_count=previous_count):
        raise HTTPException(status_code=409, detail="Game was updated concurrently; reload and retry")
    return to_response(game)


@app.get("/words/{word}", response_model=WordValidation)
def validate_word(word: str):
    """Check whether a word is in the dictionary (5-8 letters)."""
    return WordValidation(word=word.lower(), valid=words.is_valid_word(word))
