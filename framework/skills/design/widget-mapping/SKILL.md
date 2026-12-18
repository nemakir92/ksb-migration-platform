---
id: widget-mapping
group: design
version: 1.0.0
used_by: [ux-api-designer]
deterministic_first: widget_mapper
rules: null
---
# widget-mapping

## Purpose
Map Mendix widgets to components of the project's design system.

## Procedure
1. Load `framework/design-systems/<id>/widget-map.yaml`.
2. Map each page widget; flag unmapped ones.
3. Raise a question for each unmapped widget.

## Deterministic tool
Run `widget_mapper` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
