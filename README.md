# Chess Coach

SecondMove is a personalized chess coaching app: sign in, paste or upload a PGN, and get Stockfish-backed feedback on your inaccuracies, mistakes, blunders, spectacular moves, and tactical patterns. Every analysis is saved to your account and contributes to your player profile, play-style model, and AI coach context.

## SecondMove Link

https://secondmove.pages.dev/

## SecondMove Link

https://secondmove.pages.dev/

## Project structure

```
chess-coach/
├── README.md                     # This file
├── sample-games/
│   └── example.pgn               # Sample PGN for local testing
├── backend/                      # Python FastAPI API
│   ├── .env.example
│   ├── requirements.txt
│   ├── scripts/
│   │   └── migrate_sqlite_to_supabase.py
│   ├── supabase/migrations/       # Supabase schema migrations
│   ├── tests/
│   └── app/
│       ├── main.py               # FastAPI app, routes, CORS, and health checks
│       ├── config.py             # Environment settings
│       ├── api/
│       │   ├── auth.py           # Supabase bearer-token validation
│       │   └── routes/           # Analysis, games, profile, behavior, and coach APIs
│       ├── db/                   # SQLite/Supabase persistence and behavior cache
│       ├── models/               # Pydantic API models
│       └── services/             # PGN, Stockfish, tactics, profiles, behavior, and Gemini
└── frontend/                     # Next.js 16 + React 19 + TypeScript + Tailwind
    ├── .env.example
    ├── app/                       # Analyze, games, profile, and play-style pages
    ├── components/                # Auth, upload, results, dashboards, and coach chat
    ├── lib/                       # API, Supabase, and display helpers
    ├── tests/
    └── types/                     # Frontend API types
```

## Prerequisites

- **Node.js** 20.9+ and npm
- **Python** 3.10+
- **Stockfish** installed locally
- A **Supabase** project for authentication
- Optional: a **Gemini API key** for the AI coach

### Install Stockfish

**macOS (Homebrew):**

```bash
brew install stockfish
which stockfish   # often /opt/homebrew/bin/stockfish
```

**Ubuntu/Debian:**

```bash
sudo apt update && sudo apt install stockfish
which stockfish   # often /usr/games/stockfish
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
# Edit .env with your Stockfish path and Supabase project credentials

# Run the API (from the backend/ directory)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

Health checks: [http://localhost:8000/health](http://localhost:8000/health) and [http://localhost:8000/health/stockfish](http://localhost:8000/health/stockfish)

Supabase Auth is always used to identify users. By default, analyzed games and cached behavior models are stored in `backend/data/chess_coach.db`. If both `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are set, the backend uses the Supabase `stored_games` and `behavior_cache` tables instead. Keep the service-role key on the backend only.

### Backend environment variables

| Variable | Description | Example |
|----------|-------------|---------|
| `STOCKFISH_PATH` | Path to the Stockfish binary; common install locations are also auto-detected | `/opt/homebrew/bin/stockfish` |
| `STOCKFISH_DEPTH` | Search depth for each analyzed player move | `15` |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:3000,http://127.0.0.1:3000` |
| `DATABASE_PATH` | SQLite database path, relative to `backend/` unless absolute | `data/chess_coach.db` |
| `SUPABASE_URL` | Supabase project URL used for Auth and optional database storage | `https://your-project.supabase.co` |
| `SUPABASE_ANON_KEY` | Supabase publishable/anon key used to validate access tokens | `your-anon-key` |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional server-only key that enables Supabase database storage | `your-service-role-key` |
| `GEMINI_API_KEY` | Google Gemini API key used by coach chat | `your-gemini-key` |

## Frontend setup

Open a **second terminal**:

```bash
cd frontend

npm install

cp .env.example .env.local
# Edit .env.local with the local API URL and your Supabase browser credentials

npm run dev
```

Open [http://localhost:3000](http://localhost:3000), create an account or sign in, choose the color you played, and paste a PGN or upload `sample-games/example.pgn`. After analysis, the game appears in **My Games** and contributes to **Profile**, **Play Style**, and the coach chat.

The auth screen supports email/password and Google OAuth. Google sign-in must also be enabled and configured in the Supabase project.

### Frontend environment variables

| Variable | Description | Example |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | FastAPI base URL; may be a comma-separated local and deployed URL | `http://127.0.0.1:8000` |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL used by browser auth | `https://your-project.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase publishable/anon key used by browser auth | `your-anon-key` |

## REST API

All analysis, game, profile, behavior, and coach routes require `Authorization: Bearer <Supabase access token>`.

| Method | Route | Purpose |
|--------|-------|---------|
| `POST` | `/analyze` | Analyze and save a PGN for the selected player color |
| `GET` | `/games` | List the five most recent saved games |
| `GET` | `/games/all` | List all saved games |
| `GET` | `/games/motifs/{motif}` | List saved games containing a supported tactical motif |
| `GET` | `/games/meta` | Return the saved-game count and latest game metadata |
| `GET` | `/games/{game_id}` | Return one saved analysis by public game ID |
| `POST` | `/games/{game_id}/lichess` | Import a saved PGN into Lichess and return its URL |
| `DELETE` | `/games/{game_id}` | Delete a saved game |
| `POST` | `/profile/analyze` | Aggregate saved games into the player profile |
| `POST` | `/behavior/analyze` | Build or load the cached behavior and play-style model |
| `POST` | `/coach/chat` | Generate a complete Gemini coach reply |
| `POST` | `/coach/chat/stream` | Stream a Gemini coach reply as server-sent events |

### `POST /analyze`

- **Content-Type:** `multipart/form-data`
- **Fields:** `file` — a single-game `.pgn` under 2 MB; `player_color` — `white` or `black`
- Only moves made by `player_color` are evaluated and reported.

**Example (curl):**

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
  -F "file=@../sample-games/example.pgn" \
  -F "player_color=white"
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
      "color": "white",
      "player_move": "Nxe4",
      "best_move": "Nfd7",
      "eval_before_cp": 120,
      "eval_after_best_cp": 80,
      "eval_after_played_cp": -200,
      "centipawn_loss": 280,
      "category": "blunder",
      "tactical_tags": ["hanging_piece"],
      "missed_mate": false,
      "note": null,
      "notes": [],
      "tactical_events": []
    }
  ],
  "highlights": [],
  "tactical_events": [],
  "stored_game_id": 1,
  "stored_game_public_id": "1b2c3d4e5f6a7890",
  "coaching_notes": null
}
```

`coaching_notes` remains part of the analysis and stored-game response for compatibility. Interactive natural-language coaching is provided by the separate `/coach/chat` endpoints.

## Classification thresholds

Centipawn loss compares the evaluation after the **played** move with the evaluation after the **engine's best** move at the configured depth, from the selected player's perspective:

| Category | Centipawn loss |
|----------|----------------|
| Inaccuracy | 50–99 |
| Mistake | 100–199 |
| Blunder | 200+ |

Moves below 50 cp loss are not classified as errors. The analyzer can still surface validated tactical events and rare **spectacular** sacrificial moves separately. Forced-mate changes receive special handling so missed or allowed mates are not hidden by ordinary centipawn scoring.

## Data flow

1. **AuthGate** signs the user in through Supabase and the frontend attaches the current access token to API requests.
2. The user chooses White or Black, then pastes a PGN or selects a `.pgn` file in **UploadForm**.
3. **lib/api.ts** sends the file and `player_color` to `POST /analyze`.
4. FastAPI validates the token and upload, then runs the blocking Stockfish analysis in a worker thread.
5. **pgn_parser** reads the first game, while **stockfish_analyzer** evaluates each move by the selected player and classifies errors, tactical events, and spectacular highlights.
6. The backend saves the PGN and structured analysis in local SQLite or Supabase, scans per-game behavior signals, and returns the saved game's public ID.
7. **AnalysisResults** renders the game summary, engine recommendations, evaluation changes, tactical explanations, and positive highlights.
8. The saved archive powers **My Games**, aggregate **Profile** metrics, cached **Play Style** insights, motif drill-downs, and the context supplied to the Gemini coach.

## AI coaching

The floating coach chat uses Gemini and grounds replies in the signed-in user's saved games, aggregate profile, behavior model, and recent conversation history. The frontend uses the streaming endpoint by default. Set `GEMINI_API_KEY` in `backend/.env`; without it, coach requests fail with a configuration error while Stockfish analysis and the rest of the app continue to work.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Supabase auth is not configured` | Set the frontend `NEXT_PUBLIC_SUPABASE_*` variables and backend `SUPABASE_URL`/`SUPABASE_ANON_KEY`, then restart both servers |
| `Authentication required` or `Invalid or expired session` | Sign in again and confirm the frontend and backend use the same Supabase project |
| `Stockfish binary not found` or engine configuration error | Set `STOCKFISH_PATH` in `backend/.env` to the output of `which stockfish`; check `/health/stockfish` |
| CORS error in browser | Add the exact frontend origin to `CORS_ORIGINS`; Next.js may use port 3001 if 3000 is occupied |
| Analysis is very slow | Lower `STOCKFISH_DEPTH` (for example, `12`) to trade some accuracy for speed |
| `No valid chess game` | Use a valid single-game PGN; uploads must be non-empty, end in `.pgn`, and be under 2 MB |
| Coach chat is unavailable | Set a valid `GEMINI_API_KEY` and restart the backend |
| Supabase database requests fail | Leave `SUPABASE_SERVICE_ROLE_KEY` blank to use SQLite, or ensure the required Supabase tables/migrations exist and the service-role key is server-side |

<!-- ## License

MIT (add a LICENSE file if you publish this repo). -->
