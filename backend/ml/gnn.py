"""Advanced: GraphSAGE (PyTorch Geometric) that spots mule accounts from who-pays-whom.

Inductive setup: trained on the graph of days 0-35, tested on mule accounts that only appear later.
An MLP on the same node features is the baseline, so the value of the graph is measured, not assumed.
"""
import json

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.metrics import average_precision_score
from torch_geometric.nn import SAGEConv

from .generate import DATA, START
from .scoring import ART


def graph(tx, acc):
    ids = {a: i for i, a in enumerate(acc.account)}
    n = len(ids)
    src, dst = tx.payer.map(ids).to_numpy(), tx.payee.map(ids).to_numpy()
    amt = np.log1p(tx.amount.to_numpy())
    feats = np.zeros((n, 6), dtype=np.float32)
    for col, idx in ((0, src), (1, dst)):
        cnt = np.bincount(idx, minlength=n)
        feats[:, col] = np.log1p(cnt)
        feats[:, col + 2] = np.bincount(idx, weights=amt, minlength=n) / np.maximum(cnt, 1)
    feats[:, 4] = np.log1p(np.maximum((tx.ts.max() - acc.created) / 86_400, 0))
    feats[:, 5] = (acc.kind == "merchant").astype(float)
    seen = np.zeros(n, bool)
    seen[src] = seen[dst] = True
    edges = torch.tensor(np.array([np.r_[src, dst], np.r_[dst, src]]), dtype=torch.long)
    return torch.tensor(feats), torch.unique(edges, dim=1), torch.tensor((acc.kind == "mule").to_numpy().astype(np.float32)), torch.tensor(seen)


class Net(torch.nn.Module):
    def __init__(self, use_graph):
        super().__init__()
        layer = SAGEConv if use_graph else (lambda a, b: torch.nn.Linear(a, b))
        self.a, self.b, self.use_graph = layer(6, 32), layer(32, 1), use_graph

    def forward(self, x, e):
        h = F.relu(self.a(x, e) if self.use_graph else self.a(x))
        return (self.b(h, e) if self.use_graph else self.b(h)).squeeze(-1)


def main():
    torch.manual_seed(42)
    tx = pd.read_csv(DATA / "transactions.csv")
    acc = pd.read_csv(DATA / "accounts.csv")
    train_tx = tx[tx.ts < START + 36 * 86_400]
    x1, e1, y, seen1 = graph(train_tx, acc)
    x2, e2, _, seen2 = graph(tx, acc)
    test = seen2 & ~(seen1 & (y == 1))                # unseen mules + all legitimate accounts
    mean, std = x1[seen1].mean(0), x1[seen1].std(0) + 1e-6
    out = {}
    for name, use_graph in [("MLP (account features only)", False), ("GraphSAGE (uses network)", True)]:
        scores = []
        for seed in range(5):
            torch.manual_seed(seed)
            net = Net(use_graph)
            opt = torch.optim.Adam(net.parameters(), lr=0.02, weight_decay=5e-4)
            for _ in range(150):
                opt.zero_grad()
                logit = net((x1 - mean) / std, e1)
                F.binary_cross_entropy_with_logits(logit[seen1], y[seen1], pos_weight=torch.tensor(8.0)).backward()
                opt.step()
            with torch.no_grad():
                s = net((x2 - mean) / std, e2)
            scores.append(average_precision_score(y[test].numpy(), s[test].numpy()))
        out[name] = round(float(np.mean(scores)), 3)
    (ART / "gnn.json").write_text(json.dumps(out, indent=1))
    print("mule-account PR-AUC (mean of 5 seeds):", out)


if __name__ == "__main__":
    main()
