# DataMate Challenge Evaluation

---

## Per-question Scoring

Each answer is scored **correct**, **wrong**, or **abstain**:
- An answer of type `abstain` (or a missing answer) is an **abstain**.
- Any other answer is **correct** only if its `type` equals the reference type and its `value` matches the reference; otherwise it is **wrong**.
- **No partial credit.**

### Ranking Questions
- Rankings use the criterion stated in the question, or the rulebook default when the question gives none, in descending order of that criterion over valid orders only; elements with equal values are ordered by code, ascending.
- Questions whose reference ranking has a tie at the $k$ boundary (or at rank 1 for “… nhất” questions) are excluded from the test sets.
- When fewer than $k$ candidates exist, the reference answer is all of them.

---

## Metric: Penalized Accuracy (PA)

The leaderboard metric is **Penalized Accuracy (PA)** over the $N$ questions of a test set:

$$
\text{PA} = \frac{1}{N} \sum_{i=1}^{N} s_i, \quad s_i = \begin{cases}
1 & \text{answer } i \text{ is correct} \\
0 & \text{answer } i \text{ is abstain} \\
-1 & \text{answer } i \text{ is wrong}
\end{cases}
$$

- Any answer given to an unanswerable question counts as wrong.
- All questions carry equal weight.
- Ties in the final ranking are broken by total inference time in the organizers’ re-run, then by earlier submission.
