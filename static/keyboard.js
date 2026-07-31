// On-screen touch keyboard: Korean (2-beolsik, via HangulComposer) + English fallback.
// Self-contained so it works regardless of the Pi OS's own input-method setup.

const KO_ROWS = [
  [
    ["ㅂ", "ㅃ"], ["ㅈ", "ㅉ"], ["ㄷ", "ㄸ"], ["ㄱ", "ㄲ"], ["ㅅ", "ㅆ"],
    ["ㅛ", "ㅛ"], ["ㅕ", "ㅕ"], ["ㅑ", "ㅑ"], ["ㅐ", "ㅒ"], ["ㅔ", "ㅖ"],
  ],
  [
    ["ㅁ", "ㅁ"], ["ㄴ", "ㄴ"], ["ㅇ", "ㅇ"], ["ㄹ", "ㄹ"], ["ㅎ", "ㅎ"],
    ["ㅗ", "ㅗ"], ["ㅓ", "ㅓ"], ["ㅏ", "ㅏ"], ["ㅣ", "ㅣ"],
  ],
  [
    ["ㅋ", "ㅋ"], ["ㅌ", "ㅌ"], ["ㅊ", "ㅊ"], ["ㅍ", "ㅍ"],
    ["ㅠ", "ㅠ"], ["ㅜ", "ㅜ"], ["ㅡ", "ㅡ"],
  ],
];

const EN_ROWS = [
  ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
  ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
  ["z", "x", "c", "v", "b", "n", "m"],
];

const VOWELS = new Set(["ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅜ", "ㅛ", "ㅠ", "ㅡ", "ㅣ"]);

class VirtualKeyboard {
  constructor(inputEl, containerEl) {
    this.input = inputEl;
    this.container = containerEl;
    this.mode = "ko"; // "ko" | "en"
    this.shift = false;
    this.composer = new HangulComposer((text) => {
      this.input.value = text;
      this.input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    this._render();
  }

  show() {
    this.composer.reset(this.input.value || "");
    this.container.classList.remove("hidden");
  }

  hide() {
    this.container.classList.add("hidden");
  }

  _key(label, onTap, extraClass = "") {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `kb-key ${extraClass}`;
    btn.textContent = label;
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      onTap();
    });
    return btn;
  }

  _render() {
    this.container.innerHTML = "";
    const rows = this.mode === "ko" ? KO_ROWS : EN_ROWS.map((r) => r.map((c) => [c, c.toUpperCase()]));

    rows.forEach((row) => {
      const rowEl = document.createElement("div");
      rowEl.className = "kb-row";
      row.forEach(([base, shifted]) => {
        const label = this.shift ? shifted : base;
        rowEl.appendChild(
          this._key(label, () => {
            if (this.mode === "ko") {
              if (VOWELS.has(label)) this.composer.inputVowel(label);
              else this.composer.inputConsonant(label);
            } else {
              this.composer.inputRaw(label);
            }
          })
        );
      });
      this.container.appendChild(rowEl);
    });

    const ctrlRow = document.createElement("div");
    ctrlRow.className = "kb-row";
    ctrlRow.appendChild(
      this._key(this.mode === "ko" ? "shift" : "SHIFT", () => {
        this.shift = !this.shift;
        this._render();
      }, "kb-wide")
    );
    ctrlRow.appendChild(
      this._key(this.mode === "ko" ? "En" : "한", () => {
        this.mode = this.mode === "ko" ? "en" : "ko";
        this.shift = false;
        this.composer.commitCurrent();
        this._render();
      }, "kb-wide")
    );
    ctrlRow.appendChild(this._key("space", () => this.composer.inputRaw(" "), "kb-space"));
    ctrlRow.appendChild(this._key("⌫", () => this.composer.backspace(), "kb-wide"));
    ctrlRow.appendChild(this._key("완료", () => this.hide(), "kb-wide"));
    this.container.appendChild(ctrlRow);
  }
}
