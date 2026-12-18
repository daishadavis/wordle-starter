const STATUS_LABEL = { correct: 'correct', present: 'in word, wrong spot', absent: 'not in word' }

function Tile({ letter, status, index, reveal }) {
  const classes = ['tile']
  if (status) classes.push(status, reveal ? 'reveal' : '')
  else if (letter) classes.push('filled')
  return (
    <div
      className={classes.join(' ')}
      style={reveal ? { animationDelay: `${index * 120}ms` } : undefined}
      role="gridcell"
      aria-label={letter ? `${letter}${status ? `, ${STATUS_LABEL[status]}` : ''}` : 'empty'}
    >
      {letter}
    </div>
  )
}

export default function Board({ game, currentGuess, shake, revealRow }) {
  const rows = []
  for (let r = 0; r < game.max_guesses; r++) {
    const submitted = game.guesses[r]
    const isCurrent = r === game.guesses.length && game.status === 'in_progress'
    const cells = []
    for (let c = 0; c < game.word_length; c++) {
      if (submitted) {
        const fb = submitted.feedback[c]
        cells.push(
          <Tile key={c} index={c} letter={fb.letter} status={fb.status} reveal={r === revealRow} />,
        )
      } else {
        cells.push(<Tile key={c} index={c} letter={isCurrent ? currentGuess[c] : ''} />)
      }
    }
    rows.push(
      <div
        key={r}
        role="row"
        className={`board-row${isCurrent && shake ? ' shake' : ''}`}
      >
        {cells}
      </div>,
    )
  }

  return (
    <div
      className="board"
      role="grid"
      aria-label="Guesses"
      style={{ '--cols': game.word_length, '--rows': game.max_guesses }}
    >
      {rows}
    </div>
  )
}
