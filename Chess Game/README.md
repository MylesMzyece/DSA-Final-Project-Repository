# Chess Opening Decision Tree & Position Search Explorer

Explore standard chess openings from PGN files. Follow a line, compare move frequencies and win rates, or look up a position by FEN.

[Demo video (4:59)](results/chess-opening-demo.mp4) · [Timestamped narration script](results/demo-script.md)

## Run the explorer

Run `make run` to open the bundled sample. To set up the project on another machine, use Python 3.9 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
make run
```

The sample contains the first 800 standard rated games from the January 2013 CC0 export. [Lichess Open Database](https://database.lichess.org/#standard_games)

To load your own PGN, run `python explorer.py games.pgn`. The default depth is 12 plies, and branches need five games to be retained. For small PGNs, `--min-games 1` shows every observed branch.

## Try it

| Command | What it does |
| --- | --- |
| `moves 5`, `show` | Show the most popular next moves, or view the board, FEN, and results. |
| `play e4`, `back`, `root` | Move through the tree. |
| `find`, `find <FEN>` | Find move orders that reach the current or supplied position. |
| `top 4 3` | Show the three most played lines four plies from here. |
| `rank 4 2` | Use the BST to find the second most played line at that depth. |
| `range 50 60 white` | Find next moves with a White win rate from 50% through 60%. |
| `tree 2 bfs`, `tree 2 dfs` | Traverse two plies in breadth-first or depth-first order. |

Enter `goto d4 d5 c4 c6` and then `find` to see two move orders reach the same position. Use `jump 2` to follow the second order. Enter `help` for more commands or `quit` to exit.

## Data structures

- `opening_tree.py` uses python-chess to read each game's mainline and build an N-ary tree from the standard starting position. Win and draw percentages use games with a known result. [python-chess on PyPI](https://pypi.org/project/chess/1.11.2/)
- A dictionary maps the first four FEN fields to all matching move orders. A heap selects the most played moves and variations.
- `bst.py` extends the HW08 tree with balanced construction, inclusive range queries, and selection by rank.

## Tests and benchmark

```sh
make test
make benchmark
```

`make test` runs the original HW08 tests and the explorer tests. The benchmark measures median CPU time for the same lookups in a balanced BST, a degenerate BST, and a dictionary across 500 to 20,000 distinct FEN positions from the PGN mainlines.

At 20,000 positions the balanced BST is 14 edges high and has logarithmic search time. The degenerate BST is 19,999 edges high and can take linear time. Dictionary lookup is constant time on average. [Timing CSV](results/lookup_timings.csv) · [Benchmark plot](results/lookup_timings.png)
