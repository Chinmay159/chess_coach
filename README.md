# Chess Coach

AI-ready chess coaching MVP: upload a PGN, get Stockfish-backed feedback on inaccuracies, mistakes, and blunders.

## SecondMove Link

https://secondmove.pages.dev/

## Project structure

```
chess-coach/
├── README.md                 # This file
├── sample-games/
│   └── example.pgn           # Sample PGN for local testing
├── backend/                  # Python FastAPI + Stockfish
│   ├── .env.example
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # FastAPI app + CORS
│       ├── config.py         # Environment settings
│       ├── api/routes/
│       │   └── analyze.py    # POST /analyze
│       ├── models/
│       │   └── schemas.py    # Pydantic response models
│       └── services/
│           ├── pgn_parser.py
│           └── stockfish_analyzer.py
└── frontend/                 # Next.js 14 + TypeScript + Tailwind
    ├── .env.example
    ├── app/
    │   ├── layout.tsx
    │   ├── page.tsx
    │   └── globals.css
    ├── components/
    │   ├── UploadForm.tsx
    │   ├── AnalysisResults.tsx
    │   ├── LoadingState.tsx
    │   └── ErrorState.tsx
    ├── lib/api.ts
    └── types/analysis.ts
```

## Prerequisites

- **Node.js** 18+ and npm
- **Python** 3.10+
- **Stockfish** installed locally

### Install Stockfish

**macOS (Homebrew):**

```bash
brew install stockfish
which stockfish   # often /opt/homebrew/bin/stockfish
```

**Ubuntu/Debian:**

```bash
sudo apt update && sudo apt install stockfish
which stockfish   # often /usr/bin/stockfish
```

## Backend setup

```bash
cd backend

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — set STOCKFISH_PATH to the output of `which stockfish`

# Run the API (from the backend/ directory)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

Health check: [http://localhost:8000/health](http://localhost:8000/health)

### Backend environment variables

| Variable | Description | Example |
|----------|-------------|---------|
| `STOCKFISH_PATH` | Path to Stockfish binary | `/opt/homebrew/bin/stockfish` |
| `STOCKFISH_DEPTH` | Search depth per position | `15` |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:3000` |

## Frontend setup

Open a **second terminal**:

```bash
cd frontend

npm install

cp .env.example .env.local
# Default NEXT_PUBLIC_API_URL=http://localhost:8000 is fine for local dev

npm run dev
```

Open [http://localhost:3000](http://localhost:3000), upload `sample-games/example.pgn`, and click **Analyze game**.

### Frontend environment variables

| Variable | Description | Example |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | FastAPI base URL (no trailing slash) | `http://localhost:8000` |

## REST API

### `POST /analyze`

- **Content-Type:** `multipart/form-data`
- **Field:** `file` — `.pgn` file

**Example (curl):**

```bash
curl -X POST http://localhost:8000/analyze \
  -F "file=@../sample-games/example.pgn"
```

**Response (JSON):**

```json
{
  "summary": {
    "white": "Alice",
    "black": "Bob",
    "event": "Casual Game",
    "result": "1-0",
    "total_moves": 34
  },
  "issues": [
    {
      "move_number": 11,
      "ply": 21,
      "color": "black",
      "player_move": "Nxe4",
      "best_move": "Nfd7",
      "eval_before_cp": 120,
      "eval_after_best_cp": 80,
      "eval_after_played_cp": -200,
      "centipawn_loss": 280,
      "category": "blunder"
    }
  ],
  "coaching_notes": null
}
```

`coaching_notes` is reserved for future LLM-generated coaching text.

## Classification thresholds

Centipawn loss compares the evaluation after the **played** move vs after the **engine best** move (same depth):

| Category | Centipawn loss |
|----------|----------------|
| Inaccuracy | 50–99 |
| Mistake | 100–199 |
| Blunder | 200+ |

Moves below 50 cp loss are not listed in the MVP.

## Data flow

1. User selects a `.pgn` file in **UploadForm** (Next.js client component).
2. **page.tsx** sets loading state and calls **lib/api.ts** → `POST {API_URL}/analyze` with `FormData`.
3. FastAPI **analyze** route reads the upload asynchronously, then runs **analyze_pgn_file** in a thread pool (Stockfish is blocking).
4. **pgn_parser** uses `python-chess` to read the first game and build a **GameSummary**.
5. **stockfish_analyzer** replays the mainline, and for each half-move:
   - Gets engine eval and best move before the move.
   - Compares eval after best move vs after played move.
   - Classifies centipawn loss into inaccuracy / mistake / blunder.
6. JSON **AnalysisResponse** returns to the browser.
7. **AnalysisResults** renders each issue with move number, SAN moves, eval change, and category badge.

## Future: AI coaching

The backend already exposes `coaching_notes` on `AnalysisResponse`. A later step can send `summary` + `issues` to an LLM to produce strengths, weaknesses, and plain-English advice without changing the frontend contract much.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Stockfish binary not found` | Set `STOCKFISH_PATH` in `backend/.env` to `which stockfish` |
| CORS error in browser | Ensure `CORS_ORIGINS` includes `http://localhost:3000` |
| Analysis very slow | Lower `STOCKFISH_DEPTH` (e.g. `12`) for faster MVP runs |
| `No valid chess game` | Ensure the file is valid PGN with at least one complete game |

## License

MIT (add a LICENSE file if you publish this repo).
