# Tab5 design language

The panel uses a warm light canvas, off-white cards, and a restrained evergreen accent. Large state text and clearly separated controls keep the screen readable at arm’s length. Home pairs the clock and weather with quick controls for the TV lights and Living Room purifier.

![Home pane with weather, room temperature, two quick controls, and an alert](tab5-home.png)

The preview is rendered by LVGL with sample readings.

## Colour

| Role | Colour | Use |
| --- | --- | --- |
| Canvas | `#F1EFE6` | Pane background |
| Surface | `#FFFEFA` | Device readings and secondary controls |
| Ink | `#1C2B25` | Titles, values, and action labels |
| Secondary ink | `#4D6157` | Captions and inactive status |
| Divider | `#D2D9CC` | Card outlines and grouped rows |
| Sage | `#E3ECE0` | Home control card and positive status background |
| Evergreen | `#22523D` | Primary action, online status text, and active pane marker |

Pair status colour with a word or number. Inactive controls use a muted fill and retain their labels.

## Layout and typography

- Use the 1280 × 720 landscape canvas with 48 px side margins, a common header, and 24 px between cards.
- Set pane titles and the most important state at 48 px Montserrat. Use 32 px for card headings, 28 px for readings, and 24 px for captions.
- Use 24 px card corners and 16 px control corners. The pane action buttons are 70 px high. Keep actions in fixed positions as device state changes.
- Right-align readings with their units. Show an explicit waiting or unavailable state when data is missing.

## Navigation

The five position markers show where the current pane sits in the swipe sequence. Panes share the same palette and footer alignment. Each slide uses the frozen outgoing and incoming snapshots, with any live state changes rendered once the motion ends. Tap the connection indicator on Home for Tab5 status.

The colours and shared LVGL styles live in [the dashboard package](../packages/dashboard-ui.yaml). The [position indicator](../packages/pane-position.yaml) is shared by all five panes.
