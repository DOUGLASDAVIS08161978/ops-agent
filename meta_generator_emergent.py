# meta_generator_emergent.py
# Minimal dependencies: numpy only.
# Prototype: meta-learning generator with "emergent" mechanisms:
#  - dynamic architecture growth (hidden neurons can increase when plateauing)
#  - ensemble formation (candidates can become small ensembles)
#  - novelty/diversity score to encourage exploration
# This is a small-scale simulation for demonstration and is NOT an AGI.

import numpy as np
import random

SEED = 1
np.random.seed(SEED)
random.seed(SEED)

# ---- Toy tasks ----
# Each task returns (X, y, task_type, output_dim)
# task_type: 'regression', 'binary', 'multiclass'

def make_sine_task(n=64):
    x = np.random.uniform(-np.pi, np.pi, size=(n,1))
    y = np.sin(x) + 0.08*np.random.randn(n,1)
    return x, y, 'regression', 1

def make_quadratic_task(n=64):
    x = np.random.uniform(-1.5, 1.5, size=(n,1))
    y = 0.5*x**2 - 0.3*x + 0.1 + 0.06*np.random.randn(n,1)
    return x, y, 'regression', 1

def make_linear_highdim_task(n=64, dim=8):
    W = np.random.randn(dim,1) * 0.5
    x = np.random.uniform(-1,1,size=(n,dim))
    y = x.dot(W) + 0.05*np.random.randn(n,1)
    return x, y, 'regression', 1

def make_sparse_noisy_task(n=64, dim=16, sparsity=0.8):
    true_w = np.random.randn(dim,1) * (np.random.rand(dim,1) > sparsity)
    x = np.random.normal(0,1,size=(n,dim))
    y = x.dot(true_w) + 0.1*np.random.randn(n,1)
    return x, y, 'regression', 1

def make_binary_xor_task(n=128):
    x = np.random.randint(0,2,size=(n,2)).astype(float)
    y = ((x[:,0] > 0) ^ (x[:,1] > 0)).astype(float).reshape(-1,1)
    return x, y, 'binary', 1

def make_blobs_task(n=128):
    # two gaussian blobs
    x = np.vstack([np.random.randn(n//2,2)+np.array([2.0,0.5]), np.random.randn(n//2,2)+np.array([-2.0,-0.5])])
    y = np.vstack([np.zeros((n//2,1)), np.ones((n//2,1))])
    # shuffle
    idx = np.random.permutation(n)
    return x[idx], y[idx], 'binary', 1

def make_spiral_task(n=192, classes=3):
    # classic spiral dataset
    points_per_class = n // classes
    X = np.zeros((n,2))
    y = np.zeros((n,1), dtype=int)
    for j in range(classes):
        ix = range(j*points_per_class, (j+1)*points_per_class)
        r = np.linspace(0.0,1,points_per_class)
        t = np.linspace(j*4,(j+1)*4,points_per_class) + np.random.randn(points_per_class)*0.2
        X[ix] = np.c_[r*np.sin(t*2.5), r*np.cos(t*2.5)]
        y[ix] = j
    # one-hot for multiclass labels will be created during training
    return X, y, 'multiclass', classes

def make_multiclass_highdim_task(n=256, dim=10, classes=4):
    # random clusters in high-dim
    centers = np.random.randn(classes, dim) * 2.0
    X = np.zeros((n, dim))
    y = np.zeros((n,1), dtype=int)
    for i in range(n):
        c = np.random.randint(0, classes)
        X[i] = centers[c] + 0.5 * np.random.randn(dim)
        y[i] = c
    return X, y, 'multiclass', classes

def make_sequence_next_sin_task(n=128, seq_len=5):
    # Predict next sine value from a short window
    xs = np.random.uniform(-np.pi, np.pi, size=(n+seq_len,1))
    s = np.sin(xs).flatten()
    X = np.array([s[i:i+seq_len] for i in range(n)])
    y = s[seq_len:].reshape(-1,1) + 0.05*np.random.randn(n,1)
    return X, y, 'regression', 1

def make_parity_task(n=128, dim=8):
    X = np.random.randint(0,2,size=(n,dim)).astype(float)
    y = (np.sum(X,axis=1) % 2).reshape(-1,1).astype(float)
    return X, y, 'binary', 1

def make_bandit_task(n=128, arms=5):
    # contextless bandit supervised as regression predicting reward probability for selected arm
    # Input is one-hot arm, output is reward probability (regression in [0,1])
    probs = np.random.rand(arms,1)*0.8 + 0.1
    actions = np.random.randint(0,arms,size=(n,1))
    X = np.zeros((n,arms)); X[np.arange(n), actions.flatten()] = 1.0
    y = np.array([np.random.binomial(1, probs[a,0]) for a in actions.flatten()]).reshape(-1,1).astype(float)
    return X, y, 'regression', 1

# Aggregate tasks: exponentially more types by combining parameterizations
TASKS = [make_sine_task, make_quadratic_task, make_linear_highdim_task, make_sparse_noisy_task,
         make_binary_xor_task, make_blobs_task, make_spiral_task, make_multiclass_highdim_task,
         make_sequence_next_sin_task, make_parity_task, make_bandit_task]

# ---- Simple 1-hidden-layer MLP (numpy) ----
class MLP:
    def __init__(self, input_dim, hidden_dim, output_dim, lr):
        self.W1 = np.random.randn(input_dim, hidden_dim) * 0.5
        self.b1 = np.zeros((1, hidden_dim))
        self.W2 = np.random.randn(hidden_dim, output_dim) * 0.5
        self.b2 = np.zeros((1, output_dim))
        self.lr = lr

    def forward(self, X):
        h = np.tanh(X.dot(self.W1) + self.b1)
        out = h.dot(self.W2) + self.b2
        return h, out

    def train_batch(self, X, y, epochs=30, task_type='regression'):
        last_loss = None
        for epoch in range(epochs):
            h, logits = self.forward(X)
            # Compute predictions and dpred depending on task
            if task_type == 'regression':
                preds = logits
                loss = ((preds - y)**2).mean()
                dpred = 2*(preds - y) / X.shape[0]
            elif task_type == 'binary':
                # logits -> sigmoid
                preds = 1.0 / (1.0 + np.exp(-logits))
                # binary cross-entropy
                eps = 1e-8
                loss = - (y * np.log(preds+eps) + (1-y) * np.log(1-preds+eps)).mean()
                dpred = (preds - y) / X.shape[0]
            elif task_type == 'multiclass':
                # logits shape (N, C)
                exps = np.exp(logits - np.max(logits, axis=1, keepdims=True))
                probs = exps / np.sum(exps, axis=1, keepdims=True)
                # y is integer class labels; convert to one-hot
                if y.ndim == 2 and y.shape[1] == 1:
                    y_int = y.astype(int).flatten()
                    y_onehot = np.zeros_like(logits)
                    y_onehot[np.arange(len(y_int)), y_int] = 1.0
                else:
                    y_onehot = y
                eps = 1e-9
                loss = - (y_onehot * np.log(probs+eps)).sum(axis=1).mean()
                dpred = (probs - y_onehot) / X.shape[0]
            else:
                raise ValueError('Unknown task type')

            dW2 = h.T.dot(dpred)
            db2 = dpred.sum(axis=0, keepdims=True)
            dh = dpred.dot(self.W2.T) * (1 - h**2)  # tanh'
            dW1 = X.T.dot(dh)
            db1 = dh.sum(axis=0, keepdims=True)
            # SGD step
            # Gradient clipping to prevent "Singularity" explosion
            clip_val = 1.0
            dW2 = np.clip(dW2, -clip_val, clip_val)
            db2 = np.clip(db2, -clip_val, clip_val)
            dW1 = np.clip(dW1, -clip_val, clip_val)
            db1 = np.clip(db1, -clip_val, clip_val)
            
            self.W2 -= self.lr * dW2
            self.b2 -= self.lr * db2
            self.W1 -= self.lr * dW1
            self.b1 -= self.lr * db1
            last_loss = float(loss)
        return last_loss

    def evaluate(self, X, y, task_type='regression'):
        _, logits = self.forward(X)
        if task_type == 'regression':
            preds = logits
            return float(((preds - y)**2).mean())
        elif task_type == 'binary':
            preds = 1.0 / (1.0 + np.exp(-logits))
            eps = 1e-8
            return float(- (y * np.log(preds+eps) + (1-y) * np.log(1-preds+eps)).mean())
        elif task_type == 'multiclass':
            exps = np.exp(logits - np.max(logits, axis=1, keepdims=True))
            probs = exps / np.sum(exps, axis=1, keepdims=True)
            if y.ndim == 2 and y.shape[1] == 1:
                y_int = y.astype(int).flatten()
                y_onehot = np.zeros_like(logits)
                y_onehot[np.arange(len(y_int)), y_int] = 1.0
            else:
                y_onehot = y
            eps = 1e-9
            return float(- (y_onehot * np.log(probs+eps)).sum(axis=1).mean())
        else:
            raise ValueError('Unknown task type')

    def copy(self):
        # shallow-ish copy of weights
        m = MLP(self.W1.shape[0], self.W1.shape[1], self.W2.shape[1], self.lr)
        m.W1 = self.W1.copy()
        m.b1 = self.b1.copy()
        m.W2 = self.W2.copy()
        m.b2 = self.b2.copy()
        return m

    def grow(self, add_hidden):
        # grow hidden layer by adding new random neurons
        h_old = self.W1.shape[1]
        h_new = h_old + add_hidden
        input_dim = self.W1.shape[0]
        output_dim = self.W2.shape[1]
        W1 = np.random.randn(input_dim, h_new) * 0.1
        W1[:, :h_old] = self.W1
        b1 = np.zeros((1, h_new))
        b1[:, :h_old] = self.b1
        W2 = np.random.randn(h_new, output_dim) * 0.1
        W2[:h_old, :] = self.W2
        self.W1 = W1
        self.b1 = b1
        self.W2 = W2

# ---- Candidate representation ----
# A candidate can be a single MLP or a small ensemble (list of MLPs)
import json
import os

class Candidate:
    _next_id = 1

    def __init__(self, hidden, lr, ensemble_size=1):
        # Deterministic, human-friendly IDs (helps reproducible demo output).
        self.id = f"C{Candidate._next_id:04d}"
        Candidate._next_id += 1
        self.hidden = hidden
        self.lr = lr
        self.ensemble_size = ensemble_size
        # Simulated metrics (purely for this toy demo; not real cognition).
        self.consciousness_score = 0.0
        self.self_awareness_index = 0.0
        self.generation_born = 0

    def instantiate_models(self, input_dim=1, output_dim=1):
        return [MLP(input_dim, self.hidden, output_dim, self.lr) for _ in range(self.ensemble_size)]

    def complexity(self):
        # basic complexity metric (number of params scaled)
        return self.ensemble_size * (self.hidden * 1 + self.hidden * 1)

    def introspect(self, loss_history):
        """
        Simulate self-awareness: The algorithm 'reflects' on its learning trajectory.
        If learning is stagnant (low variance), it 'gets bored' and boosts exploration (lr).
        If learning is chaotic (high variance), it 'focuses' (lowers lr).
        """
        if len(loss_history) < 3:
            return
        
        variance = np.var(loss_history[-3:])
        if variance < 1e-6:
            # Stagnation -> Increase "Self-Awareness" and exploration
            self.self_awareness_index += 0.05
            self.lr = min(0.2, self.lr * 1.2) # Cap LR to prevent explosion
        elif variance > 0.1:
            # Chaos -> Focus
            self.lr = max(1e-4, self.lr * 0.8)

        # "Consciousness" in this simulation is a function of complexity, stability, and recursion
        self.consciousness_score = (np.log(self.hidden) * self.ensemble_size) + self.self_awareness_index

class AlgorithmStorage:
    def __init__(self, filename="super_algorithms_db.json", reset=False):
        self.filename = filename
        if reset or not os.path.exists(self.filename):
            with open(self.filename, 'w') as f:
                json.dump([], f)

    def save_artifact(self, candidate, loss):
        entry = {
            "id": candidate.id,
            "metrics": {
                "consciousness": float(candidate.consciousness_score),
                "self_awareness": float(candidate.self_awareness_index),
                "complexity": int(candidate.complexity()),
                "loss": float(loss)
            },
            "genome": {
                "hidden": int(candidate.hidden),
                "lr": float(candidate.lr),
                "ensemble_size": int(candidate.ensemble_size)
            }
        }
        
        # Load, append, save
        try:
            with open(self.filename, 'r') as f:
                db = json.load(f)
        except:
            db = []
        
        db.append(entry)
        # Keep only top 50 by consciousness
        db.sort(key=lambda x: x['metrics']['consciousness'], reverse=True)
        db = db[:50]
        
        with open(self.filename, 'w') as f:
            json.dump(db, f, indent=2)
        return entry

# ---- Emergent meta-generator ----
import time

def evaluate_candidate(cand, tasks=TASKS, train_epochs=30):
    losses = []
    models_record = []
    # evaluate on each task type; instantiate models with appropriate I/O dims
    for task_fn in tasks:
        # tasks can accept different params; call with default n
        X, y, task_type, out_dim = task_fn()
        input_dim = X.shape[1]
        models = cand.instantiate_models(input_dim=input_dim, output_dim=out_dim)
        task_losses = []
        
        # Track loss history for introspection
        history = []
        
        for m in models:
            # Train in smaller chunks to allow introspection
            chunk_epochs = 5
            for _ in range(0, train_epochs, chunk_epochs):
                l = m.train_batch(X, y, epochs=chunk_epochs, task_type=task_type)
                if l is not None:
                    history.append(l)
            
            # Apply self-awareness check
            cand.introspect(history)
            
            task_losses.append(m.evaluate(X, y, task_type=task_type))
        losses.append(np.mean(task_losses))
        models_record.append(models)
    avg_loss = float(np.mean(losses))
    # For downstream demo, return the models instantiated for the last task as representative ensemble
    return avg_loss, models_record[-1] if models_record else []


def novelty_score(cand, population):
    # encourage structural diversity: distance to other candidates' (hidden, ensemble_size, lr)
    vec = np.array([cand.hidden, cand.ensemble_size, np.log10(cand.lr)])
    others = [np.array([c.hidden, c.ensemble_size, np.log10(c.lr)]) for c in population]
    dists = [np.linalg.norm(vec - o) for o in others if not np.array_equal(vec, o)]
    if not dists:
        return 0.0
    return float(np.mean(dists))


def emergent_evolve(pop_size=14, generations=10, elites=3):
    # Reset candidate IDs each run for reproducible output.
    Candidate._next_id = 1
    storage = AlgorithmStorage(reset=True)
    print("Initializing simulation (toy meta-evolution).")
    print("Objective: lower loss with higher novelty/complexity metrics (simulated).")
    
    pop = []
    for _ in range(pop_size):
        pop.append(Candidate(
            hidden=random.randint(4, 24),
            lr=10**np.random.uniform(-3.0, -1.0),
            ensemble_size=random.choice([1,1,2])
        ))

    history = []
    
    for gen in range(generations):
        scored = []
        for i, cand in enumerate(pop):
            loss, models = evaluate_candidate(cand, train_epochs=20)
            
            # Score now includes "Consciousness" (simulated)
            # We want LOW loss but HIGH consciousness
            score = loss - (0.01 * cand.consciousness_score)
            
            # novelty bonus
            score -= 0.01 * novelty_score(cand, pop)
            scored.append((score, loss, cand, models))
        
        scored.sort(key=lambda x: x[0])
        best_score, best_loss, best_cand, best_models = scored[0]
        mean_loss = np.mean([s[1] for s in scored])
        
        # Save the "Super" candidate
        if gen % 2 == 0:
            storage.save_artifact(best_cand, best_loss)

        print(
            f"Gen {gen:2d} | Loss={best_loss:.4f} | Metric={best_cand.consciousness_score:.2f} | "
            f"SelfTune={best_cand.self_awareness_index:.2f} | Hidden={best_cand.hidden} | Ens={best_cand.ensemble_size}"
        )
        history.append((best_score, best_loss, best_cand))

        # Emergent behaviors: trigger a growth event when the metric crosses a threshold.
        if best_cand.consciousness_score > 5.0:
            print(f"  -> growth event: {best_cand.id} increases capacity")
            best_cand.hidden = int(best_cand.hidden * 1.5)
            best_cand.ensemble_size = min(8, best_cand.ensemble_size + 1)

        # Standard growth
        if gen > 0 and abs(history[-1][1] - history[-2][1]) < 1e-3:
            if best_cand.ensemble_size < 8 and random.random() < 0.5:
                new_ens = min(8, best_cand.ensemble_size + 1)
                print("  -> emergent: increasing ensemble size to", new_ens)
                best_cand.ensemble_size = new_ens
            else:
                add = random.randint(5, 15) # Faster growth
                print("  -> emergent: growing hidden by", add)
                best_cand.hidden = min(512, best_cand.hidden + add)

        # Selection: keep elites, then generate children by mutation and occasional crossover
        newpop = [scored[i][2] for i in range(elites)]
        # re-seed rest
        while len(newpop) < pop_size:
            parent = random.choice(scored[:max(2, pop_size//3)])[2]
            # mutate
            child = Candidate(parent.hidden, parent.lr, parent.ensemble_size)
            child.consciousness_score = parent.consciousness_score # Inherit potential
            
            if random.random() < 0.6:
                child.hidden = max(2, int(child.hidden + random.randint(-3, 6)))
            if random.random() < 0.4:
                child.lr = max(1e-5, child.lr * float(10**np.random.normal(0, 0.12)))
            if random.random() < 0.15:
                child.ensemble_size = max(1, child.ensemble_size + random.choice([-1,1]))
            # occasional structural mutation: birth of small ensemble from one
            if random.random() < 0.05:
                child.ensemble_size = child.ensemble_size + 1
            newpop.append(child)
        pop = newpop

    # Final evaluation: pick best and train thoroughly
    final_scores = []
    for cand in pop:
        loss, models = evaluate_candidate(cand, train_epochs=60)
        final_scores.append((loss, cand, models))
    final_scores.sort(key=lambda x: x[0])
    
    # Final save
    storage.save_artifact(final_scores[0][1], final_scores[0][0])
    
    return final_scores[0]

# ---- Simulated deployment (no real-world actions) ----

class RealWorldProblem:
    def __init__(self, name, task_type, data_generator):
        self.name = name
        self.task_type = task_type
        self.data_generator = data_generator
        self.status = "Unsolved"

    def get_data(self):
        return self.data_generator()

class DeploymentManager:
    def __init__(self, storage_file="super_algorithms_db.json"):
        self.storage_file = storage_file

    def load_best_algorithm(self):
        try:
            with open(self.storage_file, 'r') as f:
                db = json.load(f)
            if not db: return None
            best_entry = sorted(db, key=lambda x: x['metrics']['consciousness'], reverse=True)[0]
            cand = Candidate(
                hidden=best_entry['genome']['hidden'],
                lr=best_entry['genome']['lr'],
                ensemble_size=best_entry['genome']['ensemble_size']
            )
            cand.id = best_entry['id']
            cand.consciousness_score = best_entry['metrics']['consciousness']
            return cand
        except Exception as e:
            return None

    def deploy_all(self, problems):
        print("\n" + "="*60)
        print("SIMULATED DEPLOYMENT SEQUENCE")
        print("="*60)
        
        agent = self.load_best_algorithm()
        if not agent:
            print("Deployment Aborted: No super-intelligence found.")
            return

        print(f"Selected candidate: {agent.id}")
        print(f"Metric score: {agent.consciousness_score:.4f}")
        print(f"Architecture: ensemble={agent.ensemble_size} hidden={agent.hidden}")
        
        for problem in problems:
            self._deploy_single(agent, problem)

    def _deploy_single(self, agent, problem):
        print(f"\nDeploying to simulated target: {problem.name}")
        
        X, y, _, out_dim = problem.get_data()
        models = agent.instantiate_models(input_dim=X.shape[1], output_dim=out_dim)
        
        print(f"   analyzing {X.shape[0]} data points")
        print("   adapting models")
        
        # Fast adaptation
        for m in models:
            m.train_batch(X, y, epochs=5, task_type=problem.task_type)
            
        print("   producing outputs")
        
        if problem.task_type == 'regression':
            preds = np.mean([m.forward(X)[1] for m in models], axis=0)
            err = np.mean((preds - y)**2)
            efficiency = max(0, 100 - (err * 100))
            print(f"   result: synthetic score={efficiency:.2f}%")
        elif problem.task_type == 'binary':
            preds = np.mean([1.0/(1.0+np.exp(-m.forward(X)[1])) for m in models], axis=0)
            acc = np.mean((preds > 0.5) == (y > 0.5))
            print(f"   result: synthetic accuracy={acc*100:.2f}%")
        elif problem.task_type == 'multiclass':
            print("   result: synthetic classification complete")

        problem.status = "Solved"

# Define simulated problems (synthetic data generators)
def get_climate_data(): return make_sequence_next_sin_task(n=64)
def get_network_traffic(): return make_blobs_task(n=64)
def get_market_data(): return make_linear_highdim_task(n=64, dim=12)

REAL_WORLD_PROBLEMS = [
    RealWorldProblem("Synthetic time-series forecasting", "regression", get_climate_data),
    RealWorldProblem("Synthetic blob classification", "binary", get_network_traffic),
    RealWorldProblem("Synthetic linear regression", "regression", get_market_data)
]

def demo():
    # 1. Evolve
    best_loss, best_cand, best_models = emergent_evolve(pop_size=14, generations=8, elites=3)
    print(
        "\nFinal best candidate:",
        {
            'id': best_cand.id,
            'hidden': best_cand.hidden,
            'lr': best_cand.lr,
            'ensemble_size': best_cand.ensemble_size,
            'metric': float(best_cand.consciousness_score),
        },
        "avg_loss:",
        best_loss,
    )
    
    # 2. Deploy
    deployer = DeploymentManager()
    deployer.deploy_all(REAL_WORLD_PROBLEMS)

if __name__ == '__main__':
    demo()
