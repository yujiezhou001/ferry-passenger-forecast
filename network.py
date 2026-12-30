"""A small neural network with dropout that can be used like a scikit-learn model."""

import copy

import numpy as np
import torch
from sklearn.base import BaseEstimator, RegressorMixin
from torch import nn

# The network is so small that one processor thread is the fastest.
torch.set_num_threads(1)


class NeuralNetwork(RegressorMixin, BaseEstimator):
    """Predicts a number and learns by making its average error as small as possible.

    hidden_layer_sizes: the number of neurons in each layer
    dropout: the share of neurons that are switched off at random during training
    learning_rate: how big the steps are when the network learns
    batch_size: how many rows it looks at before each step
    max_epochs: how many times it goes through the data, at most
    patience: stop after this many rounds without improvement
    """

    def __init__(
        self,
        hidden_layer_sizes=(128, 64),
        dropout=0.2,
        learning_rate=0.0005,
        batch_size=200,
        max_epochs=80,
        patience=8,
        random_state=1,
    ):
        self.hidden_layer_sizes = hidden_layer_sizes
        self.dropout = dropout
        self.learning_rate = learning_rate
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.patience = patience
        self.random_state = random_state

    def _build(self, n_columns):
        layers = []
        size = n_columns
        for hidden_size in self.hidden_layer_sizes:
            layers += [nn.Linear(size, hidden_size), nn.ReLU(), nn.Dropout(self.dropout)]
            size = hidden_size
        return nn.Sequential(*layers, nn.Linear(size, 1))

    def fit(self, X, y, sample_weight=None):
        torch.manual_seed(self.random_state)
        X = torch.tensor(np.asarray(X, dtype="float32"))
        y = torch.tensor(np.asarray(y, dtype="float32"))
        weight = torch.ones(len(y)) if sample_weight is None else torch.tensor(np.asarray(sample_weight, dtype="float32"))

        def average_error(rows):
            return ((network(X[rows]).squeeze(1) - y[rows]).abs() * weight[rows]).mean()

        # Keep 10% of the rows apart, to see when the network stops improving.
        shuffled = torch.randperm(len(X))
        check, learn = shuffled[: len(X) // 10], shuffled[len(X) // 10 :]

        network = self._build(X.shape[1])
        optimizer = torch.optim.Adam(network.parameters(), lr=self.learning_rate)
        best_error, best_network, rounds_without_improvement = float("inf"), None, 0

        for _ in range(self.max_epochs):
            network.train()
            for batch in learn[torch.randperm(len(learn))].split(self.batch_size):
                optimizer.zero_grad()
                average_error(batch).backward()
                optimizer.step()

            network.eval()
            with torch.no_grad():
                error = average_error(check).item()
            if error < best_error:
                best_error, best_network, rounds_without_improvement = error, copy.deepcopy(network), 0
            else:
                rounds_without_improvement += 1
            if rounds_without_improvement == self.patience:
                break

        self.network_ = best_network
        return self

    def predict(self, X):
        with torch.no_grad():
            return self.network_(torch.tensor(np.asarray(X, dtype="float32"))).squeeze(1).numpy()
