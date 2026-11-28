# Thnitek
**SMARTER ROUTES. CLOSER DELIVERIES.**

GNN-powered, context-aware multi-stop delivery route optimization for Tunisian delivery operations.

Status: M5 done — Porto-trained GraphSAGE travel times, calibrated trip ETAs, OR-Tools delivery order. Next: M6 backend.

## Setup (Windows, Python 3.12)
1. Install PyTorch with CUDA first from https://pytorch.org/get-started/locally/ (a CUDA 12.x build for a GTX 1660), keeping only `torch`.
2. Then install the project and its other dependencies: `pip install -e .`

Technical decisions: [docs/decisions.md](docs/decisions.md) · Data sources: [docs/data_sources.md](docs/data_sources.md)