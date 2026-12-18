"""Pure NumPy TF-IDF, LSA (SVD), Spherical K-Means++, and Cosine Silhouette engine."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable

import numpy as np

ENGLISH_STOP_WORDS = frozenset({
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing",
    "down", "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more",
    "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "why", "will", "with", "you", "your",
    "yours", "yourself", "yourselves",
})

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-\_]{1,}")


def tokenize(text: str, ngram_max: int = 2) -> list[str]:
    unigrams = [t for t in TOKEN_RE.findall(text.lower()) if t not in ENGLISH_STOP_WORDS and len(t) >= 2]
    if ngram_max < 2 or len(unigrams) < 2:
        return unigrams
    bigrams = [f"{unigrams[i]} {unigrams[i + 1]}" for i in range(len(unigrams) - 1)]
    return unigrams + bigrams


class TfidfEmbedder:
    """Sublinear TF-IDF vectorizer with L2 normalization implemented in NumPy."""

    def __init__(self, max_features: int = 1200, min_df: int = 1, ngram_max: int = 2) -> None:
        self.max_features = max_features
        self.min_df = min_df
        self.ngram_max = ngram_max
        self.vocab: dict[str, int] = {}
        self.feature_names: list[str] = []
        self.idf: np.ndarray = np.array([], dtype=np.float64)

    def fit_transform(self, docs: Iterable[str]) -> np.ndarray:
        doc_tokens = [tokenize(d, self.ngram_max) for d in docs]
        n_docs = len(doc_tokens)
        if n_docs == 0:
            return np.zeros((0, 0), dtype=np.float64)

        df_counts: Counter[str] = Counter()
        tf_total: Counter[str] = Counter()
        for toks in doc_tokens:
            df_counts.update(set(toks))
            tf_total.update(toks)

        effective_min_df = self.min_df if n_docs >= 20 else 1
        candidates = [
            (term, tf_total[term])
            for term, df in df_counts.items()
            if df >= effective_min_df
        ]
        candidates.sort(key=lambda kv: (-kv[1], kv[0]))
        selected = [term for term, _ in candidates[: self.max_features]]

        self.feature_names = selected
        self.vocab = {term: idx for idx, term in enumerate(selected)}
        n_feats = len(selected)
        if n_feats == 0:
            return np.zeros((n_docs, 1), dtype=np.float64)

        self.idf = np.array(
            [math.log((1.0 + n_docs) / (1.0 + df_counts[t])) + 1.0 for t in selected],
            dtype=np.float64,
        )
        return self._encode_tokens(doc_tokens)

    def transform(self, docs: Iterable[str]) -> np.ndarray:
        doc_tokens = [tokenize(d, self.ngram_max) for d in docs]
        return self._encode_tokens(doc_tokens)

    def _encode_tokens(self, doc_tokens: list[list[str]]) -> np.ndarray:
        n_docs = len(doc_tokens)
        n_feats = len(self.feature_names)
        if n_feats == 0:
            return np.zeros((n_docs, 1), dtype=np.float64)
        mat = np.zeros((n_docs, n_feats), dtype=np.float64)
        for row_i, toks in enumerate(doc_tokens):
            counts = Counter(t for t in toks if t in self.vocab)
            for term, cnt in counts.items():
                col_i = self.vocab[term]
                mat[row_i, col_i] = (1.0 + math.log(cnt)) * self.idf[col_i]
        return l2_normalize(mat)


def l2_normalize(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    return mat / norms


def truncated_svd_lsa(tfidf_mat: np.ndarray, n_components: int = 32) -> np.ndarray:
    """Dimensionality reduction via SVD + L2 normalization for semantic clustering."""
    n_samples, n_feats = tfidf_mat.shape
    k = min(n_components, n_samples - 1, n_feats - 1)
    if k < 2:
        return l2_normalize(tfidf_mat)
    u, s, _ = np.linalg.svd(tfidf_mat, full_matrices=False)
    reduced = u[:, :k] * s[:k]
    return l2_normalize(reduced)


def kmeans_cosine(vectors: np.ndarray, n_clusters: int, seed: int = 42, max_iter: int = 60) -> np.ndarray:
    """Deterministic Spherical K-Means++ clustering on L2-normalized vectors."""
    n = vectors.shape[0]
    if n_clusters >= n:
        return np.arange(n, dtype=int)

    rng = np.random.default_rng(seed)
    # K-Means++ initialization using cosine distance (1 - cos_sim)
    centroids = np.empty((n_clusters, vectors.shape[1]), dtype=np.float64)
    first_idx = int(rng.integers(0, n))
    centroids[0] = vectors[first_idx]

    for c_idx in range(1, n_clusters):
        sims = vectors @ centroids[:c_idx].T
        max_sim = np.max(sims, axis=1)
        dists = np.maximum(0.0, 1.0 - max_sim) ** 2
        total = float(np.sum(dists))
        if total <= 1e-12:
            pick = int(rng.integers(0, n))
        else:
            probs = dists / total
            pick = int(rng.choice(n, p=probs))
        centroids[c_idx] = vectors[pick]

    labels = np.zeros(n, dtype=int)
    for _ in range(max_iter):
        sims = vectors @ centroids.T
        new_labels = np.argmax(sims, axis=1)
        if np.array_equal(new_labels, labels) and _ > 0:
            break
        labels = new_labels
        for c_idx in range(n_clusters):
            mask = labels == c_idx
            if np.any(mask):
                mean_vec = np.mean(vectors[mask], axis=0)
                norm = np.linalg.norm(mean_vec)
                centroids[c_idx] = mean_vec / norm if norm > 0 else mean_vec
            else:
                centroids[c_idx] = vectors[int(rng.integers(0, n))]
    return labels


def cosine_silhouette_score(vectors: np.ndarray, labels: np.ndarray) -> float:
    """Compute mean silhouette score using cosine distance."""
    unique_labels = np.unique(labels)
    if len(unique_labels) < 2 or len(unique_labels) >= len(vectors):
        return 0.0

    dist_mat = np.maximum(0.0, 1.0 - (vectors @ vectors.T))
    n = len(vectors)
    sil_values = np.zeros(n, dtype=np.float64)

    for i in range(n):
        own_lbl = labels[i]
        own_mask = labels == own_lbl
        own_count = int(np.sum(own_mask))
        if own_count <= 1:
            sil_values[i] = 0.0
            continue
        a_i = float(np.sum(dist_mat[i, own_mask])) / (own_count - 1)
        b_i = float("inf")
        for other_lbl in unique_labels:
            if other_lbl == own_lbl:
                continue
            other_mask = labels == other_lbl
            other_mean = float(np.mean(dist_mat[i, other_mask]))
            if other_mean < b_i:
                b_i = other_mean
        denom = max(a_i, b_i)
        sil_values[i] = (b_i - a_i) / denom if denom > 0 else 0.0

    return float(np.mean(sil_values))
