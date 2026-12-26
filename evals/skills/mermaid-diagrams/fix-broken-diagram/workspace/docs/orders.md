# Orders

An order moves through these states.

```mermaid
stateDiagram-v2
    [*] --> new
    new --> in-progress : paid
    in-progress --> shipped : packed
    shipped --> [*]
```
