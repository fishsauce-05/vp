# Diagram description format

One text file per diagram. Fields are separated by `|`; trailing fields may be left out. Lines starting with `#` are comments.

```text
DIAGRAM|type|name|layout
N|id|kind|label|x|y|w|h|body|parent
E|kind|from|to|label|fromMult|toMult|fromRole|toRole|points
```

`type` is one of `class`, `layer`, `usecase`, `activity`, `dfd`, `sequence`, `erd`. `layout` is `none`, `route`, or `orthogonal` / `hierarchic` for shapes without coordinates.

Every connector is drawn in Visual Paradigm's rectilinear (orthogonal) style, so lines run only across and down and meet at right angles. `route` also runs VP's orthogonal connector router after drawing: the shapes stay where the description puts them and VP routes every line again so that it lands on the shapes and goes round them. Use `route` for class, layer, ORM and ERD diagrams, where VP sizes the boxes to their text and a hand-made route measured for other sizes would miss them; keep `none` for activity, use case and DFD diagrams, whose boxes have fixed sizes and whose hand-made routes VP keeps. render_svg.py draws an edge without `points` between two boxes as a right-angled line too: straight when they face each other, otherwise a Z through the gap between them. The file name becomes the `.vpp` and PNG name, and `name` the diagram's name in VP. Nodes must come before the edges.

## Nodes

| Diagram | Kinds |
|---|---|
| class, layer | `class` `abstract` `interface` `enum` `package` `persistable` (a class with «ORM Persistable», for the ORM class diagrams of the data model chapter) |
| usecase | `actor` `usecase` `system` |
| activity | `lane` `initial` `final` `action` `decision` `merge` `fork` `join` |
| dfd | `external` `process` `store` |
| sequence | `seqactor` `lifeline` (coordinates optional: placed left to right) |
| erd | `table` |

`w` and `h` are optional: leave them empty and VP fits the shape to its text. Do this for classes with methods, because a width that is too small cuts the signature with no warning. `parent` is the id of the enclosing `system` or `package`, which must be big enough to hold it.

**Body of a class:** attributes, `//`, operations, each list separated by `;`. A leading `-`, `+` or `#` sets visibility; analysis classes use none, design classes use them. Commas are allowed only in parameter lists.

```text
N|sv|class|SearchService|80|210|||-limit:int//+searchText(text:str,limit:int):list;+viewProduct(productId:int):Product|app
```

**Body of a table:** columns separated by `;`, each `name:type:FLAGS`, with flags among `PK`, `FK`, `U`, `N` (nullable), for example `PK,FK` for part of a composite key. Use types VP knows, such as `integer`, `varchar(255)`, `timestamp`; `vp_draw.py` reports any other type, and SQLite is happy with these too. Join tables with an `fk` edge for each `FK` column: it is the edge that creates that column.

```text
N|o|table|orders|340|40|||orderId:integer:PK;customerId:integer:FK;total:integer|
```

## Edges

| Kind | Meaning | from → to |
|---|---|---|
| `generalization` | hollow triangle at `from` | general class → specific class |
| `realization` | dashed, hollow triangle at `from` | interface → implementing class |
| `association` | line | either way, multiplicities and roles apply |
| `composition`, `aggregation` | diamond at `from` | whole → part |
| `dependency` | dashed arrow; label `use` gives «use» | user → used |
| `include`, `extend` | use case relationships | base → included; extending → base, as drawn |
| `control` | activity flow, label is the guard | |
| `dataflow` | DFD flow, label is the data | |
| `message` | sequence message, label `method(args)`; in order of the lines, top to bottom | caller → callee |
| `fk` | foreign key, `fromMult` and `toMult`; label is the column name if ambiguous | parent table → child table |

`points` is an optional route, `x,y x,y ...`, from the `from` shape to the `to` shape. Use it for right-angled lines and to keep two flows between the same shapes apart: without a route, both directions of a `dataflow` run on one line and their labels overlap.

## Getting a good picture

- Sketch on a grid first, with related classes in the same row. Wide diagrams shrink in the report: stay under about 1300 by 900.
- Give every long connection a route, and let lines cross as little as possible.
- Labels sit near the middle of a line, so keep that spot clear of other shapes.
- A class of N attributes needs about `30 + 16 × N` in height when you fix it by hand.
- In `sequence`, a message whose method name exists on the callee is checked against the code; write return messages as plain words such as `product list`.
- `system` and `package` must be declared before what they contain, and their children use `parent`.
- Activity diagrams use swimlanes: one `lane` per participant (Customer, System, an external system), side by side with the same `y` and height, declared first, with every other shape naming its lane in `parent`. Flows that change lane go out of the side and down into the top, as right-angled routes.

## Marks on figures

`N|m1|mark|1|x|y|||` draws a numbered red square and `N|h1|highlight||x|y|w|h||` a red frame, as the sample essays do; explain each number in a list under the figure. Only render_svg.py draws them; Visual Paradigm ignores them. Put them last.

## Names

Keep the diagram name (second field of DIAGRAM) short, such as `ORM: Catalogue`: VP names its exported image after it, and a long name in a long folder passes the 260-character path limit of Windows.
