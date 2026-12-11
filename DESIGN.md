# Resolve Free Suite Design System

A dark, dense desktop tool for professional video work. The language is
adapted for Qt from the **Linear** analysis in
[awesome-design-md](https://github.com/VoltAgent/awesome-design-md): a
near-black canvas, a four-step surface ladder, hairline borders, one lavender
accent, and SF Pro typography. No gradients, no drop shadows, no second accent.

## Color

| Token | Value | Use |
| --- | --- | --- |
| canvas | `#010102` | App background, console well |
| surface-1 | `#0f1011` | Sidebar, cards |
| surface-2 | `#141516` | Hover, selected nav, secondary buttons |
| surface-3 | `#18191a` | Inputs, list wells, pressed states |
| hairline | `#23252a` | All 1px borders and dividers |
| hairline-strong | `#34343a` | Hover borders, dropdown edges |
| ink | `#f7f8f8` | Headlines and primary text |
| ink-subtle | `#8a8f98` | Labels, hints, inactive nav |
| ink-tertiary | `#62666d` | Disabled text, status bar |
| accent | `#5e6ad2` | Primary CTA, focus ring, active nav indicator |
| accent-hover | `#828fff` | Hovered primary CTA |
| success | `#27a644` | Success indicators |
| danger | `#d24a4a` | Destructive actions and errors |

Lavender is scarce: primary buttons, focus rings, the active nav indicator,
and selection tints only. It is never a card or section background.

## Typography

- Family: `SF Pro Text` / `SF Pro Display` (system fallback), `SF Mono` for
  code and the console.
- Base 13px; page title 24px/600; card title 13px/600; hints 11px; console
  11px mono.
- Sentence case everywhere. No all-caps labels except the tiny brand eyebrow.

## Shape & Spacing

- 4px base unit. Card padding 20px, field padding 6x10, button padding 8x14.
- Radius: 8px for buttons, inputs, and dropdowns; 12px for cards and the
  console; 6px for nav rows; pill only for status badges.
- Depth comes from the surface ladder and hairlines, never shadows.

## Components

- **Sidebar**: surface-1, hairline right border. Active row is surface-2 with
  a 2px lavender left indicator, ink text. Inactive rows are ink-subtle.
- **Cards**: surface-1, hairline, 12px radius, 20px interior padding, one
  card per concern with a 13px/600 title.
- **Inputs**: surface-3, hairline, 8px radius. Focus swaps the border to
  lavender. Disabled fields drop to ink-tertiary on a darker well.
- **Buttons**: primary is lavender with white text; secondary is surface-2
  with a hairline; ghost is transparent with muted text; danger is a red
  outline. All 8px radius.
- **Progress**: 6px rail on surface-3 with a lavender chunk.
- **Console**: canvas well, hairline, 12px radius, monospaced 11px in a soft
  gray (`#d0d6e0`), collapsible from its header.
- **Tabs**: transparent tabs, ink on hover, ink plus a 2px lavender underline
  when selected.

## Do

- Anchor every screen on the canvas and lift content with surface steps.
- Keep one primary action per page footer.
- Use hairlines and spacing for hierarchy before reaching for color.
- Reserve mono type for code, logs, timecodes, and file paths.

## Don't

- Don't introduce a second chromatic accent.
- Don't use shadows, glows, or gradients.
- Don't pill-round buttons or cards.
- Don't use lavender for large fills.
- Don't add decorative icons where a label is clearer.
