# Chaotic Restaurant Simulator

A multiprocessing & threading assignment that simulates a dysfunctional restaurant where orders get bungled, food gets burned, cashiers can't count, and cooks rage-quit mid-shift.

## Files

| File | What it is |
|------|-----------|
| `chaotic_restaurant.py` | The assignment — runs in terminal. Day Shift (multiprocessing) + Night Shift (threading). |
| `index.html` | Browser game — Overcooked!-style visualization. Open directly in any browser, no server needed. |

## Running the Python Assignment

```bash
python chaotic_restaurant.py
```

Runs both shifts back-to-back. Total runtime ~3-5 minutes due to simulated cook times.

## Running the Browser Game

Just open `index.html` in a browser. No dependencies, no build step, no server.

Use the speed buttons (1x–8x) to fast-forward through slow cook times.

## Chaos Mechanics

- **Wrong orders** — Order takers write down the wrong item (25-30% chance)
- **Burned food** — Cooks burn orders and have to restart (15-20% chance)
- **Smoke breaks** — Cooks abandon orders mid-prep; another cook picks them up from the shared queue
- **Rage quits** — Cooks dramatically quit after cooking 3+ orders
- **Penny miscounts** — Cashiers charge the wrong amount, tracked in a shift report
- **Dynamic staffing** — New workers clock in mid-shift as reinforcements

## Architecture

Both the Python script and the browser game follow the same pipeline:

```
OrderTaker → [kitchen_queue] → Cook → [register_queue] → Cashier
```

- Python uses `multiprocessing.Queue` (day) and `queue.Queue` (night) for inter-process/thread communication
- Browser game uses a tick-based simulation with the same logic
- All 8 menu items are guaranteed to appear at least once per shift
