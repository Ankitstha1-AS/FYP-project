# Data Flow Diagrams

Notation: rectangles are external entities, rounded boxes are processes, and cylinders are data
stores (D1–D9). Store names match database tables (`docs/design/erd.md`) or directories.

## Level 0 — Context

```mermaid
flowchart LR
    V["Viewer"]
    A["Administrator"]
    T["TMDB API"]
    M["MovieLens<br/>(GroupLens)"]
    S(("0<br/>CineMatch"))

    V -->|credentials, ratings, feedback,<br/>genre picks, searches| S
    S -->|catalogue pages, explained<br/>recommendations, own data export| V
    A -->|activate / rollback / retrain| S
    S -->|model metrics, usage stats,<br/>job status| A
    T -->|posters, overviews| S
    M -->|rating, movie and tag files| S
```

## Level 1 — Main processes

```mermaid
flowchart TB
    V["Viewer"]
    A["Administrator"]
    T["TMDB API"]
    M["MovieLens"]

    P1(["1.0 Manage account<br/>and session"])
    P2(["2.0 Browse and<br/>search catalogue"])
    P3(["3.0 Record ratings<br/>and feedback"])
    P4(["4.0 Generate explained<br/>recommendations"])
    P5(["5.0 Train and<br/>evaluate models"])
    P6(["6.0 Administer<br/>models and usage"])
    P7(["7.0 Load catalogue<br/>(seed_movies, cache_tmdb)"])

    D1[("D1 users")]
    D2[("D2 refresh_tokens")]
    D3[("D3 movies")]
    D4[("D4 ratings")]
    D5[("D5 feedback")]
    D6[("D6 watchlist")]
    D7[("D7 model_registry/")]
    D8[("D8 model_versions")]
    D9[("D9 recommendation_logs")]

    V -->|email, password| P1
    P1 -->|tokens| V
    P1 <--> D1
    P1 <--> D2

    V -->|query, filters| P2
    D3 --> P2
    P2 -->|movie pages| V
    M -->|movies.csv| P7
    T -->|posters, overviews| P7
    P7 -->|movie rows| D3

    V -->|star rating, thumbs, not interested,<br/>watchlist add/remove| P3
    P3 --> D4
    P3 --> D5
    P3 <--> D6
    D4 -->|own ratings| P3
    P3 -->|saved rating, own ratings,<br/>watchlist| V

    V -->|request, mood, discovery| P4
    D4 --> P4
    D5 --> P4
    D1 -->|genre picks| P4
    D3 -->|titles, id map| P4
    D7 -->|active model artifacts| P4
    P4 -->|ranked list + reasons| V
    P4 --> D9

    M -->|ratings, movies, tags| P5
    P5 -->|vNNN artifacts + manifest| D7

    A -->|activate, rollback, retrain| P6
    D7 --> P6
    P6 <--> D8
    D9 -->|latency, counts| P6
    D4 --> P6
    P6 -->|metrics, stats| A
    P6 -->|retrain job| P5
```

Process 5.0 runs in the offline `ml` container and never reads the application database: app
users' ratings do not feed training. Training uses MovieLens only, so the evaluation stays
reproducible from the dataset hash. Process 4.0 reads the app's ratings at request time and
scores them with the trained model.

## Level 2 — 4.0 Generate explained recommendations

```mermaid
flowchart TB
    V["Viewer"]
    D1[("D1 users")]
    D3[("D3 movies")]
    D4[("D4 ratings")]
    D5[("D5 feedback")]
    D7[("D7 active model<br/>(in memory)")]
    D9[("D9 recommendation_logs")]

    P41(["4.1 Build user signals<br/>ratings + feedback pseudo-ratings,<br/>exclusions, genres"])
    P42(["4.2 Score candidates<br/>content C, collaborative R"])
    P43(["4.3 Blend<br/>S = α(n_u)·C + (1 − α(n_u))·R"])
    P44(["4.4 Filter and rank<br/>remove rated / excluded / not in<br/>catalogue; mood, discovery; heap top-N"])
    P45(["4.5 Explain<br/>content / collaborative / popular<br/>reason from the same signals"])
    P46(["4.6 Log and respond"])

    V -->|limit, mood, discovery| P41
    D4 --> P41
    D5 --> P41
    D1 --> P41
    D3 -->|movie id ↔ MovieLens id| P41
    P41 -->|signals| P42
    D7 --> P42
    P42 --> P43
    P43 -->|scores| P44
    D3 -->|catalogue ids| P44
    P44 -->|top-N ids| P45
    D7 --> P45
    D3 -->|titles| P45
    P45 -->|items + reasons| P46
    P46 --> D9
    P46 -->|recommendation list| V
```

A user with no ratings skips 4.2–4.3. Process 4.4 then takes the popular-in-genre lists from the
model, and 4.5 gives `popular` reasons.
