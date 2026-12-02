# MakerWorld Stats for Home Assistant

Track your **MakerWorld** gift card progress, redeemable cash value, 7-day points velocity, and individual 3D model statistics directly in **Home Assistant**.

Designed to complement [`ha-bambulab`](https://github.com/greghesp/ha-bambulab) without duplicating its raw profile sensors—all reward math, regional currency controls, and per-model tracking are built natively into this integration with no `template.yaml` or manual helpers required. *(If you prefer a `template.yaml`-only setup using `ha-bambulab`'s existing sensors without installing another integration, see [ha-makerlab](https://github.com/peggleg/ha-makerlab)).*

---

## Features

### Gift Card & Rewards Tracking
* **Available Gift Cards** (`sensor.*_available_gift_cards`) — Ready-to-redeem vouchers based on your configured point threshold.
* **Redeemable Cash Value** (`sensor.*_redeemable_cash_value`) — Total spendable voucher value formatted in your chosen currency (e.g. `£70`, `$40`, `€40`).
* **Points to Next Gift Card** (`sensor.*_points_to_next_gift_card`) — Remaining points needed for your next voucher.
* **Gift Card Progress** (`sensor.*_gift_card_progress`) — Percentage progress (`0.0%`–`100.0%`) toward the next voucher.
* **Points Velocity** (`sensor.*_points_velocity`) — Rolling 7-day earning rate (`pts/d`), persisted across Home Assistant restarts.
* **Days to Next Gift Card** (`sensor.*_days_to_next_gift_card`) — Estimated days remaining until your next voucher (`Waiting for points...` until velocity > 0).

### Built-In Dashboard Controls
* **Currency Selector** (`select.*_currency`) — Supports all 10 MakerWorld store regions (`£ - UK`, `$ - USA`, `€ - EU`, `CA$ - CA`, `AU$ - AU`, `₩ - KR`, `¥ - JP`, `MX$ - MX`, `¥ - CN`, `$ - ASIA`).
* **Voucher Value** (`number.*_gift_card_value`) — Currency face value of each voucher (e.g. `35`, `40`).
* **Points Required** (`number.*_gift_card_points`) — Points needed per voucher (e.g. `535` for UK £35, `490` for US $40, `524` for EU €40).
* **Refresh Stats** (`button.*_refresh_stats`) — Manual refresh button for immediate polling.

### Per-Model Monitoring
* **Monitor All or Pick Individually** — Toggle **Monitor all uploaded models automatically**, or uncheck it to pick specific models from a checklist of your uploaded designs.
* **Paste IDs or URLs** — Also accepts comma-separated model IDs (`3707428`) or full MakerWorld URLs (`https://makerworld.com/en/models/3707428-...`).
* **Rich Model Attributes** — Each model creates a sensor (with `downloads` as its state and its thumbnail as `entity_picture`) plus attributes for `title`, `design_id`, `rank`, `downloads`, `profile_downloads`, `prints`, `profile_prints`, `likes`, `boosts`, `points`, `collects`, `views`, and `url`.
* **Activity Events** — Fires Home Assistant bus events whenever any monitored model increases in stats:
  * `makerworld_model_downloaded`
  * `makerworld_model_liked`
  * `makerworld_model_boosted`
  * `makerworld_model_printed`

---

## Installation

### Option 1: HACS (Custom Repository)
1. Open **HACS** in Home Assistant → **Integrations**.
2. Click the three-dot menu in the top right → **Custom repositories**.
3. Add `https://github.com/peggleg/ha-makerworld-stats` with category **Integration**.
4. Click **Download**, then restart Home Assistant.

### Option 2: Manual
1. Copy `custom_components/makerworld` into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.

---

## Getting Your MakerWorld Token

1. Open [makerworld.com](https://makerworld.com) in Chrome or Edge and log in.
2. Press **F12** to open Developer Tools and go to the **Application** tab.
3. Expand **Cookies** in the left sidebar → click `https://makerworld.com`.
4. Copy the **Value** of the cookie named **`token`** (a long string starting with `eyJ...`).

*(Treat this token like a password and do not share it publicly).*

---

## Setup & Configuration

1. Go to **Settings** → **Devices & Services** → **Add Integration** and search for **MakerWorld Stats**.
2. Enter your **Bearer Token** and optionally your **MakerWorld Handle** (e.g. `maker123`), whether to **Monitor all uploaded models automatically**, and any **Model IDs or URLs**.
3. Gift card **Points Required**, **Voucher Value**, and **Currency** can be configured directly from your dashboard (or device page) using the built-in controls.
4. To change model selection or polling frequency later, click **Configure** on the integration entry to adjust:
   * MakerWorld Handle
   * Monitor all uploaded models toggle (uncheck to open the individual model checklist)
   * Extra Model IDs or URLs
   * Update interval (`5`–`1440` minutes, default `30`)

---

## Dashboard Examples

*(Note: Replace the `makerworld_your_handle_makerworld_*` entity IDs below with your actual entity IDs from **Developer Tools → States**, which vary based on your Home Assistant Area and handle).*

### Rewards & Velocity Card
Requires [Mushroom](https://github.com/piitaya/lovelace-mushroom) from HACS (or use standard `entities` / `gauge` cards).

```yaml
type: vertical-stack
cards:
  - type: custom:mushroom-title-card
    title: MakerWorld Rewards
    subtitle: Bambu Lab Creator Tracker
  - type: horizontal-stack
    cards:
      - type: gauge
        entity: sensor.makerworld_your_handle_makerworld_gift_card_progress
        name: Next Card Progress
        min: 0
        max: 100
        needle: true
        severity:
          red: 0
          yellow: 50
          green: 80
      - type: vertical-stack
        cards:
          - type: custom:mushroom-entity-card
            entity: sensor.makerworld_your_handle_makerworld_redeemable_cash_value
            name: Ready to Spend
            icon: mdi:cash-check
            icon_color: green
          - type: custom:mushroom-entity-card
            entity: sensor.makerworld_your_handle_makerworld_points_to_next_gift_card
            name: Points Needed
            icon: mdi:target
            icon_color: amber
  - type: entities
    title: Creator Analytics
    entities:
      - entity: sensor.makerworld_your_handle_makerworld_points_velocity
        name: 7-Day Velocity
      - entity: sensor.makerworld_your_handle_makerworld_days_to_next_gift_card
        name: Est. Days Remaining
      - entity: button.makerworld_your_handle_makerworld_refresh_stats
        name: Refresh Now
  - type: entities
    title: Reward Settings
    entities:
      - entity: select.makerworld_your_handle_makerworld_currency
        name: Currency
      - entity: number.makerworld_your_handle_makerworld_gift_card_value
        name: Voucher Value
      - entity: number.makerworld_your_handle_makerworld_gift_card_points
        name: Points Required per Voucher
```

### Single Model Card with Thumbnail
```yaml
type: custom:mushroom-template-card
entity: sensor.makerworld_your_handle_your_model_name
primary: "{{ state_attr(entity, 'title') }}"
secondary: >
  ⬇️ {{ state_attr(entity, 'downloads') }} |
  🖨️ {{ state_attr(entity, 'prints') }} |
  👍 {{ state_attr(entity, 'likes') }} |
  🚀 {{ state_attr(entity, 'boosts') }}
picture: "{{ state_attr(entity, 'entity_picture') }}"
tap_action:
  action: url
  url_path: "{{ state_attr(entity, 'url') }}"
```

### Auto-Sorted List of All Monitored Models
Requires [Auto-Entities](https://github.com/thomasloven/lovelace-auto-entities) and [Mushroom](https://github.com/piitaya/lovelace-mushroom) from HACS:

```yaml
type: custom:auto-entities
card:
  type: grid
  columns: 1
  square: false
card_param: cards
filter:
  include:
    - attributes:
        design_id: "*"
      options:
        type: custom:mushroom-template-card
        entity: this.entity_id
        primary: "{{ state_attr(entity, 'title') }}"
        secondary: >
          ⬇️ {{ state_attr(entity, 'downloads') }} |
          🖨️ {{ state_attr(entity, 'prints') }} |
          👍 {{ state_attr(entity, 'likes') }} |
          🚀 {{ state_attr(entity, 'boosts') }}
        picture: "{{ state_attr(entity, 'entity_picture') }}"
        tap_action:
          action: url
          url_path: "{{ state_attr(entity, 'url') }}"
sort:
  method: state
  numeric: true
  reverse: true
```

---

## Automations

### Notify on Any Model Download, Like, Boost, or Print
```yaml
alias: "MakerWorld: Model Activity"
description: "Notify when any monitored model gets a download, like, boost, or print"
mode: queued
triggers:
  - trigger: event
    event_type: makerworld_model_downloaded
    id: downloaded
  - trigger: event
    event_type: makerworld_model_liked
    id: liked
  - trigger: event
    event_type: makerworld_model_boosted
    id: boosted
  - trigger: event
    event_type: makerworld_model_printed
    id: printed
actions:
  - action: notify.mobile_app_your_device
    data:
      title: >
        {% set icons = {'downloaded': '⬇️', 'liked': '👍', 'boosted': '🚀', 'printed': '🖨️'} %}
        {{ icons.get(trigger.id, '🔔') }} MakerWorld Model {{ trigger.id | title }}!
      message: >
        {% set d = trigger.event.data %}
        {{ d.title }} (+{{ d.added }} {{ trigger.id }}). Total: {{ d.total }}.
      data:
        url: "{{ trigger.event.data.url }}"
        clickAction: "{{ trigger.event.data.url }}"
```

### Notify When a Gift Card Threshold Is Reached
```yaml
alias: "MakerWorld: Gift Card Ready"
triggers:
  - trigger: numeric_state
    entity_id: sensor.makerworld_your_handle_makerworld_available_gift_cards
    above: 0
actions:
  - action: notify.mobile_app_your_device
    data:
      title: "MakerWorld Gift Card Ready"
      message: >
        You have {{ states('sensor.makerworld_your_handle_makerworld_available_gift_cards') }}
        gift card(s) ready to redeem ({{ states('sensor.makerworld_your_handle_makerworld_redeemable_cash_value') }}).
```

---

## Disclaimer

This is an unofficial community integration and is not affiliated with Bambu Lab or MakerWorld. It relies on undocumented MakerWorld / Bambu Lab cloud endpoints that may change without notice.
