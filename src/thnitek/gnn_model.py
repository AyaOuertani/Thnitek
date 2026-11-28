import copy

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch_geometric.nn import SAGEConv

#Same architecture with or without message passing, so the comparison isolates the graph's contribution.
class SegmentTravelTimeModel(nn.Module):
    def __init__(self, input_features, hidden_size, hidden_layers, output_slots, use_graph, dropout):
        super().__init__()
        self.use_graph = use_graph
        self.input_layer = nn.Linear(input_features, hidden_size)
        self.hidden_layers = nn.ModuleList([SAGEConv(hidden_size, hidden_size) if use_graph
                                            else nn.Linear(hidden_size, hidden_size) for _ in range(hidden_layers)])
        self.norms = nn.ModuleList([nn.LayerNorm(hidden_size) for _ in range(hidden_layers)])
        self.dropout = nn.Dropout(dropout)
        self.output_layer = nn.Linear(hidden_size, output_slots)

    def forward(self, x, edge_index):
        h = torch.relu(self.input_layer(x))
        for layer, norm in zip(self.hidden_layers, self.norms):
            update = layer(h, edge_index) if self.use_graph else layer(h)
            h = norm(h + self.dropout(torch.relu(update)))  # residual: a segment keeps its own information
        return self.output_layer(h)  # log(seconds per metre) for each of the 10 time slots

#Squared error on log(seconds per metre), only on the target cells selected by the mask
def masked_mse(predicted, target, mask):
    return ((predicted - target)[mask] ** 2).mean()

#Time-weighted error in seconds on the masked cells
def masked_wape(predicted, target, mask, length_m):
    true_s = torch.exp(target) * length_m[:, None]
    predicted_s = torch.exp(predicted) * length_m[:, None]
    return ((predicted_s - true_s).abs()[mask].sum() / true_s[mask].sum()).item()

#Full-batch training with early stopping on validation WAPE; returns the best model
def train_model(model, graph, length_m, learning_rate, weight_decay, max_epochs, patience, evaluate_every=5):
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    train_cells = graph.observed & graph.train_mask[:, None]
    validation_cells = graph.observed & graph.validation_mask[:, None]
    best_wape, best_state, evaluations_without_progress = float("inf"), None, 0
    for epoch in range(1, max_epochs + 1):
        model.train()
        optimizer.zero_grad()
        loss = masked_mse(model(graph.x, graph.edge_index), graph.y, train_cells)
        loss.backward()
        optimizer.step()
        if epoch % evaluate_every:
            continue
        model.eval()
        with torch.no_grad():
            validation_wape = masked_wape(model(graph.x, graph.edge_index), graph.y, validation_cells, length_m)
        if validation_wape < best_wape:
            best_wape, best_state, best_epoch = validation_wape, copy.deepcopy(model.state_dict()), epoch
            evaluations_without_progress = 0
        else:
            evaluations_without_progress += 1
            if evaluations_without_progress >= patience:
                break
    model.load_state_dict(best_state)
    return model, best_wape, best_epoch

#Test cells as a table with the same columns the baselines were evaluated on
def predictions_table(model, graph, length_m, road_class, split_mask):
    model.eval()
    with torch.no_grad():
        predicted = model(graph.x, graph.edge_index)
    cells = (graph.observed & split_mask[:, None]).nonzero().cpu().numpy()
    segments, slots = cells[:, 0], cells[:, 1]
    length = length_m.cpu().numpy()[segments]
    return pd.DataFrame({
        "road_class": road_class[segments],
        "length_m": length,
        "median_travel_time_s": np.exp(graph.y.cpu().numpy()[segments, slots]) * length,
        "prediction": np.exp(predicted.cpu().numpy()[segments, slots]) * length,
    })