const DOMAIN = 'tabula';
const CARD = 'tabula-card';
const EDITOR = 'tabula-card-editor';
const NAME_KEY = '__name';
const DEFAULTS = {show_name: true, allow_edit: true, allow_delete: true, allow_reorder: true, confirm_delete: true};

const TEXTS = {
  en: {
    add: 'Add',
    edit: 'Edit',
    delete: 'Delete',
    save: 'Save',
    cancel: 'Cancel',
    up: 'Move up',
    down: 'Move down',
    drag: 'Drag to reorder',
    name: 'Name',
    new_record: 'New record',
    edit_record: 'Edit record',
    delete_record: 'Delete record',
    confirm_text: 'Delete "{name}"? This cannot be undone.',
    empty: 'No records',
    missing: 'Choose a dataset in the card options',
    not_found: 'Dataset not found',
    unavailable: 'Dataset not available',
    error: 'Something went wrong',
    yes: 'Yes',
    no: 'No',
    enabled: 'Enabled',
    dataset: 'Dataset',
    title: 'Title',
    add_label: 'Label of the add button',
    fields: 'Fields to show (none selected = all)',
    show_name: 'Show the name',
    allow_edit: 'Allow editing',
    allow_delete: 'Allow deleting',
    allow_reorder: 'Allow reordering',
    confirm_delete: 'Ask before deleting',
    description: 'Add, edit, delete and reorder the records of a Tabula dataset',
    required: 'This value is required.',
    invalid_number: 'Enter a number.',
    below_min: 'The value is below the minimum.',
    above_max: 'The value is above the maximum.',
    invalid_bool: 'Enter true or false.',
    invalid_time: 'Enter a time.',
    invalid_date: 'Enter a date.',
    invalid_option: 'Choose one of the options.',
    too_short: 'The text is too short.',
    too_long: 'The text is too long.',
    pattern_mismatch: 'The text does not match the pattern.',
    unknown_field: 'The dataset has no such field.',
    invalid_order: 'The order changed meanwhile: try again.',
  },
  it: {
    add: 'Aggiungi',
    edit: 'Modifica',
    delete: 'Elimina',
    save: 'Salva',
    cancel: 'Annulla',
    up: 'Sposta su',
    down: 'Sposta giù',
    drag: 'Trascina per riordinare',
    name: 'Nome',
    new_record: 'Nuovo record',
    edit_record: 'Modifica record',
    delete_record: 'Elimina record',
    confirm_text: 'Eliminare "{name}"? Non si può annullare.',
    empty: 'Nessun record',
    missing: 'Scegli un dataset nelle opzioni della card',
    not_found: 'Dataset non trovato',
    unavailable: 'Dataset non disponibile',
    error: 'Qualcosa è andato storto',
    yes: 'Sì',
    no: 'No',
    enabled: 'Abilitato',
    dataset: 'Dataset',
    title: 'Titolo',
    add_label: 'Etichetta del pulsante di aggiunta',
    fields: 'Campi da mostrare (nessuno scelto = tutti)',
    show_name: 'Mostra il nome',
    allow_edit: 'Consenti la modifica',
    allow_delete: "Consenti l'eliminazione",
    allow_reorder: 'Consenti il riordino',
    confirm_delete: "Chiedi conferma prima dell'eliminazione",
    description: 'Aggiungi, modifica, elimina e riordina i record di un dataset di Tabula',
    required: 'Questo valore è obbligatorio.',
    invalid_number: 'Inserisci un numero.',
    below_min: 'Il valore è sotto il minimo.',
    above_max: 'Il valore è sopra il massimo.',
    invalid_bool: 'Inserisci vero o falso.',
    invalid_time: 'Inserisci un orario.',
    invalid_date: 'Inserisci una data.',
    invalid_option: 'Scegli una delle opzioni.',
    too_short: 'Il testo è troppo corto.',
    too_long: 'Il testo è troppo lungo.',
    pattern_mismatch: 'Il testo non rispetta il pattern.',
    unknown_field: 'Il dataset non ha questo campo.',
    invalid_order: "L'ordine è cambiato nel frattempo: riprova.",
  },
};

const STYLE = `
  ha-card {
    overflow: hidden;
  }
  .header {
    justify-content: space-between;
    padding: 16px 16px 8px;
    align-items: center;
    display: flex;
    gap: 8px;
  }
  .title {
    font-size: var(--ha-font-size-xl, 20px);
    color: var(--primary-text-color);
    line-height: 1.2;
  }
  .add {
    background: var(--primary-color);
    color: var(--text-primary-color);
    border-radius: 18px;
    padding: 8px 16px;
    cursor: pointer;
    font: inherit;
    border: none;
  }
  .list {
    list-style: none;
    padding: 0 0 8px;
    margin: 0;
  }
  .row {
    border-top: 1px solid var(--divider-color);
    padding: 8px 8px 8px 4px;
    align-items: center;
    display: flex;
    gap: 4px;
  }
  .row.disabled .main {
    opacity: 0.5;
  }
  .row.dragging {
    background: var(--secondary-background-color);
  }
  .row.over {
    box-shadow: inset 0 2px 0 var(--primary-color);
  }
  .main {
    cursor: default;
    min-width: 0;
    flex: 1;
  }
  .main.editable {
    cursor: pointer;
  }
  .name {
    color: var(--primary-text-color);
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 500;
    overflow: hidden;
  }
  .values {
    font-size: var(--ha-font-size-s, 12px);
    color: var(--secondary-text-color);
    column-gap: 12px;
    flex-wrap: wrap;
    display: flex;
  }
  .label {
    opacity: 0.8;
  }
  .handle {
    color: var(--secondary-text-color);
    touch-action: none;
    padding: 4px;
    cursor: grab;
  }
  .icon {
    color: var(--secondary-text-color);
    border-radius: 50%;
    background: none;
    cursor: pointer;
    padding: 6px;
    border: none;
  }
  .icon:disabled {
    cursor: default;
    opacity: 0.3;
  }
  .message {
    color: var(--secondary-text-color);
    padding: 8px 16px 16px;
  }
  .message.error {
    color: var(--error-color);
  }
  dialog {
    background: var(--ha-card-background, var(--card-background-color, white));
    border-radius: var(--ha-card-border-radius, 12px);
    width: min(560px, calc(100vw - 32px));
    color: var(--primary-text-color);
    box-sizing: border-box;
    padding: 24px;
    border: none;
  }
  dialog::backdrop {
    background: rgba(0, 0, 0, 0.4);
  }
  dialog h2 {
    font-size: var(--ha-font-size-xl, 20px);
    font-weight: 400;
    margin: 0 0 16px;
  }
  .dialog-error {
    color: var(--error-color);
    margin-top: 8px;
  }
  .actions {
    justify-content: flex-end;
    margin-top: 24px;
    display: flex;
    gap: 8px;
  }
  .actions button {
    color: var(--primary-color);
    border-radius: 18px;
    padding: 8px 16px;
    background: none;
    cursor: pointer;
    font: inherit;
    border: none;
  }
  .actions button.primary {
    background: var(--primary-color);
    color: var(--text-primary-color);
  }
  .actions button.danger {
    color: var(--text-primary-color);
    background: var(--error-color);
  }
`;

// Return the language of the user
function language(hass) {
  return (hass?.locale?.language || hass?.language || navigator.language || 'en').split('-')[0];
}

// Return a text in the user's language
function translate(hass, key, values = {}) {
  const text = (TEXTS[language(hass)] || TEXTS.en)[key] || TEXTS.en[key] || key;
  return text.replace(/\{(\w+)\}/g, (match, name) => values[name] ?? match);
}

// Escape text for HTML
function escape(value) {
  return String(value).replace(/[&<>"']/g, (char) => `&#${char.codePointAt(0)};`);
}

// Load ha-form and its selectors, which Home Assistant loads on demand
async function loadForm() {
  if (customElements.get('ha-form')) {
    return;
  }
  const helpers = await window.loadCardHelpers?.();
  const card = await helpers?.createCardElement({type: 'entities', entities: []});
  await card?.constructor?.getConfigElement?.();
}

// Return the ha-form selector of a field
function selectorOf(field) {
  if (field.type === 'time') {
    return {time: {}};
  }
  if (field.type === 'date') {
    return {date: {}};
  }
  if (field.type === 'bool') {
    return {boolean: {}};
  }
  if (field.type === 'select') {
    return {select: {mode: 'dropdown', options: field.select?.options || []}};
  }
  if (field.type === 'number') {
    const number = field.number || {};
    const slider = number.mode === 'slider' && number.min != null && number.max != null;
    const config = {mode: slider ? 'slider' : 'box', step: number.step || 'any'};
    if (number.min != null) {
      config.min = number.min;
    }
    if (number.max != null) {
      config.max = number.max;
    }
    if (number.unit) {
      config.unit_of_measurement = number.unit;
    }
    return {number: config};
  }
  return {text: {}};
}

// Return the ha-form schema of a record
function formSchema(fields) {
  return [
    {name: NAME_KEY, required: true, selector: {text: {}}},
    ...fields.map((field) => ({name: field.key, required: field.required && field.type !== 'bool', selector: selectorOf(field)})),
  ];
}

// Return a value as text for the list
function formatValue(hass, field, value) {
  if (value === null || value === undefined || value === '') {
    return '—';
  }
  if (field.type === 'bool') {
    return translate(hass, value ? 'yes' : 'no');
  }
  if (field.type === 'time') {
    return value.endsWith(':00') ? value.slice(0, 5) : value;
  }
  if (field.type === 'date') {
    return new Date(`${value}T00:00:00`).toLocaleDateString(hass?.locale?.language || undefined);
  }
  if (field.type === 'number' && field.number?.unit) {
    return `${value} ${field.number.unit}`;
  }
  return String(value);
}

// Return a list with an item moved to another position
function moved(list, from, to) {
  const result = [...list];
  const [item] = result.splice(from, 1);
  result.splice(to, 0, item);
  return result;
}

class TabulaCard extends HTMLElement {
  // Prepare the card structure
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this._dataset = null;
    this._status = 'loading';
  }

  // Return the options editor
  static getConfigElement() {
    return document.createElement(EDITOR);
  }

  // Return the default options
  static getStubConfig() {
    return {dataset: '', ...DEFAULTS};
  }

  // Receive the options
  setConfig(config) {
    if (config.fields !== undefined && !Array.isArray(config.fields)) {
      throw new Error('"fields" must be a list of field keys');
    }
    const changed = config.dataset !== this._config?.dataset;
    this._config = {...DEFAULTS, ...config};
    if (changed) {
      this._unsubscribe();
      this._dataset = null;
      this._status = 'loading';
      void this._subscribe();
    }
    this._render();
  }

  // Receive the Home Assistant state
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._form) {
      this._form.hass = hass;
    }
    if (first) {
      void this._subscribe();
      this._render();
    }
  }

  // Follow the dataset again when the card is shown
  connectedCallback() {
    this._connected = true;
    void this._subscribe();
  }

  // Stop following the dataset when the card is hidden
  disconnectedCallback() {
    this._connected = false;
    this._unsubscribe();
  }

  // Return the height of the card
  getCardSize() {
    return 2 + (this._dataset?.records.length || 1);
  }

  // Return the size of the card in sections
  getGridOptions() {
    return {columns: 12, min_columns: 6};
  }

  // Receive the dataset and its changes
  async _subscribe() {
    if (this._unsub || this._subscribing || !this._hass || !this._config?.dataset || this._connected === false) {
      return;
    }
    this._subscribing = true;
    const dataset = this._config.dataset;
    try {
      const unsub = await this._hass.connection.subscribeMessage((message) => this._received(message), {
        type: `${DOMAIN}/subscribe_records`,
        entry_id: dataset,
      });
      if (dataset !== this._config.dataset || this._connected === false) {
        unsub();
      } else {
        this._unsub = unsub;
      }
    } catch (err) {
      this._status = err?.code === 'not_found' ? 'not_found' : 'error';
      this._render();
    }
    this._subscribing = false;
  }

  // Stop receiving the changes
  _unsubscribe() {
    if (this._unsub) {
      this._unsub();
      this._unsub = null;
    }
  }

  // Keep the dataset sent by Home Assistant
  _received(message) {
    if (message.dataset) {
      this._dataset = message.dataset;
      this._status = 'ready';
    } else if (message.type === 'unavailable') {
      this._status = 'unavailable';
    }
    this._render();
  }

  // Return the fields to show in the list
  _shownFields() {
    const fields = this._dataset?.fields || [];
    const chosen = this._config.fields?.length ? fields.filter((field) => this._config.fields.includes(field.key)) : fields;
    const toggle = this._enableField();
    return chosen.filter((field) => field !== toggle);
  }

  // Return the field that enables the records, when the card shows it as a switch
  _enableField() {
    return this._canEdit() ? this._dataset?.fields.find((field) => field.is_enable_field) : undefined;
  }

  // Tell whether the user may change the records
  _canEdit() {
    return Boolean(this._dataset?.can_edit);
  }

  // Draw the card
  _render() {
    if (!this._config || !this._hass) {
      return;
    }
    if (!this._card) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div class="header"><div class="title"></div><button class="add"></button></div><div class="content"></div></ha-card><dialog></dialog>`;
      this._card = this.shadowRoot.querySelector('ha-card');
      this._dialog = this.shadowRoot.querySelector('dialog');
      this.shadowRoot.querySelector('.add').addEventListener('click', () => void this._openForm(null));
      this._dialog.addEventListener('close', () => {
        this._form = null;
      });
    }
    const title = this._config.title ?? this._dataset?.name ?? '';
    this.shadowRoot.querySelector('.title').textContent = title;
    const add = this.shadowRoot.querySelector('.add');
    add.textContent = this._config.add_label || translate(this._hass, 'add');
    add.hidden = !(this._status === 'ready' && this._canEdit());
    this.shadowRoot.querySelector('.content').innerHTML = this._contentHtml();
    this._bindRows();
  }

  // Return the HTML of the list or of the message in its place
  _contentHtml() {
    if (!this._config.dataset) {
      return `<div class="message">${escape(translate(this._hass, 'missing'))}</div>`;
    }
    if (['not_found', 'error', 'unavailable'].includes(this._status)) {
      return `<div class="message error">${escape(translate(this._hass, this._status))}</div>`;
    }
    if (!this._dataset) {
      return '';
    }
    if (!this._dataset.records.length) {
      return `<div class="message">${escape(translate(this._hass, 'empty'))}</div>`;
    }
    return `<ul class="list">${this._dataset.records.map((record, index) => this._rowHtml(record, index)).join('')}</ul>`;
  }

  // Return the HTML of a record
  _rowHtml(record, index) {
    const reorder = this._canEdit() && this._config.allow_reorder;
    const handle = reorder ? [`<span class="handle" title="${escape(translate(this._hass, 'drag'))}"><ha-icon icon="mdi:drag"></ha-icon></span>`] : [];
    const parts = [...handle, this._mainHtml(record), this._toggleHtml(record), ...this._buttonsHtml(index, reorder)];
    const disabled = record.enabled ? '' : ' disabled';
    return `<li class="row${disabled}" data-id="${escape(record.record_id)}"${reorder ? ' draggable="true"' : ''}>${parts.join('')}</li>`;
  }

  // Return the HTML of the name and the values of a record
  _mainHtml(record) {
    const values = this._shownFields()
      .map((field) => `<span><span class="label">${escape(field.label)}:</span> ${escape(formatValue(this._hass, field, record.values[field.key]))}</span>`)
      .join('');
    const editable = this._canEdit() && this._config.allow_edit ? ' editable' : '';
    const name = this._config.show_name ? `<div class="name">${escape(record.name)}</div>` : '';
    return `<div class="main${editable}" data-action="edit">${name}<div class="values">${values}</div></div>`;
  }

  // Return the HTML of the switch that enables a record
  _toggleHtml(record) {
    const toggle = this._enableField();
    if (!toggle) {
      return '';
    }
    const checked = record.values[toggle.key] ? ' checked' : '';
    const tag = customElements.get('ha-switch') ? 'ha-switch' : 'input type="checkbox"';
    return `<${tag} data-action="toggle" title="${escape(toggle.label)}"${checked}></${tag.split(' ')[0]}>`;
  }

  // Return the HTML of the buttons of a record
  _buttonsHtml(index, reorder) {
    const edit = this._canEdit();
    const last = this._dataset.records.length - 1;
    const buttons = [];
    if (reorder) {
      buttons.push(this._iconHtml('up', 'mdi:arrow-up', index === 0), this._iconHtml('down', 'mdi:arrow-down', index === last));
    }
    if (edit && this._config.allow_edit) {
      buttons.push(this._iconHtml('edit', 'mdi:pencil'));
    }
    if (edit && this._config.allow_delete) {
      buttons.push(this._iconHtml('delete', 'mdi:delete'));
    }
    return buttons;
  }

  // Return the HTML of an icon button
  _iconHtml(action, icon, disabled = false) {
    const label = escape(translate(this._hass, action));
    return `<button class="icon" data-action="${action}" title="${label}" aria-label="${label}"${disabled ? ' disabled' : ''}><ha-icon icon="${icon}"></ha-icon></button>`;
  }

  // Attach the actions of the rows
  _bindRows() {
    this.shadowRoot.querySelectorAll('.row').forEach((row) => {
      const id = row.dataset.id;
      row.querySelectorAll('[data-action]').forEach((element) => {
        const action = element.dataset.action;
        const type = action === 'toggle' ? 'change' : 'click';
        element.addEventListener(type, (event) => this._act(action, id, event));
      });
      if (row.draggable) {
        this._bindDrag(row, id);
      }
    });
  }

  // Run the action of a row button
  _act(action, id, event) {
    const record = this._dataset.records.find((item) => item.record_id === id);
    if (!record) {
      return;
    }
    if (action === 'edit' && this._canEdit() && this._config.allow_edit) {
      void this._openForm(record);
    } else if (action === 'delete') {
      this._delete(record);
    } else if (action === 'toggle') {
      const key = this._enableField().key;
      void this._call({type: `${DOMAIN}/update_record`, record_id: id, values: {[key]: event.target.checked}});
    } else if (action === 'up' || action === 'down') {
      const index = record.position;
      this._reorder(index, action === 'up' ? index - 1 : index + 1);
    }
  }

  // Attach drag and drop to a row
  _bindDrag(row, id) {
    row.addEventListener('dragstart', (event) => {
      this._dragged = id;
      row.classList.add('dragging');
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', id);
    });
    row.addEventListener('dragend', () => {
      this._dragged = null;
      row.classList.remove('dragging');
    });
    row.addEventListener('dragover', (event) => {
      if (this._dragged && this._dragged !== id) {
        event.preventDefault();
        row.classList.add('over');
      }
    });
    row.addEventListener('dragleave', () => row.classList.remove('over'));
    row.addEventListener('drop', (event) => {
      event.preventDefault();
      row.classList.remove('over');
      const ids = this._dataset.records.map((item) => item.record_id);
      const from = ids.indexOf(this._dragged);
      const to = ids.indexOf(id);
      if (from >= 0 && to >= 0 && from !== to) {
        this._reorder(from, to);
      }
    });
  }

  // Move a record and save the new order
  _reorder(from, to) {
    const records = this._dataset.records;
    if (to < 0 || to >= records.length) {
      return;
    }
    const order = moved(records, from, to);
    this._dataset = {...this._dataset, records: order.map((record, position) => ({...record, position}))};
    this._render();
    void this._call({type: `${DOMAIN}/reorder_records`, order: order.map((record) => record.record_id)});
  }

  // Send a change to Home Assistant and return its result
  async _call(message) {
    try {
      const result = await this._hass.callWS({entry_id: this._config.dataset, ...message});
      const errors = result?.errors || {};
      if (Object.keys(errors).length && !this._form) {
        this._toast(Object.values(errors).map((code) => translate(this._hass, code)).join(' '));
      }
      return result;
    } catch (err) {
      this._toast(err?.message || translate(this._hass, 'error'));
      return null;
    }
  }

  // Show a short message at the bottom of the screen
  _toast(message) {
    this.dispatchEvent(new CustomEvent('hass-notification', {bubbles: true, composed: true, detail: {message}}));
  }

  // Delete a record, after asking when the options say so
  _delete(record) {
    if (!this._config.confirm_delete) {
      void this._call({type: `${DOMAIN}/delete_record`, record_id: record.record_id});
      return;
    }
    this._showDialog(translate(this._hass, 'delete_record'), null, [
      {label: translate(this._hass, 'cancel'), action: () => this._dialog.close()},
      {
        label: translate(this._hass, 'delete'),
        style: 'danger',
        action: () => {
          this._dialog.close();
          void this._call({type: `${DOMAIN}/delete_record`, record_id: record.record_id});
        },
      },
    ], translate(this._hass, 'confirm_text', {name: record.name}));
  }

  // Fill the dialog and open it
  _showDialog(title, body, buttons, text = '') {
    this._dialog.innerHTML = `<h2>${escape(title)}</h2><div class="body">${escape(text)}</div><div class="dialog-error"></div><div class="actions"></div>`;
    if (body) {
      this._dialog.querySelector('.body').append(body);
    }
    const actions = this._dialog.querySelector('.actions');
    buttons.forEach((button) => {
      const element = document.createElement('button');
      element.type = 'button';
      element.textContent = button.label;
      element.className = button.style || '';
      element.addEventListener('click', button.action);
      actions.append(element);
    });
    if (!this._dialog.open) {
      this._dialog.showModal();
    }
  }

  // Open the form of a new or existing record
  async _openForm(record) {
    await loadForm();
    const fields = this._dataset.fields;
    const form = document.createElement('ha-form');
    const labels = Object.fromEntries(fields.map((field) => [field.key, field.label]));
    form.hass = this._hass;
    form.schema = formSchema(fields);
    form.data = record ? {[NAME_KEY]: record.name, ...record.values} : this._defaults(fields);
    form.error = {};
    form.computeLabel = (item) => (item.name === NAME_KEY ? translate(this._hass, 'name') : labels[item.name] || item.name);
    form.computeError = (error) => translate(this._hass, error);
    form.addEventListener('value-changed', (event) => {
      form.data = event.detail.value;
    });
    this._form = form;
    const title = translate(this._hass, record ? 'edit_record' : 'new_record');
    this._showDialog(title, form, [
      {label: translate(this._hass, 'cancel'), action: () => this._dialog.close()},
      {label: translate(this._hass, 'save'), style: 'primary', action: () => this._save(record, form)},
    ]);
  }

  // Return the values of a new record
  _defaults(fields) {
    const data = {};
    fields.forEach((field) => {
      if (field.default !== null && field.default !== undefined) {
        data[field.key] = field.default;
      } else if (field.type === 'bool') {
        data[field.key] = false;
      }
    });
    return data;
  }

  // Save the form, showing the errors under its fields
  async _save(record, form) {
    const data = form.data || {};
    const values = {};
    this._dataset.fields.forEach((field) => {
      const value = data[field.key];
      values[field.key] = value === undefined || value === '' ? null : value;
    });
    const message = record
      ? {type: `${DOMAIN}/update_record`, record_id: record.record_id, name: data[NAME_KEY] || '', values}
      : {type: `${DOMAIN}/add_record`, name: data[NAME_KEY] || '', values};
    const result = await this._call(message);
    if (!result) {
      return;
    }
    const errors = result.errors || {};
    if (Object.keys(errors).length) {
      form.error = Object.fromEntries(Object.entries(errors).map(([key, code]) => [key === 'name' ? NAME_KEY : key, code]));
      return;
    }
    this._dialog.close();
  }
}

class TabulaCardEditor extends HTMLElement {
  // Receive the options
  setConfig(config) {
    this._config = config;
    void this._load();
    this._render();
  }

  // Receive the Home Assistant state
  set hass(hass) {
    this._hass = hass;
    void this._load();
    this._render();
  }

  // Read the datasets and the fields of the chosen one
  async _load() {
    if (!this._hass || !this._config) {
      return;
    }
    if (!this._datasets && !this._loadingDatasets) {
      this._loadingDatasets = true;
      this._datasets = await this._hass.callWS({type: `${DOMAIN}/list_datasets`}).catch(() => []);
      if (!this._config.dataset && this._datasets.length) {
        this._changed({...this._config, dataset: this._datasets[0].entry_id});
      }
      this._render();
    }
    const dataset = this._config.dataset;
    if (dataset && dataset !== this._fieldsOf) {
      this._fieldsOf = dataset;
      const schema = await this._hass.callWS({type: `${DOMAIN}/get_schema`, entry_id: dataset}).catch(() => ({fields: []}));
      this._fields = schema.fields;
      this._render();
    }
  }

  // Return the fields of the editor
  _schema() {
    const datasets = (this._datasets || []).map((item) => ({value: item.entry_id, label: item.name}));
    const schema = [
      {name: 'dataset', required: true, selector: {select: {mode: 'dropdown', options: datasets}}},
      {name: 'title', selector: {text: {}}},
      {name: 'add_label', selector: {text: {}}},
    ];
    if (this._fields?.length) {
      const options = this._fields.map((field) => ({value: field.key, label: field.label}));
      schema.push({name: 'fields', selector: {select: {multiple: true, options}}});
    }
    Object.keys(DEFAULTS).forEach((name) => schema.push({name, selector: {boolean: {}}}));
    return schema;
  }

  // Send the new options to the dashboard
  _changed(value) {
    const config = {...value};
    if (config.dataset !== this._config.dataset || !config.fields?.length) {
      delete config.fields;
    }
    ['title', 'add_label'].forEach((key) => {
      if (!config[key]) {
        delete config[key];
      }
    });
    this._config = config;
    this.dispatchEvent(new CustomEvent('config-changed', {bubbles: true, composed: true, detail: {config}}));
    void this._load();
    this._render();
  }

  // Draw the editor
  _render() {
    if (!this._config || !this._hass) {
      return;
    }
    if (!this._form) {
      this._form = document.createElement('ha-form');
      this._form.computeLabel = (field) => translate(this._hass, field.name);
      this._form.addEventListener('value-changed', (event) => {
        event.stopPropagation();
        this._changed(event.detail.value);
      });
      this.append(this._form);
    }
    const schema = this._schema();
    const signature = JSON.stringify(schema);
    if (signature !== this._signature) {
      this._signature = signature;
      this._form.schema = schema;
    }
    this._form.hass = this._hass;
    this._form.data = {...DEFAULTS, ...this._config};
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, TabulaCard);
  customElements.define(EDITOR, TabulaCardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: 'Tabula',
    description: translate(undefined, 'description'),
    preview: false,
    documentationURL: 'https://github.com/lnx85/tabula',
  });
}
