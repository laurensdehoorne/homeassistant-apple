/* Apple Music card: search Apple Music and play it on Sonos speakers. */

const STRINGS = {
  en: {
    search: "Search songs, albums, artists and playlists",
    assist: "Ask Assist",
    group: "Group speakers",
    volume_down: "Volume down",
    volume_up: "Volume up",
    pause: "Pause",
    next_track: "Next song",
    volume_of: "Volume of {speaker}",
    playlists: "Playlists",
    my_albums: "My albums",
    my_songs: "My songs",
    favorite_song: "Favorite song",
    no_favorite_songs:
      "There are no Apple Music songs in your Music Assistant favorites. Add them in Music Assistant.",
    no_albums:
      "There are no Apple Music albums in your Music Assistant favorites. Add them in Music Assistant.",
    no_playlists:
      "There are no Apple Music playlists in your Sonos favorites or Music Assistant favorites. Add them in the Sonos app or in Music Assistant.",
    top_songs: "Top songs",
    top_albums: "Top albums",
    songs: "Songs",
    albums: "Albums",
    artists: "Artists",
    play: "Play",
    play_top_songs: "Play top songs",
    artist_radio: "Radio",
    show_list: "Show as a list",
    show_tiles: "Show as tiles",
    shuffle: "Shuffle",
    repeat: "Repeat",
    favorite: "Add to favorites",
    unfavorite: "Remove from favorites",
    recent: "Recently played",
    no_recent: "Music Assistant has no recently played Apple Music songs or albums yet.",
    radio: "Radio",
    play_now: "Play now",
    play_next: "Play next",
    add: "Add to queue",
    replace: "Replace queue",
    more: "More",
    back: "Back",
    speaker: "Speaker",
    no_speakers: "No Sonos speakers found.",
    nothing: "Nothing found.",
    loading: "Loading…",
    nothing_playing: "Nothing playing",
    playing: "Playing on {speaker}",
    queued: "Added to the queue of {speaker}",
    started: "Started {name}",
    editor: {
      entities: "Speakers",
      entities_helper: "The Sonos speakers to choose from, all of them when empty.",
      height: "Height of the list",
      height_helper: "Any CSS height, like 640px. 520px when empty.",
      helper_groups: "Show the media player groups of Home Assistant",
      groups: "Groups",
      groups_helper: "Speakers to group with one tap.",
      radio: "Radio stations",
      radio_helper: "The stations of the Radio tab.",
      line_in: "Line-in button",
      name: "Name",
      url: "Stream URL",
      image: "Logo URL",
      icon: "Icon",
      script: "Script to run instead",
    },
  },
  nl: {
    search: "Zoek nummers, albums, artiesten en afspeellijsten",
    assist: "Vraag het Assist",
    group: "Speakers groeperen",
    volume_down: "Zachter",
    volume_up: "Luider",
    pause: "Pauzeren",
    next_track: "Volgend nummer",
    volume_of: "Volume van {speaker}",
    playlists: "Afspeellijsten",
    my_albums: "Mijn albums",
    my_songs: "Mijn nummers",
    favorite_song: "Favoriet nummer",
    no_favorite_songs:
      "Er staan geen Apple Music-nummers in je Music Assistant-favorieten. Voeg ze toe in Music Assistant.",
    no_albums:
      "Er staan geen Apple Music-albums in je Music Assistant-favorieten. Voeg ze toe in Music Assistant.",
    no_playlists:
      "Er staan geen Apple Music-afspeellijsten in je Sonos-favorieten of Music Assistant-favorieten. Voeg ze toe in de Sonos-app of in Music Assistant.",
    top_songs: "Top nummers",
    top_albums: "Top albums",
    songs: "Nummers",
    albums: "Albums",
    artists: "Artiesten",
    play: "Afspelen",
    play_top_songs: "Speel top nummers",
    artist_radio: "Radio",
    show_list: "Toon als lijst",
    show_tiles: "Toon als tegels",
    shuffle: "Willekeurig afspelen",
    repeat: "Herhalen",
    favorite: "Aan favorieten toevoegen",
    unfavorite: "Uit favorieten halen",
    recent: "Recent gespeeld",
    no_recent: "Music Assistant heeft nog geen recent gespeelde Apple Music-nummers of -albums.",
    radio: "Radio",
    play_now: "Nu afspelen",
    play_next: "Hierna afspelen",
    add: "Achteraan toevoegen",
    replace: "Wachtrij vervangen",
    more: "Meer",
    back: "Terug",
    speaker: "Speaker",
    no_speakers: "Geen Sonos-speakers gevonden.",
    nothing: "Niets gevonden.",
    loading: "Laden…",
    nothing_playing: "Er speelt niets",
    playing: "Speelt op {speaker}",
    queued: "Toegevoegd aan de wachtrij van {speaker}",
    started: "{name} gestart",
    editor: {
      entities: "Speakers",
      entities_helper: "De Sonos-speakers om uit te kiezen, allemaal als je niets kiest.",
      height: "Hoogte van de lijst",
      height_helper: "Een CSS-hoogte, zoals 640px. 520px als je niets invult.",
      helper_groups: "Toon de mediaspelergroepen van Home Assistant",
      groups: "Groepen",
      groups_helper: "Speakers om met één tik te groeperen.",
      radio: "Radiozenders",
      radio_helper: "De zenders van het tabblad Radio.",
      line_in: "Line-in-knop",
      name: "Naam",
      url: "Stream-URL",
      image: "Logo-URL",
      icon: "Icoon",
      script: "Script om in de plaats uit te voeren",
    },
  },
};

const SPEAKER_KEY = "apple-music-card:speaker";
const LAYOUT_KEY = "apple-music-card:playlist-layout";
// The catalog changes slowly, the charts once a day.
const CACHE_MS = 10 * 60 * 1000;
const SEARCH_DELAY_MS = 350;
const REPEAT_ICONS = { off: "mdi:repeat-off", all: "mdi:repeat", one: "mdi:repeat-once" };
const VOLUME_STEP = 0.005;
// How long a volume that was set counts, before the speaker reports it.
const VOLUME_PENDING_MS = 2000;
// The least time between two volumes sent to a speaker while its slider is dragged.
const VOLUME_SEND_MS = 150;
// The source Home Assistant's Sonos speakers name their line-in.
const LINE_IN = "Line-in";
// How Sonos names Apple Music in what it plays, and the song in it.
const APPLE_MUSIC_SONG = /song(?:%3a|:)(\d+).*[?&]sid=204(?:&|$)/i;
// A speaker knows the quality of a track a moment after it reports the track.
const QUALITY_RETRY_MS = [1500, 4000];

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ESCAPES[c]);

// Names compare without case and accents, so "cafe" finds "Café".
const fold = (text) => String(text ?? "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
const matches = (name, query) =>
  fold(query)
    .split(/\s+/)
    .filter(Boolean)
    .every((word) => fold(name).includes(word));
const sameSpeakers = (a, b) => a.length === b.length && a.every((id) => b.includes(id));

// Apple serves the artwork in any size, the catalog hands out 600x600.
// Other images, like the logo of a radio station, keep their size.
const DEFAULT_ICON = "mdi:music";
// The stand-in for missing artwork: the icon on the background of the image.
const placeholderHtml = (className, icon) =>
  `<div class="${className} placeholder"><ha-icon icon="${esc(icon || DEFAULT_ICON)}"></ha-icon></div>`;
const placeholder = (className, icon) => {
  const template = document.createElement("template");
  template.innerHTML = placeholderHtml(className, icon);
  return template.content.firstElementChild;
};
const artwork = (url, size) => (url ? url.replace(/(\.mzstatic\.com\/.*)600x600/, `$1${size}x${size}`) : "");

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; container-type: inline-size; }
  button { font: inherit; color: inherit; background: none; border: none; cursor: pointer; padding: 0; }
  input, select { font: inherit; color: var(--primary-text-color); }
  .player { border-bottom: 1px solid var(--divider-color); }
  .now { display: flex; align-items: center; gap: 12px; padding: 12px 16px 4px; }
  .now .art { width: 48px; height: 48px; border-radius: 6px; object-fit: cover; flex: none; background: var(--secondary-background-color); display: flex; align-items: center; justify-content: center; color: var(--secondary-text-color); }
  .now .meta { flex: 1; min-width: 0; }
  .now .controls { display: flex; align-items: center; gap: 4px; flex: none; }
  .quality { display: inline-block; margin-top: 2px; padding: 0 6px; border: 1px solid var(--divider-color); border-radius: 6px; font-size: 0.75em; line-height: 1.6; color: var(--secondary-text-color); white-space: nowrap; }
  .quality[hidden] { display: none; }
  .bar { display: flex; align-items: center; gap: 2px; padding: 0 8px 8px; }
  .speaker { flex: 1; min-width: 0; height: 36px; border: none; background: none; padding: 0 4px; color: var(--secondary-text-color); font-size: 0.9em; text-overflow: ellipsis; cursor: pointer; }
  .vol { display: contents; }
  .volume { width: 96px; accent-color: var(--primary-color); }
  .icon { width: 40px; height: 40px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; flex: none; color: var(--secondary-text-color); }
  @media (hover: hover) { .icon:hover { background: var(--secondary-background-color); color: var(--primary-text-color); } }
  .icon:active { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .icon:focus-visible, .tab:focus-visible, .chip:focus-visible { background: var(--secondary-background-color); color: var(--primary-text-color); outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .icon.accent, .icon[aria-expanded="true"], .icon[aria-pressed="true"] { color: var(--primary-color); }
  .groups { display: flex; flex-direction: column; gap: 8px; padding: 4px 16px 12px; border-bottom: 1px solid var(--divider-color); }
  .groups[hidden] { display: none; }
  .presets { display: flex; flex-wrap: wrap; gap: 8px; }
  .members { display: flex; flex-wrap: wrap; gap: 0 16px; }
  .members.mixer { flex-direction: column; }
  .member { display: flex; align-items: center; gap: 12px; min-height: 36px; }
  .member label { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; }
  .mixer .member label { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .member input[type="checkbox"] { width: 18px; height: 18px; margin: 0; flex: none; accent-color: var(--primary-color); cursor: pointer; }
  .member-volume { width: 45%; max-width: 200px; accent-color: var(--primary-color); }
  .volume, .member-volume { touch-action: pan-y; }
  .field .icon { margin-right: -8px; }
  .title { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fav { --mdc-icon-size: 14px; color: var(--primary-color); margin-right: 4px; vertical-align: -2px; }
  .sub { color: var(--secondary-text-color); font-size: 0.875em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .field { display: flex; align-items: center; gap: 8px; margin: 12px 16px 0; padding: 0 12px; height: 44px; border-radius: 22px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .field input { flex: 1; min-width: 0; border: none; background: none; outline: none; height: 100%; }
  .content { max-height: var(--apple-music-height, 520px); overflow-y: auto; padding: 8px 0 12px; }
  .status { padding: 24px 16px; text-align: center; color: var(--secondary-text-color); }
  .tabs { display: flex; gap: 8px; padding: 4px 16px 8px; overflow-x: auto; }
  .tab { flex: none; padding: 6px 14px; border-radius: 16px; border: 1px solid var(--divider-color); font-size: 0.9em; white-space: nowrap; }
  .tab[aria-pressed="true"] { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  h3 { margin: 12px 16px 4px; font-size: 1em; font-weight: 600; }
  .row { display: flex; align-items: center; gap: 12px; padding: 4px 8px 4px 16px; }
  .row:hover { background: var(--secondary-background-color); }
  .row .thumb { width: 44px; height: 44px; border-radius: 4px; object-fit: cover; flex: none; background: var(--secondary-background-color); }
  .placeholder { display: flex; align-items: center; justify-content: center; color: var(--secondary-text-color); }
  .tabs .layout { width: 32px; height: 32px; margin-left: auto; }
  .row .meta { flex: 1; min-width: 0; text-align: start; }
  .row .meta span { display: block; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; padding: 4px 16px 8px 72px; }
  .actions[hidden] { display: none; }
  .chip { padding: 6px 12px; border-radius: 16px; border: 1px solid var(--divider-color); font-size: 0.875em; display: inline-flex; align-items: center; gap: 4px; }
  .chip.primary { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .chip:hover { border-color: var(--primary-color); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 16px 12px; padding: 4px 16px 8px; }
  .tile { display: flex; flex-direction: column; gap: 4px; min-width: 0; text-align: start; }
  .tile .title { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-clamp: 2; white-space: normal; overflow-wrap: anywhere; }
  .now .title.long { text-overflow: clip; }
  .now .title.long span { display: inline-block; }
  @media (prefers-reduced-motion: no-preference) {
    .now .title.long span { animation: slide var(--slide-time, 6s) ease-in-out 1.5s infinite alternate; }
  }
  @keyframes slide { to { transform: translateX(calc(-1 * var(--slide, 0px))); } }
  .tile .art { width: 100%; aspect-ratio: 1; border-radius: 6px; object-fit: cover; background: var(--secondary-background-color); }
  .artists { display: flex; flex-wrap: wrap; gap: 8px; padding: 4px 16px 8px; }
  .detail { display: flex; gap: 16px; align-items: center; padding: 4px 16px 8px; }
  .detail .cover { width: 112px; height: 112px; border-radius: 8px; object-fit: cover; flex: none; background: var(--secondary-background-color); }
  .detail .meta { min-width: 0; display: flex; flex-direction: column; gap: 8px; }
  .detail .name { font-size: 1.25em; font-weight: 600; }
  .detail .buttons { display: flex; flex-wrap: wrap; gap: 8px; }
  .back { display: inline-flex; align-items: center; gap: 4px; margin: 0 8px; padding: 6px 8px; border-radius: 16px; color: var(--secondary-text-color); }
  .back:hover { color: var(--primary-text-color); }
  /* Fingers need 44px; the card is built with a mouse in mind at 36 to 40. */
  @media (pointer: coarse) {
    .icon, .tab, .speaker, .chip { min-width: 44px; min-height: 44px; }
    .tabs .layout { width: 44px; height: 44px; }
    .volume, .member-volume { height: 44px; }
    .member { min-height: 44px; }
  }

  /* Narrow card (wall panel popup, phone): measured on the card itself, not on the screen.
     Play is the one big control, the rest keeps a 44px touch target, the volume slider gets its own row. */
  @container (max-width: 400px) {
    .now { flex-wrap: wrap; row-gap: 4px; }
    .now .art { width: 56px; height: 56px; }
    .now .controls { flex: 1 0 100%; justify-content: space-between; gap: 0; padding: 0 4px; }
    .now .controls .icon { width: 44px; height: 44px; }
    .now .controls [data-service="media_play_pause"] { width: 52px; height: 52px; background: var(--primary-color); color: var(--text-primary-color, #fff); }
    .now .controls [data-service="media_play_pause"]:hover { background: var(--primary-color); color: var(--text-primary-color, #fff); filter: brightness(1.1); }
    .bar { flex-wrap: wrap; row-gap: 2px; }
    .bar .speaker { flex: 1 1 0; }
    .vol { display: flex; align-items: center; flex: 1 0 100%; }
    .bar .icon[data-volume] { width: 44px; height: 44px; }
    .volume { display: block; flex: 1; width: auto; min-width: 0; }
    .content { max-height: min(var(--apple-music-height, 520px), max(200px, calc(100dvh - 300px))); }
    .actions { padding-left: 16px; }
    .field { margin: 12px 12px 0; padding: 0 8px 0 12px; gap: 6px; }
    .field input { font-size: 0.9em; text-overflow: ellipsis; }
    .tabs { padding: 4px 12px 8px; scrollbar-width: none; -webkit-mask-image: linear-gradient(to right, transparent, #000 var(--fade-l, 0px), #000 calc(100% - var(--fade-r, 0px)), transparent); mask-image: linear-gradient(to right, transparent, #000 var(--fade-l, 0px), #000 calc(100% - var(--fade-r, 0px)), transparent); }
    .tabs::-webkit-scrollbar { display: none; }
    .detail .cover { width: 80px; height: 80px; }
    .grid { grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 12px 8px; padding: 4px 12px 8px; }
    .tile .title, .tile .sub { font-size: 0.8125em; }
  }
`;

class AppleMusicCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    // An image that does not load, like a dead station logo, shows its icon instead.
    // Errors do not bubble, so the shadow root catches them on the way down.
    this.shadowRoot.addEventListener(
      "error",
      (ev) => {
        if (ev.target instanceof HTMLImageElement) {
          ev.target.replaceWith(placeholder(ev.target.className, ev.target.dataset.icon));
        }
      },
      true,
    );
    this.shadowRoot.addEventListener("pointerdown", (ev) => {
      if (ev.target.type === "range") {
        this._startDrag();
      }
    });
    this._stack = [];
    this._query = "";
    this._tab = "playlist";
    this._layout = "grid";
    try {
      this._layout = localStorage.getItem(LAYOUT_KEY) ?? "grid";
    } catch (_err) {
      // Private windows can refuse storage, tiles will do.
    }
    this._items = new Map();
    this._cache = new Map();
    this._levels = new Map();
    this._sending = new Map();
    this._presetList = [];
    this._renderId = 0;
  }

  static getStubConfig() {
    return {};
  }

  static getConfigElement() {
    return document.createElement("apple-music-card-editor");
  }

  setConfig(config) {
    if (config.entities !== undefined && !Array.isArray(config.entities)) {
      throw new Error("entities must be a list of Sonos media players");
    }
    const groups = config.groups ?? [];
    if (!Array.isArray(groups) || groups.some((group) => !group?.name || !Array.isArray(group.entities))) {
      throw new Error("groups must be a list of groups, each with a name and entities");
    }
    const radio = config.radio ?? [];
    if (!Array.isArray(radio) || radio.some((station) => !station?.name || !station.url)) {
      throw new Error("radio must be a list of stations, each with a name and url");
    }
    const lineIn = config.line_in;
    if (lineIn !== undefined && !lineIn?.name) {
      throw new Error("line_in must have a name");
    }
    if (lineIn?.script !== undefined && !String(lineIn.script).startsWith("script.")) {
      throw new Error("the script of line_in must be a script, like script.record_player");
    }
    this._config = config;
    if (this._tab === "radio" && !radio.length) {
      this._tab = "playlist";
    }
    if (this._hass) {
      this._build();
    }
  }

  getCardSize() {
    return 9;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._build();
    } else {
      this._update();
    }
  }

  // Drawing again would take a slider out of the hand that drags it, so that waits.
  _update() {
    if (this._dragging) {
      return;
    }
    this._updateSpeakers();
    this._updatePlayer();
    this._updateMemberVolumes();
  }

  // Safari does not focus a slider that is dragged, so the pointer tells. A touch can
  // be cancelled as a pointer while the slider still follows it, its touchend tells.
  _startDrag() {
    this._stopDrag();
    const drag = new AbortController();
    this._dragging = drag;
    const end = () => {
      drag.abort();
      // The slider reports its change right after this event.
      setTimeout(() => {
        if (this._dragging === drag) {
          this._dragging = undefined;
          this._update();
        }
      });
    };
    for (const type of ["pointerup", "touchend", "touchcancel"]) {
      window.addEventListener(type, end, { capture: true, signal: drag.signal });
    }
  }

  get _t() {
    const language = this._hass?.locale?.language ?? this._hass?.language ?? "en";
    return STRINGS[language.split("-")[0]] ?? STRINGS.en;
  }

  // A slider that leaves the page never reports the end of its drag.
  disconnectedCallback() {
    this._stopDrag();
  }

  _stopDrag() {
    this._dragging?.abort();
    this._dragging = undefined;
  }

  _build() {
    const t = this._t;
    this._stopDrag();
    this.style.setProperty("--apple-music-height", this._config.height ?? "520px");
    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <ha-card>
        <div class="player"></div>
        <div class="groups" hidden></div>
        <label class="field">
          <ha-icon icon="mdi:magnify"></ha-icon>
          <input class="search" type="search" placeholder="${esc(t.search)}" aria-label="${esc(t.search)}">
          <button class="icon assist" title="${esc(t.assist)}"><ha-icon icon="mdi:microphone"></ha-icon></button>
        </label>
        <div class="content"></div>
      </ha-card>`;
    const root = this.shadowRoot;
    root.querySelector(".search").addEventListener("input", (ev) => this._onSearch(ev.target.value));
    root.querySelector(".assist").addEventListener("click", () => this._assist());
    root.querySelector(".content").addEventListener("click", (ev) => this._onClick(ev));
    const player = root.querySelector(".player");
    player.addEventListener("click", (ev) => this._onPlayerClick(ev));
    player.addEventListener("change", (ev) => this._onPlayerChange(ev));
    const groups = root.querySelector(".groups");
    groups.addEventListener("click", (ev) => this._onGroupsClick(ev));
    groups.addEventListener("input", (ev) => this._onGroupsInput(ev));
    groups.addEventListener("change", (ev) => this._onGroupsChange(ev));
    this._speakerList = undefined;
    this._playerStates = undefined;
    this._updateSpeakers();
    this._updatePlayer();
    this._render();
  }

  // Home Assistant opens Assist for a hass-action event, and listens right away
  // when the pipeline understands speech and the browser may use the microphone.
  _assist() {
    this.dispatchEvent(
      new CustomEvent("hass-action", {
        detail: { config: { tap_action: { action: "assist", start_listening: true } }, action: "tap" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  // Speakers

  _speakers() {
    const states = this._hass.states;
    if (this._config.entities) {
      return this._config.entities.filter((id) => states[id]);
    }
    return Object.values(this._hass.entities ?? {})
      .filter((e) => e.platform === "sonos" && e.entity_id.startsWith("media_player.") && !e.hidden)
      .map((e) => e.entity_id)
      .filter((id) => states[id])
      .sort((a, b) => this._name(a).localeCompare(this._name(b)));
  }

  _name(entityId) {
    return this._hass.states[entityId]?.attributes.friendly_name ?? entityId;
  }

  // Grouped speakers play one queue, so a Sonos group is one choice. It plays on
  // its coordinator, the first member, when the card lists it. A group made of
  // the speakers of a preset group carries its name.
  _targets() {
    const speakers = this._speakers();
    const presets = this._presets();
    const grouped = new Set();
    const targets = [];
    for (const id of speakers) {
      if (grouped.has(id)) {
        continue;
      }
      const members = this._hass.states[id].attributes.group_members ?? [id];
      members.forEach((member) => grouped.add(member));
      const present = members.filter((member) => this._hass.states[member]);
      const preset = presets.find((group) => sameSpeakers(group.members, present));
      targets.push({
        id: speakers.includes(members[0]) ? members[0] : id,
        members: present,
        name: preset?.name ?? members.map((member) => this._name(member)).join(" + "),
      });
    }
    return targets;
  }

  _target() {
    return this._targets().find((target) => target.id === this._speaker);
  }

  _updateSpeakers() {
    const targets = this._targets();
    const key = targets.map((target) => `${target.id}=${target.name}`).join();
    if (key === this._speakerList) {
      return;
    }
    this._speakerList = key;
    let saved = null;
    try {
      saved = localStorage.getItem(SPEAKER_KEY);
    } catch (_err) {
      // Private windows can refuse storage, the first speaker will do.
    }
    // A speaker that joined a group is chosen through its group. The card follows
    // the speaker that was chosen, also while its new group still has to show up.
    const find = (id) => targets.find((target) => target.members.includes(id))?.id;
    this._speaker = find(this._chosen) ?? find(this._speaker) ?? find(saved) ?? targets[0]?.id;
    this._playerStates = undefined;
    this._updateGroups();
  }

  _choose(speaker) {
    this._chosen = speaker;
    this._speaker = speaker;
    try {
      localStorage.setItem(SPEAKER_KEY, speaker);
    } catch (_err) {
      // Remembering the speaker is a convenience.
    }
    this._speakerList = undefined;
    this._updateSpeakers();
    this._updatePlayer();
  }

  _updatePlayer() {
    const player = this.shadowRoot.querySelector(".player");
    // The volume of a group follows all its speakers.
    const states = this._members().map((id) => this._hass.states[id]);
    const known = this._playerStates;
    if (!player || (known?.length === states.length && states.every((state, i) => state === known[i]))) {
      return;
    }
    // Leave the volume alone while it is being dragged.
    if (this._dragging || this.shadowRoot.activeElement?.classList.contains("volume")) {
      return;
    }
    this._playerStates = states;
    const t = this._t;
    const state = this._hass.states[this._speaker];
    if (!state) {
      player.innerHTML = `<div class="status">${esc(t.no_speakers)}</div>`;
      return;
    }
    const a = state.attributes;
    const playing = state.state === "playing";
    // The line-in goes by the name and icon of the card's line-in button.
    const lineIn = this._config.line_in;
    const onLineIn = a.source === LINE_IN;
    const lineInIcon = lineIn?.icon ?? "mdi:record-player";
    const icon = onLineIn && lineIn ? lineInIcon : DEFAULT_ICON;
    const art = a.entity_picture
      ? `<img class="art" src="${esc(a.entity_picture)}" data-icon="${esc(icon)}" alt="">`
      : placeholderHtml("art", icon);
    const options = this._targets()
      .map((target) => {
        const speakers = target.members.map((id) => this._name(id)).join(", ");
        return `<option value="${esc(target.id)}" title="${esc(speakers)}" ${target.id === this._speaker ? "selected" : ""}>${esc(target.name)}</option>`;
      })
      .join("");
    const lineInButton = lineIn
      ? `<button class="icon" data-action="line_in" title="${esc(lineIn.name)}" aria-pressed="${onLineIn}">
          <ha-icon icon="${esc(lineInIcon)}"></ha-icon></button>`
      : "";
    const grouping = !this.shadowRoot.querySelector(".groups").hidden;
    // A radio stream names the station as the channel and the song on air as the title.
    const title = (onLineIn && lineIn?.name) || a.media_title || a.media_channel || t.nothing_playing;
    const sub = a.media_artist || (a.media_channel === title ? "" : a.media_channel);
    this._followQuality(state);
    this._followFavorite(state);
    const quality = this._qualityLabel();
    const favorite = this._favorite;
    const repeat = a.repeat in REPEAT_ICONS ? a.repeat : "off";
    player.innerHTML = `
      <div class="now">
        ${art}
        <div class="meta">
          <div class="title"><span>${esc(title)}</span></div>
          <div class="sub">${esc(sub ?? "")}</div>
          <span class="quality" ${quality ? "" : "hidden"}>${esc(quality)}</span>
        </div>
        <div class="controls">
          <button class="icon" data-action="favorite" title="${esc(favorite ? t.unfavorite : t.favorite)}" aria-pressed="${favorite === true}" ${favorite === undefined ? "hidden" : ""}>
            <ha-icon icon="${favorite ? "mdi:heart" : "mdi:heart-outline"}"></ha-icon>
          </button>
          <button class="icon" data-action="shuffle" title="${esc(t.shuffle)}" aria-pressed="${Boolean(a.shuffle)}">
            <ha-icon icon="${a.shuffle ? "mdi:shuffle-variant" : "mdi:shuffle-disabled"}"></ha-icon>
          </button>
          <button class="icon" data-service="media_play_pause" title="${esc(playing ? t.pause : t.play)}" aria-label="${esc(playing ? t.pause : t.play)}">
            <ha-icon icon="${playing ? "mdi:pause" : "mdi:play"}"></ha-icon>
          </button>
          <button class="icon" data-service="media_next_track" title="${esc(t.next_track)}" aria-label="${esc(t.next_track)}"><ha-icon icon="mdi:skip-next"></ha-icon></button>
          <button class="icon" data-action="repeat" title="${esc(t.repeat)}" aria-pressed="${repeat !== "off"}">
            <ha-icon icon="${REPEAT_ICONS[repeat]}"></ha-icon>
          </button>
        </div>
      </div>
      <div class="bar">
        <button class="icon" data-action="groups" title="${esc(t.group)}" aria-expanded="${grouping}">
          <ha-icon icon="mdi:speaker-multiple"></ha-icon>
        </button>
        ${lineInButton}
        <select class="speaker" aria-label="${esc(t.speaker)}">${options}</select>
        <div class="vol">
          <button class="icon" data-volume="-1" title="${esc(t.volume_down)}"><ha-icon icon="mdi:volume-minus"></ha-icon></button>
          <input class="volume" type="range" min="0" max="100" step="0.5" value="${this._percent(this._volume())}" aria-label="Volume">
          <button class="icon" data-volume="1" title="${esc(t.volume_up)}"><ha-icon icon="mdi:volume-plus"></ha-icon></button>
        </div>
      </div>`;
    this._slideTitle();
  }

  // A song title that does not fit slides back and forth, slowly, so it can be read in
  // full. People who asked their system for less motion keep the ellipsis.
  _slideTitle() {
    const title = this.shadowRoot.querySelector(".now .title");
    const text = title?.firstElementChild;
    if (!text) {
      return;
    }
    // An inline span reports no scrollWidth, its box does hold the whole text.
    const over = Math.ceil(text.getBoundingClientRect().width - title.clientWidth);
    if (over > 2) {
      title.style.setProperty("--slide", `${over}px`);
      title.style.setProperty("--slide-time", `${Math.max(4, over / 25)}s`);
      title.classList.add("long");
      title.title = text.textContent;
    }
  }

  // Whether the song on air is a favorite in Music Assistant, asked once for every
  // song. Without Music Assistant there is no heart.
  _followFavorite(state) {
    const song = APPLE_MUSIC_SONG.exec(state.attributes.media_content_id ?? "")?.[1];
    const key = song && this._hass.services.music_assistant ? song : undefined;
    if (key === this._favoriteKey) {
      return;
    }
    this._favoriteKey = key;
    this._favorite = undefined;
    if (key) {
      this._hass.callWS({ type: "apple_music/is_favorite", song_id: key }).then(
        ({ favorite }) => {
          if (key === this._favoriteKey) {
            this._favorite = favorite ?? undefined;
            this._showFavorite();
          }
        },
        () => {
          // The heart is extra, an older integration does not know the command.
        },
      );
    }
  }

  _showFavorite() {
    const button = this.shadowRoot.querySelector('[data-action="favorite"]');
    if (button) {
      const favorite = this._favorite;
      button.hidden = favorite === undefined;
      button.setAttribute("aria-pressed", String(favorite === true));
      button.title = favorite ? this._t.unfavorite : this._t.favorite;
      button.querySelector("ha-icon").setAttribute("icon", favorite ? "mdi:heart" : "mdi:heart-outline");
    }
  }

  async _toggleFavorite() {
    const key = this._favoriteKey;
    const favorite = !this._favorite;
    this._favorite = favorite;
    this._showFavorite();
    try {
      await this._hass.callWS({ type: "apple_music/set_favorite", song_id: key, favorite });
    } catch (_err) {
      if (key === this._favoriteKey) {
        this._favorite = !favorite;
        this._showFavorite();
      }
    }
  }

  // The audio quality of an Apple Music song, asked once for every song.
  _followQuality(state) {
    const song = APPLE_MUSIC_SONG.exec(state.attributes.media_content_id ?? "")?.[1];
    const key = song ? `${this._speaker}|${song}` : undefined;
    if (key === this._qualityKey) {
      return;
    }
    this._qualityKey = key;
    this._quality = undefined;
    if (key) {
      this._loadQuality(key, song, 0);
    }
  }

  async _loadQuality(key, song, attempt) {
    let answer;
    try {
      answer = await this._hass.callWS({ type: "apple_music/quality", entity_id: this._speaker });
    } catch (_err) {
      // The badge is extra, an older integration does not know the command.
      return;
    }
    if (key !== this._qualityKey) {
      return;
    }
    // Right after a skip the speaker can still answer for the song before.
    const current = !answer.id || answer.id.endsWith(`:${song}`);
    if (answer.quality && current) {
      this._quality = answer.quality;
      const badge = this.shadowRoot.querySelector(".quality");
      if (badge) {
        badge.textContent = this._qualityLabel();
        badge.hidden = false;
      }
    } else if (attempt < QUALITY_RETRY_MS.length) {
      setTimeout(() => {
        if (key === this._qualityKey) {
          this._loadQuality(key, song, attempt + 1);
        }
      }, QUALITY_RETRY_MS[attempt]);
    }
  }

  _qualityLabel() {
    const quality = this._quality;
    if (!quality) {
      return "";
    }
    if (quality.immersive) {
      return "Dolby Atmos";
    }
    if (!quality.lossless) {
      return "AAC";
    }
    const name = quality.sample_rate > 48000 ? "Hi-Res" : "Lossless";
    if (!quality.bit_depth || !quality.sample_rate) {
      return name;
    }
    const language = this._hass.locale?.language ?? "en";
    return `${name} · ${quality.bit_depth}/${(quality.sample_rate / 1000).toLocaleString(language)}`;
  }

  _onPlayerClick(ev) {
    const button = ev.target.closest("button");
    if (button?.dataset.service) {
      this._hass.callService("media_player", button.dataset.service, {}, { entity_id: this._speaker });
    } else if (button?.dataset.action === "shuffle") {
      const shuffle = !this._hass.states[this._speaker]?.attributes.shuffle;
      this._hass.callService("media_player", "shuffle_set", { shuffle }, { entity_id: this._speaker });
    } else if (button?.dataset.action === "favorite") {
      this._toggleFavorite();
    } else if (button?.dataset.action === "repeat") {
      // Off, then every song, then the song on air, like in the Sonos app.
      const modes = Object.keys(REPEAT_ICONS);
      const current = this._hass.states[this._speaker]?.attributes.repeat;
      const repeat = modes[(modes.indexOf(current) + 1) % modes.length];
      this._hass.callService("media_player", "repeat_set", { repeat }, { entity_id: this._speaker });
    } else if (button?.dataset.action === "line_in") {
      this._playLineIn();
    } else if (button?.dataset.volume) {
      this._setVolume(this._volume() + Number(button.dataset.volume) * VOLUME_STEP);
    } else if (button?.dataset.action === "groups") {
      const panel = this.shadowRoot.querySelector(".groups");
      panel.hidden = !panel.hidden;
      button.setAttribute("aria-expanded", String(!panel.hidden));
      this._updateGroups();
    }
  }

  _onPlayerChange(ev) {
    if (ev.target.classList.contains("speaker")) {
      this._choose(ev.target.value);
    } else if (ev.target.classList.contains("volume")) {
      this._setVolume(Number(ev.target.value) / 100);
      ev.target.blur();
    }
  }

  _members() {
    return this._target()?.members ?? [this._speaker];
  }

  // A speaker takes a moment to report a new volume, so quick changes build on
  // the volume that was asked for.
  _level(id) {
    const pending = this._levels.get(id);
    if (pending && Date.now() - pending.time < VOLUME_PENDING_MS) {
      return pending.level;
    }
    return this._hass.states[id]?.attributes.volume_level ?? 0;
  }

  // A level as the sliders show it, in steps of half a percent.
  _percent(level) {
    return Math.round(level * 200) / 2;
  }

  // A speaker gets one volume at a time, and then the latest one that was asked for,
  // so a dragged slider does not leave a queue of volumes behind.
  async _sendVolume(id, level) {
    this._levels.set(id, { level, time: Date.now() });
    const busy = this._sending.has(id);
    this._sending.set(id, level);
    if (busy) {
      return;
    }
    let sent;
    do {
      sent = this._sending.get(id);
      const pause = new Promise((resolve) => setTimeout(resolve, VOLUME_SEND_MS));
      try {
        await this._hass.callService("media_player", "volume_set", { volume_level: sent }, { entity_id: id });
      } catch (_err) {
        // Home Assistant shows the error.
      }
      await pause;
    } while (this._sending.get(id) !== sent);
    this._sending.delete(id);
  }

  // A group's volume is the average of its speakers, like in the Sonos app.
  _volume() {
    const volumes = this._members().map((id) => this._level(id));
    return volumes.reduce((sum, volume) => sum + volume, 0) / volumes.length;
  }

  // Moving a group's volume moves every speaker by as much, which keeps their balance.
  _setVolume(volume) {
    const members = this._members();
    const change = volume - this._volume();
    for (const id of members) {
      const level = members.length > 1 ? this._level(id) + change : volume;
      const rounded = Math.round(Math.min(1, Math.max(0, level)) * 1000) / 1000;
      this._sendVolume(id, rounded);
    }
    this._updateMemberVolumes();
  }

  // Grouping

  // Preset groups are the card's own, then the media player groups of Home
  // Assistant unless the card leaves them out, as long as the card lists all
  // their speakers. Speakers grouped the same way show once, under the first name.
  _presets() {
    const speakers = this._speakers();
    const helpers = Object.values(this._config.helper_groups === false ? {} : (this._hass.entities ?? {}))
      .filter((e) => e.platform === "group" && e.entity_id.startsWith("media_player.") && !e.hidden)
      .map((e) => ({ name: this._name(e.entity_id), members: this._hass.states[e.entity_id]?.attributes.entity_id ?? [] }));
    const presets = [];
    for (const preset of [...(this._config.groups ?? []).map((group) => ({ name: group.name, members: group.entities })), ...helpers]) {
      // A preset of one speaker plays on that speaker alone.
      const shown = preset.members.length > 0 && preset.members.every((id) => speakers.includes(id));
      if (shown && !presets.some((other) => sameSpeakers(other.members, preset.members))) {
        presets.push(preset);
      }
    }
    return presets;
  }

  _updateGroups() {
    const panel = this.shadowRoot.querySelector(".groups");
    if (!panel || panel.hidden) {
      return;
    }
    const members = this._members();
    this._presetList = this._presets();
    const presets = this._presetList
      .map((preset, index) => {
        const active = sameSpeakers(preset.members, members);
        const names = preset.members.map((id) => this._name(id)).join(", ");
        return `<button class="chip ${active ? "primary" : ""}" data-preset="${index}" title="${esc(names)}">
          <ha-icon icon="mdi:speaker-multiple" style="--mdc-icon-size: 18px"></ha-icon>${esc(preset.name)}</button>`;
      })
      .join("");
    // In a group every speaker has its own volume too, next to the volume of the group.
    const mixer = members.length > 1;
    const speakers = this._speakers()
      .map((id) => {
        const checked = members.includes(id);
        // A speaker on its own has no group to leave.
        const alone = checked && members.length === 1;
        const name = this._name(id);
        const volume =
          mixer && checked
            ? `<input class="member-volume" type="range" min="0" max="100" step="0.5" data-volume-of="${esc(id)}"
                value="${this._percent(this._level(id))}" aria-label="${esc(this._t.volume_of.replace("{speaker}", name))}">`
            : "";
        return `<div class="member">
          <label><input type="checkbox" data-member="${esc(id)}" ${checked ? "checked" : ""} ${alone ? "disabled" : ""}>${esc(name)}</label>
          ${volume}
        </div>`;
      })
      .join("");
    panel.innerHTML = `${presets ? `<div class="presets">${presets}</div>` : ""}<div class="members ${mixer ? "mixer" : ""}">${speakers}</div>`;
    this._groupsKey = this._groupsState();
  }

  // Sonos groups always have a coordinator, which Home Assistant lists first.
  _leader(id) {
    return this._hass.states[id]?.attributes.group_members?.[0] ?? id;
  }

  // What the group panel shows, to draw it again only when that changes.
  _groupsState() {
    return [this._speakers().join(), this._members().join(), this._presets().map((preset) => preset.name).join()].join("|");
  }

  // The volumes of the speakers follow what the speakers report.
  _updateMemberVolumes() {
    const panel = this.shadowRoot.querySelector(".groups");
    if (!panel || panel.hidden) {
      return;
    }
    if (this._groupsKey !== this._groupsState()) {
      this._updateGroups();
      return;
    }
    for (const slider of panel.querySelectorAll(".member-volume")) {
      slider.value = String(this._percent(this._level(slider.dataset.volumeOf)));
    }
  }

  // The speaker follows its slider while it is dragged, and so does the volume of the group.
  _onGroupsInput(ev) {
    const speaker = ev.target.dataset.volumeOf;
    if (!speaker) {
      return;
    }
    this._sendVolume(speaker, Number(ev.target.value) / 100);
    const volume = this.shadowRoot.querySelector(".volume");
    if (volume) {
      volume.value = String(this._percent(this._volume()));
    }
  }

  async _onGroupsChange(ev) {
    // The volume of a speaker was sent while its slider moved.
    if (ev.target.dataset.volumeOf) {
      return;
    }
    const id = ev.target.dataset.member;
    if (!id) {
      return;
    }
    let done;
    if (ev.target.checked) {
      done = await this._group("join", this._leader(this._speaker), { group_members: [id] });
    } else {
      if (id === (this._chosen ?? this._speaker)) {
        // The group plays on without the speaker, and the card stays with the group.
        this._chosen = this._members().find((member) => member !== id);
      }
      done = await this._group("unjoin", id);
    }
    if (!done) {
      this._updateGroups();
    }
  }

  async _onGroupsClick(ev) {
    const chip = ev.target.closest("[data-preset]");
    if (!chip) {
      return;
    }
    const { members } = this._presetList[Number(chip.dataset.preset)];
    // The music plays on when the chosen speaker is in the preset.
    const leader = members.includes(this._speaker) ? this._speaker : members[0];
    const current = this._hass.states[leader]?.attributes.group_members ?? [leader];
    // Home Assistant first takes a speaker out of a group it does not lead when it
    // joins others, but a speaker that plays alone has none to join.
    const leads = current[0] === leader;
    const alone = members.length === 1 && current.length > 1;
    const leave = leads ? current.filter((id) => !members.includes(id)) : alone ? [leader] : [];
    const join = members.filter((id) => id !== leader && !(leads && current.includes(id)));
    if (leave.length && !(await this._group("unjoin", leave))) {
      return;
    }
    if (join.length && !(await this._group("join", leader, { group_members: join }))) {
      return;
    }
    this._choose(leader);
  }

  async _group(service, entityId, data = {}) {
    try {
      await this._hass.callService("media_player", service, data, { entity_id: entityId });
      return true;
    } catch (_err) {
      // Home Assistant shows the error.
      return false;
    }
  }

  // Catalog

  _fetch(message, cache = true) {
    if (!cache) {
      return this._hass.callWS(message);
    }
    const key = JSON.stringify(message);
    const cached = this._cache.get(key);
    if (cached && Date.now() - cached.time < CACHE_MS) {
      return cached.promise;
    }
    const promise = this._hass.callWS(message);
    promise.catch(() => this._cache.delete(key));
    this._cache.set(key, { time: Date.now(), promise });
    return promise;
  }

  _keep(items) {
    for (const item of items) {
      this._items.set(`${item.media_type}/${item.id}`, item);
    }
    return items;
  }

  // The Sonos favorites belong to the household, any of its speakers has them.
  // They are read every time, so a new favorite shows right away.
  async _playlists() {
    if (!this._speaker) {
      return [];
    }
    const { items } = await this._fetch({ type: "apple_music/playlists", entity_id: this._speaker }, false);
    return items;
  }

  // Playing

  async _play(url, enqueue) {
    const t = this._t;
    if (!this._speaker) {
      this._toast(t.no_speakers);
      return;
    }
    try {
      await this._hass.callService("apple_music", "play", { url, enqueue }, { entity_id: this._speaker });
    } catch (_err) {
      // Home Assistant shows the error.
      return;
    }
    const message = enqueue === "next" || enqueue === "add" ? t.queued : t.playing;
    this._toast(message.replace("{speaker}", this._name(this._speaker)));
  }

  async _playArtistRadio(url) {
    const t = this._t;
    if (!this._speaker) {
      this._toast(t.no_speakers);
      return;
    }
    try {
      await this._hass.callService("apple_music", "play_artist_radio", { url }, { entity_id: this._speaker });
    } catch (_err) {
      // Home Assistant shows the error.
      return;
    }
    this._toast(t.playing.replace("{speaker}", this._name(this._speaker)));
  }

  async _playRadio(station) {
    const t = this._t;
    if (!this._speaker) {
      this._toast(t.no_speakers);
      return;
    }
    try {
      await this._hass.callService("apple_music", "play_radio", { url: station.url, name: station.name }, { entity_id: this._speaker });
    } catch (_err) {
      // Home Assistant shows the error.
      return;
    }
    this._toast(t.playing.replace("{speaker}", this._name(this._speaker)));
  }

  // The line-in of the chosen speaker plays, unless the card has a script for it,
  // which gets the chosen speaker and decides itself where the line-in plays.
  async _playLineIn() {
    const t = this._t;
    const { name, script } = this._config.line_in;
    if (script) {
      try {
        await this._hass.callService("script", "turn_on", { variables: { entity_id: this._speaker } }, { entity_id: script });
      } catch (_err) {
        // Home Assistant shows the error.
        return;
      }
      this._toast(t.started.replace("{name}", name));
      return;
    }
    if (!this._speaker) {
      this._toast(t.no_speakers);
      return;
    }
    try {
      // Sonos switches to the line-in paused.
      await this._hass.callService("media_player", "select_source", { source: LINE_IN }, { entity_id: this._speaker });
      await this._hass.callService("media_player", "media_play", {}, { entity_id: this._speaker });
    } catch (_err) {
      // Home Assistant shows the error.
      return;
    }
    this._toast(t.playing.replace("{speaker}", this._name(this._speaker)));
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  // Navigation

  _onSearch(value) {
    clearTimeout(this._searchTimer);
    this._searchTimer = setTimeout(() => {
      const query = value.trim();
      if (query === this._query) {
        return;
      }
      this._query = query.length > 1 ? query : "";
      this._stack = [];
      this._render();
    }, SEARCH_DELAY_MS);
  }

  _onClick(ev) {
    const el = ev.target.closest("[data-action]");
    if (!el) {
      return;
    }
    const { action, url, enqueue, key, tab, station } = el.dataset;
    if (action === "play") {
      this._play(url, enqueue);
    } else if (action === "artist_radio") {
      this._playArtistRadio(url);
    } else if (action === "radio") {
      this._playRadio(this._config.radio[Number(station)]);
    } else if (action === "more") {
      const actions = el.closest(".row").nextElementSibling;
      actions.hidden = !actions.hidden;
      el.setAttribute("aria-expanded", String(!actions.hidden));
    } else if (action === "open") {
      this._stack.push(this._items.get(key));
      this._render();
    } else if (action === "back") {
      this._stack.pop();
      this._render();
    } else if (action === "tab") {
      this._tab = tab;
      this._render();
    } else if (action === "layout") {
      this._layout = this._layout === "list" ? "grid" : "list";
      try {
        localStorage.setItem(LAYOUT_KEY, this._layout);
      } catch (_err) {
        // Remembering the layout is a convenience.
      }
      this._render();
    }
  }

  async _render() {
    const id = ++this._renderId;
    const content = this.shadowRoot.querySelector(".content");
    const item = this._stack.at(-1);
    const header = this._header(item);
    content.innerHTML = `${header}<div class="status">${esc(this._t.loading)}</div>`;
    content.scrollTop = 0;
    let body;
    try {
      body = await this._body(item);
    } catch (err) {
      body = `<div class="status">${esc(err.message ?? err)}</div>`;
    }
    if (id === this._renderId) {
      content.innerHTML = header + body;
      this._fitTabs();
    }
  }

  // The tabs scroll sideways on a narrow card: the chosen one comes into view and a
  // faded edge shows on the side where more tabs wait.
  _fitTabs() {
    const tabs = this.shadowRoot.querySelector(".content .tabs");
    if (!tabs) {
      return;
    }
    const fade = () => {
      const max = tabs.scrollWidth - tabs.clientWidth;
      tabs.style.setProperty("--fade-l", tabs.scrollLeft > 4 ? "28px" : "0px");
      tabs.style.setProperty("--fade-r", tabs.scrollLeft < max - 4 ? "28px" : "0px");
    };
    const active = tabs.querySelector('.tab[aria-pressed="true"]');
    if (active) {
      tabs.scrollLeft = active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2;
    }
    tabs.addEventListener("scroll", fade, { passive: true });
    fade();
  }

  _header(item) {
    const t = this._t;
    if (!item) {
      if (this._query) {
        return "";
      }
      const tabList = [
        ["playlist", t.playlists],
        ...(this._hass.services.music_assistant ? [["recent", t.recent]] : []),
        ["favorite_album", t.my_albums],
        ...(this._hass.services.music_assistant ? [["favorite_song", t.my_songs]] : []),
        ["song", t.top_songs],
        ["album", t.top_albums],
        ...(this._config.radio?.length ? [["radio", t.radio]] : []),
      ];
      const tabs = tabList
        .map(([tab, label]) => `<button class="tab" data-action="tab" data-tab="${tab}" aria-pressed="${tab === this._tab}">${esc(label)}</button>`)
        .join("");
      const list = this._layout === "list";
      const layout =
        this._tab === "playlist" || this._tab === "radio"
          ? `<button class="icon layout" data-action="layout" title="${esc(list ? t.show_tiles : t.show_list)}">
              <ha-icon icon="${list ? "mdi:view-grid-outline" : "mdi:view-list"}"></ha-icon></button>`
          : "";
      return `<div class="tabs">${tabs}${layout}</div>`;
    }
    const back = `<button class="back" data-action="back"><ha-icon icon="mdi:chevron-left"></ha-icon>${esc(t.back)}</button>`;
    const isArtist = item.media_type === "artist";
    const image = isArtist
      ? ""
      : this._art(item.artwork_url, 300, "cover", item.media_type === "album" ? "mdi:album" : "mdi:playlist-music");
    return `
      ${back}
      <div class="detail">
        ${image}
        <div class="meta">
          <div>
            <div class="name">${esc(item.name)}</div>
            <div class="sub">${esc(item.artist ?? "")}</div>
          </div>
          <div class="buttons">
            ${this._chip(item.url, "replace", isArtist ? t.play_top_songs : t.play, true)}
            ${isArtist && this._hass.services.music_assistant ? this._radioChip(item.url) : ""}
            ${this._chip(item.url, "next", t.play_next)}
            ${this._chip(item.url, "add", t.add)}
          </div>
        </div>
      </div>`;
  }

  async _body(item) {
    const t = this._t;
    if (item?.media_type === "playlist") {
      // Without an Apple Developer account the songs of a playlist are unknown.
      return "";
    }
    if (item?.media_type === "album") {
      const { songs } = await this._fetch({ type: "apple_music/album", album_id: item.id });
      return this._songs(songs, false);
    }
    if (item?.media_type === "artist") {
      const { songs, albums } = await this._fetch({ type: "apple_music/artist", artist_id: item.id });
      return this._section(t.songs, this._songs(songs), songs) + this._section(t.albums, this._albums(albums), albums);
    }
    if (this._query) {
      const query = this._query;
      // Apple's search knows no playlists: they come from the Sonos favorites and,
      // when it is installed, from Music Assistant.
      // The favorite songs of Music Assistant are searched too, and come first.
      const [{ songs: foundSongs, albums, artists, playlists: found = [] }, favorites, mySongs] = await Promise.all([
        this._fetch({ type: "apple_music/search", query }),
        this._playlists().then(
          (items) => items.filter((item) => matches(item.name, query)),
          () => [],
        ),
        this._hass.services.music_assistant
          ? this._fetch({ type: "apple_music/favorite_songs" }, false).then(
              ({ items }) => items
                .filter((song) => matches(`${song.name} ${song.artist ?? ""} ${song.album ?? ""}`, query))
                .map((song) => ({ ...song, favorite: true })),
              () => [],
            )
          : [],
      ]);
      const songs = [...mySongs, ...foundSongs.filter((song) => !mySongs.some((mine) => mine.id === song.id))];
      const playlists = [...favorites, ...found.filter((item) => !favorites.some((favorite) => favorite.id === item.id))];
      const body =
        this._section(t.playlists, this._playlistItems(playlists), playlists) +
        this._section(t.songs, this._songs(songs), songs) +
        this._section(t.albums, this._albums(albums), albums) +
        this._section(t.artists, this._artists(artists), artists);
      return body || `<div class="status">${esc(t.nothing)}</div>`;
    }
    if (this._tab === "playlist") {
      if (!this._speaker) {
        return `<div class="status">${esc(t.no_speakers)}</div>`;
      }
      const items = await this._playlists();
      return items.length ? this._playlistItems(items) : `<div class="status">${esc(t.no_playlists)}</div>`;
    }
    if (this._tab === "recent") {
      // What Music Assistant played last, so it is read every time the tab opens.
      const { songs, albums } = await this._fetch({ type: "apple_music/recent" }, false);
      return (
        this._section(t.songs, this._songs(songs), songs) + this._section(t.albums, this._albums(albums), albums) ||
        `<div class="status">${esc(t.no_recent)}</div>`
      );
    }
    if (this._tab === "favorite_album") {
      // A heart given in Music Assistant shows the next time the tab opens.
      const { items } = await this._fetch({ type: "apple_music/favorite_albums" }, false);
      return items.length ? this._albums(items) : `<div class="status">${esc(t.no_albums)}</div>`;
    }
    if (this._tab === "favorite_song") {
      const { items } = await this._fetch({ type: "apple_music/favorite_songs" }, false);
      return items.length
        ? this._songs(items.map((song) => ({ ...song, favorite: true })))
        : `<div class="status">${esc(t.no_favorite_songs)}</div>`;
    }
    if (this._tab === "radio") {
      return this._stations();
    }
    const { items } = await this._fetch({ type: "apple_music/charts", media_type: this._tab });
    return this._tab === "song" ? this._songs(items) : this._albums(items);
  }

  _section(title, html, items) {
    return items.length ? `<h3>${esc(title)}</h3>${html}` : "";
  }

  _chip(url, enqueue, label, primary = false) {
    const icon = { replace: "mdi:play", next: "mdi:playlist-play", add: "mdi:playlist-plus" }[enqueue];
    return `<button class="chip ${primary ? "primary" : ""}" data-action="play" data-url="${esc(url)}" data-enqueue="${enqueue}">
      <ha-icon icon="${icon}" style="--mdc-icon-size: 18px"></ha-icon>${esc(label)}</button>`;
  }

  // Music Assistant plays the endless station of an artist.
  _radioChip(url) {
    return `<button class="chip" data-action="artist_radio" data-url="${esc(url)}">
      <ha-icon icon="mdi:radio" style="--mdc-icon-size: 18px"></ha-icon>${esc(this._t.artist_radio)}</button>`;
  }

  _songs(songs, withArtwork = true) {
    const t = this._t;
    return songs
      .map((song) => {
        const sub = [song.artist, withArtwork ? song.album : null].filter(Boolean).join(" · ");
        const thumb = withArtwork ? this._art(song.artwork_url, 120, "thumb", "mdi:music-note") : "";
        return `
          <div class="row">
            ${thumb}
            <button class="meta" data-action="play" data-url="${esc(song.url)}" data-enqueue="play">
              <span class="title">${song.favorite ? `<ha-icon class="fav" icon="mdi:heart" title="${esc(t.favorite_song)}"></ha-icon>` : ""}${esc(song.name)}</span>
              <span class="sub">${esc(sub)}</span>
            </button>
            <button class="icon accent" data-action="play" data-url="${esc(song.url)}" data-enqueue="play" title="${esc(t.play_now)}">
              <ha-icon icon="mdi:play"></ha-icon>
            </button>
            <button class="icon" data-action="more" title="${esc(t.more)}" aria-expanded="false">
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          <div class="actions" hidden>
            ${this._chip(song.url, "next", t.play_next)}
            ${this._chip(song.url, "add", t.add)}
            ${this._chip(song.url, "replace", t.replace)}
          </div>`;
      })
      .join("");
  }

  // Artwork can be missing or fail to load: an icon stands in for it then.
  _art(url, size, className, icon = DEFAULT_ICON) {
    return url
      ? `<img class="${className}" src="${esc(artwork(url, size))}" data-icon="${esc(icon)}" loading="lazy" alt="">`
      : placeholderHtml(className, icon);
  }

  // The radio stations of the card, which play on a tap.
  _stations() {
    const t = this._t;
    const stations = this._config.radio;
    if (this._layout === "list") {
      return stations
        .map(
          (station, i) => `
            <div class="row">
              ${this._art(station.image, 120, "thumb", "mdi:radio")}
              <button class="meta" data-action="radio" data-station="${i}">
                <span class="title">${esc(station.name)}</span>
              </button>
              <button class="icon accent" data-action="radio" data-station="${i}" title="${esc(t.play)}">
                <ha-icon icon="mdi:play"></ha-icon>
              </button>
            </div>`,
        )
        .join("");
    }
    const tiles = stations
      .map(
        (station, i) => `
          <button class="tile" data-action="radio" data-station="${i}">
            ${this._art(station.image, 300, "art", "mdi:radio")}
            <span class="title">${esc(station.name)}</span>
          </button>`,
      )
      .join("");
    return `<div class="grid">${tiles}</div>`;
  }

  _albums(albums) {
    this._keep(albums);
    const tiles = albums
      .map(
        (album) => `
          <button class="tile" data-action="open" data-key="${esc(album.media_type)}/${esc(album.id)}">
            ${this._art(album.artwork_url, 300, "art", album.media_type === "playlist" ? "mdi:playlist-music" : "mdi:album")}
            <span class="title">${esc(album.name)}</span>
            <span class="sub">${esc(album.artist ?? "")}</span>
          </button>`,
      )
      .join("");
    return `<div class="grid">${tiles}</div>`;
  }

  _playlistItems(playlists) {
    return this._layout === "list" ? this._playlistList(playlists) : this._albums(playlists);
  }

  // A playlist row opens the playlist, like its tile, and plays it from the buttons.
  _playlistList(playlists) {
    this._keep(playlists);
    const t = this._t;
    return playlists
      .map(
        (playlist) => `
          <div class="row">
            ${this._art(playlist.artwork_url, 120, "thumb", "mdi:playlist-music")}
            <button class="meta" data-action="open" data-key="${esc(playlist.media_type)}/${esc(playlist.id)}">
              <span class="title">${esc(playlist.name)}</span>
            </button>
            <button class="icon accent" data-action="play" data-url="${esc(playlist.url)}" data-enqueue="replace" title="${esc(t.play)}">
              <ha-icon icon="mdi:play"></ha-icon>
            </button>
            <button class="icon" data-action="more" title="${esc(t.more)}" aria-expanded="false">
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          <div class="actions" hidden>
            ${this._chip(playlist.url, "next", t.play_next)}
            ${this._chip(playlist.url, "add", t.add)}
          </div>`,
      )
      .join("");
  }

  _artists(artists) {
    this._keep(artists);
    const chips = artists
      .map(
        (artist) => `
          <button class="chip" data-action="open" data-key="artist/${esc(artist.id)}">
            <ha-icon icon="mdi:account-music" style="--mdc-icon-size: 18px"></ha-icon>${esc(artist.name)}
          </button>`,
      )
      .join("");
    return `<div class="artists">${chips}</div>`;
  }
}

// The visual editor of the card, made of Home Assistant's own form.

const SONOS_SPEAKERS = { entity: { multiple: true, filter: { domain: "media_player", integration: "sonos" } } };

const editorSchema = (t) => [
  { name: "entities", selector: SONOS_SPEAKERS },
  {
    type: "grid",
    name: "",
    schema: [
      { name: "height", selector: { text: {} } },
      { name: "helper_groups", selector: { boolean: {} } },
    ],
  },
  {
    name: "groups",
    selector: {
      object: {
        multiple: true,
        label_field: "name",
        fields: {
          name: { label: t.name, required: true, selector: { text: {} } },
          entities: { label: t.entities, required: true, selector: SONOS_SPEAKERS },
        },
      },
    },
  },
  {
    name: "radio",
    selector: {
      object: {
        multiple: true,
        label_field: "name",
        description_field: "url",
        fields: {
          name: { label: t.name, required: true, selector: { text: {} } },
          url: { label: t.url, required: true, selector: { text: { type: "url" } } },
          image: { label: t.image, selector: { text: { type: "url" } } },
        },
      },
    },
  },
  {
    type: "expandable",
    name: "line_in",
    icon: "mdi:record-player",
    schema: [
      { name: "name", selector: { text: {} } },
      { name: "icon", selector: { icon: { placeholder: "mdi:record-player" } } },
      { name: "script", selector: { entity: { filter: { domain: "script" } } } },
    ],
  },
];

// Return the card config of what the form holds, leaving out the options left at
// their default, so the YAML stays as short as written by hand.
const cleanConfig = (config) => {
  const result = { ...config };
  for (const key of ["entities", "groups", "radio"]) {
    if (Array.isArray(result[key]) && !result[key].length) {
      delete result[key];
    }
  }
  if (!result.height) {
    delete result.height;
  }
  if (result.helper_groups !== false) {
    delete result.helper_groups;
  }
  if (result.line_in) {
    const lineIn = Object.fromEntries(Object.entries(result.line_in).filter(([, value]) => value));
    if (Object.keys(lineIn).length) {
      result.line_in = lineIn;
    } else {
      delete result.line_in;
    }
  }
  return result;
};

class AppleMusicCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) {
      this._form.hass = hass;
    } else {
      this._render();
    }
  }

  get _t() {
    const language = this._hass?.locale?.language ?? this._hass?.language ?? "en";
    return (STRINGS[language.split("-")[0]] ?? STRINGS.en).editor;
  }

  async _render() {
    if (!this._hass || !this._config) {
      return;
    }
    if (!this._form) {
      // The dashboard loads ha-form for the editors of its own cards only: the
      // editor of the entities card brings it and the entity pickers along.
      if (!customElements.get("ha-form") && window.loadCardHelpers) {
        const helpers = await window.loadCardHelpers();
        const card = await helpers.createCardElement({ type: "entities", entities: [] });
        await card.constructor.getConfigElement?.();
      }
      if (this._form) {
        return;
      }
      const t = this._t;
      this._form = document.createElement("ha-form");
      this._form.schema = editorSchema(t);
      this._form.computeLabel = (field) => t[field.name] ?? field.label ?? field.name;
      this._form.computeHelper = (field) => t[`${field.name}_helper`];
      this._form.addEventListener("value-changed", (event) => {
        event.stopPropagation();
        this._config = cleanConfig(event.detail.value);
        this.dispatchEvent(
          new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }),
        );
      });
      this.append(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { helper_groups: true, ...this._config };
  }
}

if (!customElements.get("apple-music-card-editor")) {
  customElements.define("apple-music-card-editor", AppleMusicCardEditor);
}

if (!customElements.get("apple-music-card")) {
  customElements.define("apple-music-card", AppleMusicCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "apple-music-card",
    name: "Apple Music",
    description: "Search Apple Music and play it on your Sonos speakers.",
    documentationURL: "https://github.com/laurensdehoorne/homeassistant-apple",
  });
}
