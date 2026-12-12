# Tabula for Home Assistant

[![Reliability Rating](https://sonarcloud.io/api/project_badges/measure?project=lnx85_tabula&metric=reliability_rating)](https://sonarcloud.io/dashboard?id=lnx85_tabula) [![Security Rating](https://sonarcloud.io/api/project_badges/measure?project=lnx85_tabula&metric=security_rating)](https://sonarcloud.io/dashboard?id=lnx85_tabula) [![Maintainability Rating](https://sonarcloud.io/api/project_badges/measure?project=lnx85_tabula&metric=sqale_rating)](https://sonarcloud.io/dashboard?id=lnx85_tabula) [![Lines of Code](https://sonarcloud.io/api/project_badges/measure?project=lnx85_tabula&metric=ncloc)](https://sonarcloud.io/dashboard?id=lnx85_tabula) [![Coverage](https://sonarcloud.io/api/project_badges/measure?project=lnx85_tabula&metric=coverage)](https://sonarcloud.io/dashboard?id=lnx85_tabula)

Please report any [issues](https://github.com/lnx85/tabula/issues) and feel free to raise [pull requests](https://github.com/lnx85/tabula/pulls).

[![BuyMeCoffee](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/lnx85)

Tabula lets you define your own data structures in Home Assistant. A **dataset** is a list of **records** that share the same typed fields, such as the feeding times of a pet feeder (start time, quantity, enabled) or the zones of an irrigation plan. Each record becomes an entity, the whole dataset is available as a list, triggers fire on the values of the fields and a dashboard card adds, edits, deletes and reorders the records.

## Installation

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge)](https://github.com/hacs/integration)

You need Home Assistant 2026.10 or later.

### Marketplace or HACS

Home Assistant 2026.11 and later include the Marketplace, which replaces HACS. The button opens the right one for your version.

[![Open your Home Assistant instance and open a repository in the Marketplace or in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=lnx85&repository=tabula&category=integration)

With the Marketplace:

1. Click the button above, or go to Settings / Marketplace, select "Add from link" and enter `https://github.com/lnx85/tabula`. Home Assistant asks you to connect a GitHub account.
2. Select "Install": the setup starts without a restart.

With HACS, on Home Assistant 2026.10:

1. Click the button above, or add `https://github.com/lnx85/tabula` to HACS as a custom repository of type "Integration".
2. Download the integration.
3. Restart Home Assistant.

### Manual

Copy the `custom_components/tabula` folder into the `custom_components` folder of your Home Assistant configuration, then restart.

## Configuration

[![Add Integration to your Home Assistant instance.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tabula)

Go to Settings / Devices & services, press "Add integration" and choose "Tabula". Enter the name of the dataset, then add its fields one by one and choose "Create the dataset". Repeat these steps for each dataset.

### Fields

Each field has:

| Setting | Meaning |
|---|---|
| Key | Name used in templates and automations, such as `start`: lowercase letters, digits and underscores, starting with a letter. It cannot be changed later |
| Label | Name shown in forms and in the card |
| Type | `time`, `number`, `bool`, `text`, `select` or `date` |
| Required | Every record must have a value |
| Primary field | Its value is the state of the record entity (see [Entities](#entities)). At most one, and it must be required |
| Enables the record | Only for a `bool` field, at most one: when false, the record is disabled |
| Separate entity | Also creates an entity for this field in every record |

Then, depending on the type:

| Type | Settings |
|---|---|
| `number` | Minimum, maximum, step, unit of measurement, display mode (box or slider), default |
| `select` | Options, default |
| `text` | Minimum and maximum length (up to 255), pattern (regular expression), default |
| `time`, `date`, `bool` | Default |

### Records

Open the dataset in Settings / Devices & services and press "Add record": enter a name and the values of the fields. Each record has an "Edit record" entry in its menu. You can also add and edit records from the [dashboard card](#dashboard-card) or with the [actions](#actions).

### Options

Press "Configure" on the dataset to:

- add, change and remove fields. The key and the type of a field cannot be changed: remove the field and add it again. When you add a required field without a default, you are asked the value to give to the existing records. When you make the rules of a field stricter, the values that no longer fit are adjusted and a repair tells you how many records changed;
- change the settings:

| Setting | Meaning | Default |
|---|---|---|
| Keep the values out of the history | The record entities do not save their `values` and `position` attributes in the history | off |
| Only administrators can edit from the card | Other users can only see the records | off |

The dataset reloads when you save.

## Entities

Each record is a device with one entity. The platform of the entity depends on the type of the primary field, and its state is the value of that field, so you can change it from the dashboard and use it in the usual triggers and conditions:

| Primary field | Record entity | State |
|---|---|---|
| `bool` | switch | `on` or `off` |
| `time` | time | `08:00:00` |
| `number` | number | the number |
| `select` | select | the option |
| `text` | text | the text |
| `date` | date | the date |
| none | sensor | the name of the record |

The entity ID is `<platform>.<dataset>_<record>`, such as `time.feeder_breakfast`. Its attributes hold the whole record:

```yaml
dataset: Feeder
dataset_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
record_id: 01JYYYYYYYYYYYYYYYYYYYYYYY
position: 0
enabled: true
values:
  start: "08:00:00"
  quantity: 30
  enabled: true
```

In templates: `{{ state_attr('time.feeder_breakfast', 'values').quantity }}`.

- Fields marked as "Separate entity" get their own entity in every record, such as `number.feeder_breakfast_quantity`, with history and native controls.
- Every dataset also has a sensor such as `sensor.feeder_items`: its state is the number of records, its `items` attribute lists them in their order (each with `record_id`, `name`, `enabled`, `position` and `values`) and `enabled_count` counts the enabled ones. The `items` attribute is not saved in the history.
- If you change the primary field, the record entities move to another platform and their entity IDs change, such as from `time.feeder_breakfast` to `number.feeder_breakfast`. The options ask you to confirm, and then a repair lists the automations and scripts that use the old IDs.

## Actions

| Action | What it does |
|---|---|
| `tabula.get_items` | Returns the records of a dataset (`config_entry_id`), in their order. With `only_enabled` it leaves out the disabled records; with `record_ids` it returns only those |
| `tabula.set_values` | Changes some `values` of a record (`record_id`) |
| `tabula.add_record` | Adds a record with a `name` and its `values`, and returns its `record_id` |
| `tabula.remove_record` | Removes a record |
| `tabula.reorder_records` | Sets the `order` of the records: a list with the IDs of all of them |

Values that do not fit their field are rejected, with the reason for each field.

```yaml
action: tabula.get_items
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  only_enabled: true
response_variable: feeder
```

```yaml
action: tabula.set_values
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  record_id: 01JYYYYYYYYYYYYYYYYYYYYYYY
  values:
    quantity: 40
```

## Triggers

Tabula adds three triggers, which you can choose in the automation editor:

| Trigger | When it fires | Options |
|---|---|---|
| `tabula.time_reached` | When the time in a `time` field of any record is reached | `dataset`, `field`, `records` (names or IDs, empty for all), `offset` (negative to fire earlier), `respect_enabled` (default true: disabled records do not fire) |
| `tabula.value_changed` | When the value of a field changes on a record | `dataset`, `field`, `records`, `from`, `to` |
| `tabula.record_enabled_changed` | When a record is enabled or disabled | `dataset`, `records`, `to` (true or false) |

Their variables are `trigger.dataset`, `trigger.dataset_name`, `trigger.record_id`, `trigger.record_name`, `trigger.field`, `trigger.values` (all the values of the record), `trigger.entity_id` (the record entity), `trigger.from` and `trigger.to`.

```yaml
triggers:
  - trigger: tabula.time_reached
    options:
      dataset: 01JXXXXXXXXXXXXXXXXXXXXXXX
      field: start
actions:
  - action: script.feed
    data:
      grams: "{{ trigger.values.quantity }}"
```

Times follow the time zone of Home Assistant. On the day the clocks go forward, a time that does not exist fires when the clocks jump; on the day they go back, a repeated time fires only once.

## Dashboard card

The "Tabula" card is loaded together with the integration, so there is nothing else to install. It shows the records of a dataset; with the "Add" button you enter a new record in a form with the fields of the dataset. Each record can be edited (click it or the pencil), deleted, enabled or disabled with its switch, and moved with drag and drop or with the arrows. The card updates by itself when the records change elsewhere.

You can set it up in the visual editor or in YAML:

```yaml
type: custom:tabula-card
dataset: 01JXXXXXXXXXXXXXXXXXXXXXXX
title: Feeding times
add_label: Add a time
fields:
  - start
  - quantity
show_name: true
allow_edit: true
allow_delete: true
allow_reorder: true
confirm_delete: true
```

| Option | Meaning | Default |
|---|---|---|
| `dataset` | ID of the dataset | required |
| `title` | Title of the card | the name of the dataset |
| `add_label` | Label of the add button | "Add" |
| `fields` | Fields shown in the list, in this order | all |
| `show_name` | Show the name of the records | `true` |
| `allow_edit` | Allow editing records | `true` |
| `allow_delete` | Allow deleting records | `true` |
| `allow_reorder` | Allow reordering records | `true` |
| `confirm_delete` | Ask before deleting a record | `true` |

## Problems and diagnostics

- The diagnostics of a dataset (in its menu, "Download diagnostics") include its fields, its settings and its records.
- The repairs in Settings / Repairs tell you when the entity IDs changed after a change of the primary field, or when values were adjusted to new field rules.

## Development

You need Python 3.14.

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
.venv/bin/isort . && .venv/bin/black .
```

To try the integration in a local Home Assistant, on port 8123:

```bash
mkdir -p config
ln -s ../custom_components config/custom_components
.venv/bin/python -m homeassistant -c config
```

Work on the `dev` branch, or on a branch created from it, and open a pull request. The `main` branch accepts changes only through pull requests that pass all the checks.

## Thanks

My heartfelt thanks to:

- All the users who have given useful feedback and contributed code!

## License

Released under the [MIT license](LICENSE.md).
