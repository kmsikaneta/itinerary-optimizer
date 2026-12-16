# Itinerary Optimizer

A Python app that turns a list of places, opening hours, and preferences into an optimized day plan. Give it the stops you want to visit, and it finds the order and timing that minimizes travel while respecting every time window.

> **Status:** In development. See the [Roadmap](#roadmap) for what's done and what's next.

---

## Why I Built This

Planning a day with several stops is harder than it looks. Places open and close at different times, travel between them eats into the schedule, and the order you visit them in changes everything. I wanted a tool that does this reasoning for me, and I wanted to build it on real optimization math instead of guessing.

## The Problem

This is a variant of the **Traveling Salesman Problem with Time Windows (TSPTW)**.

**Given:**
- A start location and a trip start time
- A set of places `1 … n`, each with:
  - a location (latitude, longitude)
  - a visit duration `d_i`
  - an opening and closing time `[a_i, b_i]`
  - an optional priority score `p_i`
- A travel-time matrix `t_ij` between every pair of places

**Find** an ordering of the places that:

1. **Minimizes** total travel time: `Σ t(σ_k, σ_{k+1})`
2. **Subject to** arriving at each place no later than its closing time (arriving early means waiting until it opens)

The number of possible orderings grows as `n!`, which is why brute force only works for small inputs and a real solver is needed as the list grows.

### Planned extension: Orienteering variant

When there isn't enough time to see everything, the goal changes to **maximizing total priority score** within a fixed time budget, skipping lower-priority places as needed.

## Features

- [x] Place data model (location, duration, opening hours)
- [ ] Haversine distance and travel-time matrix
- [ ] Brute-force solver (baseline for correctness)
- [ ] Time-window feasibility checking
- [ ] Schedule output with arrival and departure times
- [ ] Optimized solver using Google OR-Tools
- [ ] Solver benchmark: brute force vs. OR-Tools
- [ ] Priority-based selection (orienteering variant)
- [ ] Streamlit web interface with map view
- [ ] Real travel times via a maps API
- [ ] Multi-day itineraries

## How It Works

1. **Travel times.** Distances between places are computed with the haversine formula (great-circle distance from latitude/longitude), then converted to travel time using an assumed average speed.
2. **Baseline solver.** For small inputs, the program tries every ordering and keeps the best feasible one. This is slow but guaranteed correct, so it serves as the reference answer.
3. **Optimized solver.** For larger inputs, the problem is passed to OR-Tools' routing solver with time-window constraints. Results are validated against the brute-force baseline on small cases.
4. **Output.** The best route is displayed as a timed schedule.

### Example output

```
Start: 08:30  Home

09:00 - 10:30   Art Museum        (open 09:00-17:00)
10:45 - 11:45   Lunch Spot        (open 11:00-14:00)  [waited 15 min]
12:15 - 14:00   Botanical Garden  (open 08:00-18:00)

Total travel time: 55 min
```

*(Placeholder. Replace with real output once the solver runs.)*

## Tech Stack

| Purpose | Tool |
|---|---|
| Language | Python 3.11+ |
| Data handling | pandas |
| Optimization | Google OR-Tools |
| Interface | Streamlit |
| Maps | folium |
| Testing | pytest |

## Project Structure

```
itinerary-optimizer/
├── README.md
├── requirements.txt
├── data/
│   └── sample_places.csv
├── src/
│   ├── models.py          # Place and Trip data classes
│   ├── distance.py        # Haversine + travel-time matrix
│   ├── brute_force.py     # Baseline solver
│   ├── ortools_solver.py  # Optimized solver
│   └── schedule.py        # Builds timed schedule from a route
├── tests/
│   └── test_solvers.py
└── app.py                 # Streamlit interface
```

## Getting Started

```bash
# Clone the repository
git clone https://github.com/<your-username>/itinerary-optimizer.git
cd itinerary-optimizer

# Create a virtual environment and install dependencies
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run the solver on the sample data
python -m src.brute_force data/sample_places.csv

# Launch the web app (once built)
streamlit run app.py
```

## Roadmap

1. **Core solver:** data model, travel-time matrix, brute-force baseline
2. **Scaling up:** OR-Tools solver and a benchmark comparing runtime as the number of places grows
3. **Interface:** Streamlit app with an interactive map
4. **Realism:** real travel times, priority scores, multi-day trips

## Results

*To be filled in as the project develops. Planned write-up:*

- Runtime comparison: brute force vs. OR-Tools for n = 5, 8, 10, 12, 15
- Solution quality check: does the optimized solver match the brute-force optimum on small cases?
- Sensitivity: how much does the best route change when one opening time shifts?

## What I'm Learning

- Formulating a real-world problem as a constrained optimization problem
- Why exact methods stop scaling and how routing solvers handle it
- Structuring a Python project with tests and a clean module layout

## Author

**Kaya Sikaneta**
Mathematics student, UNC Charlotte
[GitHub](https://github.com/<your-username>) · [LinkedIn](https://linkedin.com/in/<your-profile>)

## License

MIT
