import { useCallback, useEffect, useRef, useState } from 'react'
import './App.css'
import { api } from './api'
import Board from './components/Board'
import Keyboard from './components/Keyboard'
import NewGameForm from './components/NewGameForm'
import GameList from './components/GameList'

const CURRENT_GAME_KEY = 'wordle.currentGameId'

function readStoredGameId() {
  try {
    return localStorage.getItem(CURRENT_GAME_KEY)
  } catch {
    return null
  }
}

function storeGameId(id) {
  try {
    if (id) localStorage.setItem(CURRENT_GAME_KEY, id)
    else localStorage.removeItem(CURRENT_GAME_KEY)
  } catch {
    /* storage unavailable; ignore */
  }
}

function App() {
  const [games, setGames] = useState([])
  const [game, setGame] = useState(null)
  const [currentGuess, setCurrentGuess] = useState('')
  const [busy, setBusy] = useState(false)
  const [toast, setToast] = useState(null)
  const [shake, setShake] = useState(false)
  const [revealRow, setRevealRow] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const toastTimer = useRef(null)

  const showToast = useCallback((message, ms = 2000) => {
    clearTimeout(toastTimer.current)
    setToast(message)
    if (ms) toastTimer.current = setTimeout(() => setToast(null), ms)
  }, [])

  const triggerShake = useCallback(() => {
    setShake(true)
    setTimeout(() => setShake(false), 500)
  }, [])

  const refreshGames = useCallback(async () => {
    const list = await api.listGames()
    setGames(list)
    return list
  }, [])

  const openGame = useCallback(async (id) => {
    const g = await api.getGame(id)
    setGame(g)
    setCurrentGuess('')
    setRevealRow(null)
    storeGameId(g.id)
    return g
  }, [])

  // Initial load: fetch games and restore the last one played.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const list = await api.listGames()
        if (cancelled) return
        setGames(list)
        const stored = readStoredGameId()
        const target = list.find((g) => g.id === stored) ?? list.find((g) => g.status === 'in_progress')
        if (target) await openGame(target.id)
      } catch (err) {
        if (!cancelled) setLoadError(err.message)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [openGame])

  const createGame = useCallback(
    async (length) => {
      setBusy(true)
      try {
        const g = await api.createGame(length)
        setGame(g)
        setCurrentGuess('')
        setRevealRow(null)
        setLoadError(null)
        storeGameId(g.id)
        document.activeElement?.blur?.()
        await refreshGames()
      } catch (err) {
        showToast(err.message)
      } finally {
        setBusy(false)
      }
    },
    [refreshGames, showToast],
  )

  const selectGame = useCallback(
    async (id) => {
      try {
        await openGame(id)
        document.activeElement?.blur?.()
      } catch (err) {
        showToast(err.message)
        refreshGames().catch(() => {})
      }
    },
    [openGame, refreshGames, showToast],
  )

  const deleteGame = useCallback(
    async (id) => {
      try {
        await api.deleteGame(id)
        if (game?.id === id) {
          setGame(null)
          storeGameId(null)
        }
        await refreshGames()
      } catch (err) {
        showToast(err.message)
      }
    },
    [game, refreshGames, showToast],
  )

  const submitGuess = useCallback(async () => {
    if (!game || busy) return
    if (currentGuess.length < game.word_length) {
      showToast('Not enough letters')
      triggerShake()
      return
    }
    setBusy(true)
    try {
      const updated = await api.submitGuess(game.id, currentGuess)
      setRevealRow(updated.guesses.length - 1)
      setGame(updated)
      setCurrentGuess('')
      if (updated.status === 'won') {
        const n = updated.guesses.length
        showToast(['Genius!', 'Magnificent!', 'Impressive!', 'Splendid!', 'Great!', 'Nice!'][Math.min(n - 1, 5)])
      }
      refreshGames().catch(() => {})
    } catch (err) {
      showToast(err.message)
      triggerShake()
      if (err.status === 409) openGame(game.id).catch(() => {})
    } finally {
      setBusy(false)
    }
  }, [game, busy, currentGuess, showToast, triggerShake, refreshGames, openGame])

  const handleKey = useCallback(
    (key) => {
      if (!game || game.status !== 'in_progress' || busy) return
      if (key === 'enter') {
        submitGuess()
      } else if (key === 'backspace') {
        setCurrentGuess((g) => g.slice(0, -1))
      } else if (/^[a-z]$/.test(key)) {
        setCurrentGuess((g) => (g.length < game.word_length ? g + key : g))
      }
    },
    [game, busy, submitGuess],
  )

  // Physical keyboard support.
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      const tag = e.target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      const key = e.key.toLowerCase()
      if (key === 'enter' || key === 'backspace' || /^[a-z]$/.test(key)) {
        if (key === 'enter') e.preventDefault() // don't also activate a focused button
        handleKey(key)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [handleKey])

  const finished = game && game.status !== 'in_progress'

  return (
    <div className="app">
      <header className="app-header">
        <h1>Wordle</h1>
        <p className="tagline">5 to 8 letters · N+1 guesses</p>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <section className="panel">
            <h2>Start a game</h2>
            <NewGameForm onCreate={createGame} busy={busy} />
          </section>
          <section className="panel">
            <h2>Your games</h2>
            <GameList
              games={games}
              currentId={game?.id}
              onSelect={selectGame}
              onDelete={deleteGame}
            />
          </section>
        </aside>

        <main className="play">
          {loadError && <p className="error-banner">{loadError}</p>}

          {game ? (
            <>
              <div className="game-header">
                <span>
                  {game.word_length} letters ·{' '}
                  {game.status === 'in_progress'
                    ? `${game.remaining_guesses} guess${game.remaining_guesses === 1 ? '' : 'es'} left`
                    : `${game.guesses.length}/${game.max_guesses} guesses used`}
                </span>
              </div>

              <Board game={game} currentGuess={currentGuess} shake={shake} revealRow={revealRow} />

              {finished && (
                <div className={`result ${game.status}`} role="status">
                  {game.status === 'won' ? (
                    <p>
                      Solved in {game.guesses.length}/{game.max_guesses}!
                    </p>
                  ) : (
                    <p>
                      Out of guesses. The word was <strong>{game.answer.toUpperCase()}</strong>.
                    </p>
                  )}
                  <button
                    type="button"
                    className="primary"
                    onClick={() => createGame(game.word_length)}
                    disabled={busy}
                  >
                    Play again ({game.word_length} letters)
                  </button>
                </div>
              )}

              <Keyboard guesses={game.guesses} onKey={handleKey} disabled={finished} />
            </>
          ) : (
            !loadError && (
              <div className="placeholder">
                <p>Pick a word length and start a new game.</p>
              </div>
            )
          )}
        </main>
      </div>

      {toast && (
        <div className="toast" role="alert">
          {toast}
        </div>
      )}
    </div>
  )
}

export default App
