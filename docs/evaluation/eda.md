# Exploratory Data Analysis — MovieLens

Source: [`ml/notebooks/01_eda.ipynb`](../../ml/notebooks/01_eda.ipynb), re-run with `make eda`.
Every number in the tables below comes from that run and is stored in
[`ml/reports/eda/summary.json`](../../ml/reports/eda/summary.json). The rating-value shares in
Section 2 are read from the notebook's rating-distribution chart, and the SHA-256 values come from
the `.sha256` files written by `make data`. Figures are in `ml/reports/eda/`.

Datasets (Harper & Konstan, 2015):

| Dataset | Role | SHA-256 of the zip |
|---|---|---|
| ml-latest-small | development and test fixtures | `696d65a3dfceac7c45750ad32df2c259311949efec81f0f144fdfb91ebc9e436` |
| ml-25m | primary; a documented subset is trained on | `8b21cfb7eb1706b4ec0aac894368d90acf26ebdfb6aced3ebd4ad5bd1eb9c6aa` |

ML-1M (the benchmark dataset) is described when it is first used, in Phase 4.

## 1. Size and sparsity

| | ml-latest-small | ml-25m |
|---|---:|---:|
| Ratings | 100,836 | 25,000,095 |
| Users | 610 | 162,541 |
| Movies rated | 9,724 | 59,047 |
| Movies in catalogue | 9,742 | 62,423 |
| Density (filled user × movie cells) | 1.70% | 0.26% |
| Mean rating | 3.50 | 3.53 |
| Ratings ≥ 4.0 ("relevant") | 48.2% | 49.8% |
| Time span | 1996-03-29 – 2018-09-24 | 1995-01-09 – 2019-11-21 |
| Tag rows | 3,683 | 1,093,360 |

**What this means for the design.** Both rating matrices are almost empty, so every stored matrix
is sparse and `float32` (AGENTS.md §6.1). Ranking is evaluated against *all* unrated items
(§7.4). On the chosen subset that means scoring several thousand candidates per user, so the
scorers must be vectorised. About half of all ratings count as relevant under the ≥ 4.0 rule.
That gives Precision@K a high base rate, which is why the report also gives NDCG and the
beyond-accuracy metrics.

## 2. Rating values

![Rating distribution](../../ml/reports/eda/rating_distribution.png)

The two datasets have almost the same shape. The most common rating is 4.0 (27% of
ratings), followed by 3.0 (20%). Whole-star ratings are much more common than half-star ones,
and the distribution leans positive. Most ratings sit between 3.0 and 5.0, so we expect a model
that predicts the mean plus user and item biases (M0) to be a hard RMSE baseline to beat. Phase 2
measures this.

## 3. Long tail

![Long tail](../../ml/reports/eda/long_tail.png)

| | ml-latest-small | ml-25m |
|---|---:|---:|
| Median ratings per user | 70.5 | 71 |
| Median ratings per movie | 3 | 6 |
| Movies with < 5 ratings | 62.5% | 44.6% |
| Movies with < 20 ratings | 86.7% | 68.8% |
| Share of ratings on the top 1% of movies | 15.7% | 47.6% |
| Share of ratings on the top 10% of movies | 60.0% | 94.0% |
| Share of ratings on the top 20% of movies | 77.0% | 98.3% |

In ml-25m the top 10% of movies receive 94% of all ratings, and more than two thirds of movies
have fewer than 20 ratings.

- **M1 (popularity) is expected to be hard to beat on accuracy.** Ratings concentrate on popular
  movies, so held-out ratings probably do too (Phase 2 measures this on the split). The baseline
  is reported honestly beside every model (§7.4).
- **Coverage and novelty are needed.** An accurate model can still recommend only the head of
  the catalogue. Catalogue coverage, novelty and the discovery slider make this visible.
- **Rarely rated movies give collaborative models almost no signal.** A minimum-ratings-per-movie
  filter (Section 8) removes them from training. They can still be browsed and rated in the
  catalogue.

## 4. Cold start

Every user in both datasets has **at least 20 ratings**, and no user has 5 or fewer. MovieLens
only includes users with 20 or more ratings.

RQ2 asks whether the adaptive weight helps users with few ratings. Because the data has no
such users, it cannot be answered by picking light users. It is answered with the
revealed-ratings experiment in §7.4: reveal each test user's earliest 1, 3, 5, 10, 20 or 50
ratings, score the rest, and compare models at each point. The "≤ 5 ratings" target in §1
refers to this simulated setting.

## 5. Genres

![Movies per genre](../../ml/reports/eda/genres_25m.png)

There are 19 genres, plus "(no genres listed)" (34 movies in latest-small, 5,062 in ml-25m).
Drama and Comedy are by far the largest. Genres alone are a coarse content signal, since any
two dramas look the same, so the content model also needs tag text (Section 6). Every genre
has enough movies to fill a 10–12-movie seed list for onboarding.

## 6. Tags (text for the content model)

| | ml-latest-small | ml-25m |
|---|---:|---:|
| Distinct tags (lower-cased) | 1,475 | 65,403 |
| Catalogue movies with at least one tag | 16.1% | 72.5% |
| Rated movies with at least one tag | 16.0% | 70.9% |
| Ratings that fall on a tagged movie | 47.9% | 99.7% |

Tag coverage is the main limit on the content model (M2). In ml-25m, 99.7% of ratings fall on
movies that have tags, so tags carry real signal on the training data. In latest-small only 16%
of movies have a tag, so M2 runs mostly on genres there. **Content-model results on
latest-small say little about the model**; latest-small is for tests and smoke runs only.

Tags are free text with duplicates that differ only by case and spacing. The notebook
normalises them by lower-casing and stripping. Tags also have timestamps. To avoid leaking
future information into training, the content pipeline only uses a tag if it was applied
before that user's split cutoff (plan Task 2.8).

## 7. Time and same-timestamp ties

![Ratings per year](../../ml/reports/eda/ratings_per_year.png)

| | ml-latest-small | ml-25m |
|---|---:|---:|
| Users whose ratings all fall within one day | 59.3% | 60.4% |
| Median time between a user's first and last rating | 78 min | 72 min |
| Ratings that share an exact (user, timestamp) with another | 23.0% | 24.5% |

Most users rate everything they will ever rate in a single sitting. This has two consequences:

1. **The temporal split must break ties deterministically.** About a quarter of ratings share
   an exact timestamp with another rating by the same user. The per-user split therefore sorts
   by `(timestamp, movie_id)` (plan Task 2.4). Otherwise the train/test boundary for those users
   would depend on file order, and results would not be reproducible.
2. **For single-session users, "latest 20%" is close to a random 20% of that session.** The
   temporal split still prevents the larger leak, where one user's future ratings in a later
   session inform their past. This limitation goes in the evaluation report.

## 8. Chosen ml-25m subset

Method: sample users first (seed 42), then repeat a minimum-ratings filter on users and movies
until nothing more is removed (a k-core). Sampling whole users keeps each user's full history,
which the per-user temporal split needs.

| Sampled users | Min ratings / user | Min ratings / movie | Users kept | Movies kept | Ratings | Density |
|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 20 | 10 | 9,959 | 8,727 | 1,507,370 | 1.73% |
| **10,000** | **20** | **20** | **9,931** | **6,624** | **1,477,996** | **2.25%** |
| 15,000 | 20 | 10 | 14,950 | 10,143 | 2,257,902 | 1.49% |
| 15,000 | 20 | 20 | 14,924 | 7,736 | 2,224,318 | 1.93% |
| 20,000 | 20 | 10 | 19,938 | 11,196 | 3,025,109 | 1.36% |
| 20,000 | 20 | 20 | 19,916 | 8,642 | 2,989,675 | 1.74% |

**Decision: 10,000 sampled users, at least 20 ratings per user and at least 20 per movie.** This
gives 1,477,996 ratings from 9,931 users on 6,624 movies.

- It lands inside the 1–2M target in AGENTS.md §7.1. Both 15k and 20k samples exceed 2M.
- Of the two 10k options, min 20 per movie gives a denser matrix (2.25% vs 1.73%) at almost
  the same rating count. That improves item-KNN neighbour quality, and with 6.6k movies the
  item–item computation and the full-catalogue ranking evaluation stay cheap.
- The cost is a smaller model catalogue: 6,624 movies, 10.6% of ml-25m's 62,423. How the app's
  catalogue relates to the model's movies is an **open decision** (plan decision D6): either the
  app shows only the model's movies, or it shows all movies and only the model's movies can be
  recommended. It must be settled before Task 2.3.

These values go into `ml/configs/data.yaml` in plan Task 2.3. The bold row is reproduced only by
the same sampling method: take the unique `userId`s in `ratings.csv` file order
(`drop_duplicates()`), draw 10,000 with `Series.sample(n=10_000, random_state=42)`, then apply
the k-core. Task 2.3 uses exactly this method.

## 9. Summary of decisions taken from this analysis

| Finding | Decision |
|---|---|
| Density 0.26% (ml-25m) | Sparse `float32` matrices only; vectorised scoring |
| Strong long tail (top 10% of movies = 94% of ratings) | Report M1 honestly; report coverage and novelty; min-ratings-per-movie filter |
| No users with < 20 ratings | Answer RQ2 with the revealed-ratings experiment |
| Genres coarse; tag coverage 72.5% of ml-25m movies | TF-IDF over genre tokens **and** tags; tags limited to before each user's cutoff |
| ~24% of ratings tie on (user, timestamp); 60% single-session users | Split sorts by `(timestamp, movie_id)`; report the single-session limitation |
| 1–2M rating target | 10k users, k-core 20/20 → 1,477,996 ratings |

## Reference

Harper, F. M., & Konstan, J. A. (2015). The MovieLens datasets: History and context. *ACM
Transactions on Interactive Intelligent Systems, 5*(4), Article 19.
https://doi.org/10.1145/2827872
