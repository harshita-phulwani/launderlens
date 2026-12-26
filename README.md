<p align="center"><img src="docs/hero.svg" alt="launderlens: follow the money that comes back clean" width="100%"></p>

<p align="center">
<a href="https://github.com/harshita-phulwani/launderlens/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/harshita-phulwani/launderlens/actions/workflows/ci.yml/badge.svg"></a>
<img alt="python: 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square">
<img alt="dependencies: numpy, scikit-learn" src="https://img.shields.io/badge/dependencies-numpy,_scikit--learn-2ea44f?style=flat-square">
<img alt="cost: free" src="https://img.shields.io/badge/cost-free-2ea44f?style=flat-square">
<img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-555?style=flat-square">
</p>

**Investigators can review a fixed number of alerts a day, so the order matters.** launderlens ranks accounts by how much their money flow looks like laundering, and writes a case file for each one that lists the exact transfers behind every claim.

<p align="center"><img src="docs/case.png" alt="Case file showing money collected from many accounts and passed on" width="85%"></p>

## Results

<p align="center"><img src="docs/results.svg" alt="Bar chart: 90 percent of the top 100 alerts are real ring members, against 33 percent for threshold rules; for subtle rings 84 against 17 percent" width="100%"></p>

Trained on 12 synthetic banks and tested on 10 others, with about 1,590 accounts each. 7.3% of accounts are in a ring.

| Ring type | Members found in the top 100 |
|---|---|
| Structuring | 100% |
| Round trip | 98% |
| Layered chain | 98% |
| Collection | 67% |
| Distribution | 36% |

Distribution rings are the weak spot. Each receiving account sees a single ordinary-looking payment.

## Quick start

```sh
pip install git+https://github.com/harshita-phulwani/launderlens
launderlens generate bank.csv
launderlens investigate bank.csv --budget 20
```

```text
  1  1.00  P00936       5 payments just under 10,000 within 4 days
  4  1.00  P00234       2 payments left within a day, at least 85% intact
Case files are in out/cases
```

Your own data needs five columns: `id`, `hour`, `source`, `target`, `amount`.

## How it works

```mermaid
flowchart LR
  A[Transfers] --> G[Graph of accounts]
  G --> P[Pattern detectors<br/>structuring, collection,<br/>pass-through, round trip]
  G --> F[Behaviour<br/>speed, timing, neighbours]
  P & F --> M[Ranking model] --> K[Top N alerts<br/>for your review budget]
  P --> C[Case files that cite<br/>each transfer]
  K --> C
```

The [synthetic bank](src/launderlens/synth.py) also has honest people who look guilty: group trips, builders paid in stages, landlords passing rent to a mortgage. Without them every detector looks brilliant.

## Limits

- **Synthetic data only.** The rings follow patterns I programmed. Real launderers adapt, and real labels are scarce and biased.
- The model trains on synthetic banks each time it runs. For real use, train on your own confirmed cases.
- A high score is a lead for a person to check. It is not evidence of a crime, and the score is not a probability.

## Development

```sh
git clone https://github.com/harshita-phulwani/launderlens
cd launderlens
pip install -e .
python -m unittest discover -s tests
python benchmarks/run.py          # rewrites benchmarks/results.json
```

The parts: [patterns](src/launderlens/patterns.py), [features](src/launderlens/features.py), [model](src/launderlens/model.py), [casefile](src/launderlens/casefile.py).

## License

[MIT](LICENSE)
