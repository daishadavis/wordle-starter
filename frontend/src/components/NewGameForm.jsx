import { useState } from 'react'

const LENGTHS = [5, 6, 7, 8]

export default function NewGameForm({ onCreate, busy }) {
  const [length, setLength] = useState(5)

  return (
    <form
      className="new-game"
      onSubmit={(e) => {
        e.preventDefault()
        onCreate(length)
      }}
    >
      <fieldset className="length-picker">
        <legend>Word length</legend>
        {LENGTHS.map((n) => (
          <label key={n} className={length === n ? 'selected' : ''}>
            <input
              type="radio"
              name="word-length"
              value={n}
              checked={length === n}
              onChange={() => setLength(n)}
            />
            {n}
          </label>
        ))}
      </fieldset>
      <p className="hint">
        {length} letters · {length + 1} guesses
      </p>
      <button type="submit" className="primary" disabled={busy}>
        New game
      </button>
    </form>
  )
}
