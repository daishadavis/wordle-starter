import pytest
from fastapi.testclient import TestClient

import main
import words
from storage import GameStore


# ---------- scoring ----------

def statuses(guess, answer):
    return "".join(s.value[0] for s in words.score_guess(guess, answer))  # c/p/a


@pytest.mark.parametrize(
    "guess,answer,expected",
    [
        ("crane", "crane", "ccccc"),
        ("lions", "crane", "aaaca"),
        ("speed", "abide", "aapap"),  # one E in answer: first E present, second absent
        ("eerie", "speed", "ppaaa"),  # only two E's in answer
        ("aabbb", "bbaaa", "ppppa"),  # third B has no match left
        ("steel", "leets", "ppcpp"),
        ("hello", "world", "aaacp"),  # second L green, first L absent
        ("banana", "cabana", "pcaccc"),
    ],
)
def test_score_guess(guess, answer, expected):
    assert statuses(guess, answer) == expected


def test_answers_are_valid_and_correct_length():
    for n in range(words.MIN_LENGTH, words.MAX_LENGTH + 1):
        ans = words.answers(n)
        assert len(ans) > 100
        assert all(len(w) == n and words.is_valid_word(w) for w in ans)


# ---------- API ----------

@pytest.fixture
def client(tmp_path):
    answer = {"value": "crane"}
    with TestClient(main.app) as c:
        main.app.dependency_overrides[main.get_store] = lambda: store
        main.app.dependency_overrides[main.get_answer_picker] = lambda: lambda n: answer["value"]
        store = GameStore(tmp_path / "test.db")
        c.set_answer = lambda w: answer.update(value=w)
        yield c
    main.app.dependency_overrides.clear()


def new_game(client, length=5):
    r = client.post("/games", json={"word_length": length})
    assert r.status_code == 201, r.text
    return r.json()


def guess(client, game_id, word):
    return client.post(f"/games/{game_id}/guesses", json={"guess": word})


def test_create_game_defaults_and_hides_answer(client):
    r = client.post("/games")
    assert r.status_code == 201
    g = r.json()
    assert g["word_length"] == 5
    assert g["max_guesses"] == 6
    assert g["remaining_guesses"] == 6
    assert g["status"] == "in_progress"
    assert g["guesses"] == []
    assert g["answer"] is None


@pytest.mark.parametrize("length", [5, 6, 7, 8])
def test_create_game_lengths(client, length):
    client.set_answer({5: "crane", 6: "garden", 7: "kitchen", 8: "mountain"}[length])
    g = new_game(client, length)
    assert g["word_length"] == length
    assert g["max_guesses"] == length + 1


@pytest.mark.parametrize("length", [4, 9, 0])
def test_create_game_rejects_bad_length(client, length):
    assert client.post("/games", json={"word_length": length}).status_code == 422


def test_guess_feedback_and_win(client):
    g = new_game(client)
    r = guess(client, g["id"], "LIONS")
    assert r.status_code == 200
    body = r.json()
    assert body["remaining_guesses"] == 5
    assert body["guesses"][0]["word"] == "lions"
    assert [f["status"] for f in body["guesses"][0]["feedback"]] == [
        "absent", "absent", "absent", "correct", "absent"
    ]

    r = guess(client, g["id"], "crane")
    body = r.json()
    assert body["status"] == "won"
    assert body["answer"] == "crane"
    assert guess(client, g["id"], "crane").status_code == 409


def test_loss_after_n_plus_one_guesses(client):
    g = new_game(client)
    for i in range(6):
        r = guess(client, g["id"], "lions")
        assert r.status_code == 200
    body = r.json()
    assert body["status"] == "lost"
    assert body["answer"] == "crane"
    assert body["remaining_guesses"] == 0
    assert guess(client, g["id"], "lions").status_code == 409


@pytest.mark.parametrize(
    "word,detail",
    [("abcde", "Not in word list"), ("cran", "5 letters"), ("cran3", "letters A-Z"), ("cranes!", "letters")],
)
def test_invalid_guesses_rejected_without_using_a_turn(client, word, detail):
    g = new_game(client)
    r = guess(client, g["id"], word)
    assert r.status_code == 422
    assert detail in r.json()["detail"]
    assert client.get(f"/games/{g['id']}").json()["remaining_guesses"] == 6


def test_get_list_and_delete_games(client):
    a = new_game(client)
    b = new_game(client)
    guess(client, a["id"], "lions")

    fetched = client.get(f"/games/{a['id']}").json()
    assert len(fetched["guesses"]) == 1

    games = client.get("/games").json()
    assert {x["id"] for x in games} == {a["id"], b["id"]}
    assert all("answer" not in x for x in games)
    assert next(x for x in games if x["id"] == a["id"])["guess_count"] == 1

    assert client.delete(f"/games/{b['id']}").status_code == 204
    assert client.get(f"/games/{b['id']}").status_code == 404
    assert client.delete(f"/games/{b['id']}").status_code == 404


def test_unknown_game(client):
    assert client.get("/games/nope").status_code == 404
    assert guess(client, "nope", "crane").status_code == 404


def test_validate_word(client):
    assert client.get("/words/Crane").json() == {"word": "crane", "valid": True}
    assert client.get("/words/abcde").json()["valid"] is False


def test_games_persist_across_store_instances(tmp_path):
    s1 = GameStore(tmp_path / "p.db")
    g = s1.create(6, "garden")
    g.guesses.append("bottle")
    assert s1.save_guesses(g, expected_count=0)
    assert not s1.save_guesses(g, expected_count=0)  # stale write rejected
    s2 = GameStore(tmp_path / "p.db")
    assert s2.get(g.id).guesses == ["bottle"]
