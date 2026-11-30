# Dukaan Dost AI — Premium UI build

A mobile-responsive Hindi/Hinglish business assistant prototype for small shopkeepers.

## Run (Windows + Docker Desktop)
1. Extract this ZIP.
2. Open the extracted folder in VS Code.
3. Open Terminal > New Terminal.
4. Run `docker compose up --build`.
5. Open `http://localhost:3000`.
6. Health check: `http://localhost:3000/health`.

## Demo flow
Type `Ramesh ne 500 rupaye udhar liye` > Send > Confirm & save transaction.
The seeded Ramesh balance starts at ₹1,000 and should become ₹1,500.
Repayment demo: `Ramesh ne 300 rupaye jama kiye`.
Sale demo: `500 rupaye ki sale hui`.
Stock demo: `Cheeni stock 10`.

## Features
- Premium navy / white / green responsive dashboard
- Hindi/Hinglish typed command parser and browser speech input where supported
- Customer balances, repayment, sales, expenses and stock inward
- Low-stock indicator, recent transaction history and persistent SQLite storage
- Confirmation step before saving a parsed command
- Health endpoint and input validation

## Important limitations
This is a hackathon prototype. Command understanding is rule-based, not a general LLM. Speech recognition depends on browser support and device language settings. Test with demo data before recording. Do not enter real customer personal or financial data.

## Stop
Press Ctrl+C in the terminal.
