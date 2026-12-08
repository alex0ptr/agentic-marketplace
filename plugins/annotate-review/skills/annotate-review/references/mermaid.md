# Mermaid in the report

Prefer a diagram over prose whenever structure, flow or dependency is the point. Pick the type by what it must show:

| Show | Diagram |
|---|---|
| Components, services, packages and how they connect (architecture, before/after) | `architecture-beta` with edge labels |
| Who calls whom, in which order (request flow, use case) | `sequenceDiagram` |
| Decision logic, branching, state of a pipeline | `flowchart` |

Before/after: when the structure or a flow changes, draw two diagrams with the same layout and ids, "Before" then "After", side by side in a `.compare` grid (stacks on narrow screens). Use `.compare.stacked` when a diagram is wider than about 4 nodes, otherwise the text gets too small. Mark what changed: in flowcharts with `classDef added/changed/removed`; in `architecture-beta` by putting new parts in a group titled `[New]` or naming them `[X (new)]`, and by labelling new edges. Skip "Before" for purely additive changes where it would be empty or trivial.

## Rules that keep diagrams rendering everywhere

The local report loads mermaid 12.4.0; an Artifact gets the platform's mermaid (11.16.x at the time of writing). These rules work on both:

- **Quote every edge label** in `architecture-beta`: `-["HTTPS 443"]->`. Unquoted labels with `,` or `:` fail before mermaid 11.17.
- Labels never contain `[`, `]` or line breaks.
- **Built-in icons only** in `architecture-beta`: `cloud`, `database`, `disk`, `internet`, `server`. Iconify packs (`logos:...`) are not loaded in Artifacts.
- Keep labels on vertical edges (`:T`/`:B`) to one or two short words; mermaid rotates and wraps them per character on short edges. Put long labels on horizontal edges.
- `{group}` after a service id attaches an edge to the group border; it always names a service inside the group, never the group id.
- In flowcharts, quote node text that contains punctuation: `A["parse(input)"]`; use `<br/>` for line breaks. Escape `<`/`>` in node text as `&lt;`/`&gt;`.
- One diagram per `<pre class="mermaid">`, wrapped in `<div class="diagram">`.
- Ids are short and stable (`api`, `db`, `worker`), titles carry the readable name.

## architecture-beta syntax

```
architecture-beta
    group <id>(<icon>)[<Title>] (in <parentGroup>)?
    service <id>(<icon>)[<Title>] (in <group>)?
    junction <id> (in <group>)?
    <id>{group}?:<L|R|T|B> <?(--|-["label"]-)>? <L|R|T|B>:<id>{group}?
```

`<` before and `>` after the dashes draw arrow heads. Edge labels are documented in mermaid PR #8592 (grammar support exists in released versions; the docs are pending).

Example, before and after introducing a cache:

```
architecture-beta
    group backend(server)[Backend]
    service web(internet)[Web client]
    service api(server)[API] in backend
    service db(database)[Postgres] in backend
    web:R -["REST"]-> L:api
    api:R -["SQL"]-> L:db
```

```
architecture-beta
    group backend(server)[Backend]
    service web(internet)[Web client]
    service api(server)[API] in backend
    service cache(disk)[Redis (new)] in backend
    service db(database)[Postgres] in backend
    web:R -["REST"]-> L:api
    api:R -["read-through"]-> L:cache
    cache:R -["SQL on miss"]-> L:db
```

## sequenceDiagram tips

- Declare participants in reading order with short aliases: `participant S as SyncService`.
- `Note over A,B:` for invariants and edge cases; `alt/else`, `opt`, `loop` for branches.
- Use `rect rgb(...)` sparingly to highlight the new part of a flow in the "After" diagram.

## flowchart tips

```
flowchart TD
    classDef added stroke:#2f7a4f,stroke-width:3px
    classDef changed stroke:#9a6200,stroke-width:3px,stroke-dasharray:4 3
    classDef removed stroke:#b3261e,stroke-width:2px,stroke-dasharray:2 2,opacity:0.6
    a["validate"] --> b{"cached?"}:::added
```
