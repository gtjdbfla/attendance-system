// Minimal 2-beolsik Hangul input composer (jamo -> syllable block assembly).
// Implements the standard KS X 1026-1 composition/decomposition rules,
// including compound vowel/jongseong combination and the jongseong-migrates-
// to-next-choseong rule when a vowel follows a completed syllable.

const CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
const JUNG = ["ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅘ", "ㅙ", "ㅚ", "ㅛ", "ㅜ", "ㅝ", "ㅞ", "ㅟ", "ㅠ", "ㅡ", "ㅢ", "ㅣ"];
const JONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];

const JUNG_COMBINE = {
  "ㅗㅏ": "ㅘ", "ㅗㅐ": "ㅙ", "ㅗㅣ": "ㅚ",
  "ㅜㅓ": "ㅝ", "ㅜㅔ": "ㅞ", "ㅜㅣ": "ㅟ",
  "ㅡㅣ": "ㅢ",
};

const JONG_COMBINE = {
  "ㄱㅅ": "ㄳ", "ㄴㅈ": "ㄵ", "ㄴㅎ": "ㄶ",
  "ㄹㄱ": "ㄺ", "ㄹㅁ": "ㄻ", "ㄹㅂ": "ㄼ", "ㄹㅅ": "ㄽ", "ㄹㅌ": "ㄾ", "ㄹㅍ": "ㄿ", "ㄹㅎ": "ㅀ",
  "ㅂㅅ": "ㅄ",
};

const JONG_DECOMPOSE = {};
for (const [pair, combined] of Object.entries(JONG_COMBINE)) {
  JONG_DECOMPOSE[combined] = [pair[0], pair[1]];
}

function composeSyllable(cur) {
  if (cur.jung === null) return cur.cho;
  const choIdx = CHO.indexOf(cur.cho);
  const jungIdx = JUNG.indexOf(cur.jung);
  const jongIdx = cur.jong ? JONG.indexOf(cur.jong) : 0;
  return String.fromCharCode(0xac00 + (choIdx * 21 + jungIdx) * 28 + jongIdx);
}

function decomposeSyllable(char) {
  const code = char.charCodeAt(0);
  if (code < 0xac00 || code > 0xd7a3) {
    if (CHO.includes(char)) return { cho: char, jung: null, jong: null };
    return null;
  }
  const offset = code - 0xac00;
  const jongIdx = offset % 28;
  const jungIdx = Math.floor(offset / 28) % 21;
  const choIdx = Math.floor(offset / 28 / 21);
  return { cho: CHO[choIdx], jung: JUNG[jungIdx], jong: jongIdx === 0 ? null : JONG[jongIdx] };
}

class HangulComposer {
  constructor(onChange) {
    this.committed = "";
    this.cur = null;
    this.onChange = onChange;
  }

  get text() {
    return this.committed + (this.cur ? composeSyllable(this.cur) : "");
  }

  emit() {
    this.onChange(this.text);
  }

  commitCurrent() {
    if (this.cur) {
      this.committed += composeSyllable(this.cur);
      this.cur = null;
    }
  }

  reset(initialText = "") {
    this.committed = initialText;
    this.cur = null;
  }

  inputConsonant(jamo) {
    if (!this.cur) {
      this.cur = { cho: jamo, jung: null, jong: null };
    } else if (this.cur.jung === null) {
      this.commitCurrent();
      this.cur = { cho: jamo, jung: null, jong: null };
    } else if (this.cur.jong === null) {
      if (JONG.includes(jamo)) {
        this.cur.jong = jamo;
      } else {
        this.commitCurrent();
        this.cur = { cho: jamo, jung: null, jong: null };
      }
    } else {
      const combined = JONG_COMBINE[this.cur.jong + jamo];
      if (combined) {
        this.cur.jong = combined;
      } else {
        this.commitCurrent();
        this.cur = { cho: jamo, jung: null, jong: null };
      }
    }
    this.emit();
  }

  inputVowel(jamo) {
    if (!this.cur) {
      this.cur = { cho: "ㅇ", jung: jamo, jong: null };
    } else if (this.cur.jung === null) {
      this.cur.jung = jamo;
    } else if (this.cur.jong === null) {
      const combined = JUNG_COMBINE[this.cur.jung + jamo];
      if (combined) {
        this.cur.jung = combined;
      } else {
        this.commitCurrent();
        this.cur = { cho: "ㅇ", jung: jamo, jong: null };
      }
    } else {
      const decomposed = JONG_DECOMPOSE[this.cur.jong];
      let movingCho;
      if (decomposed) {
        this.cur.jong = decomposed[0];
        movingCho = decomposed[1];
      } else {
        movingCho = this.cur.jong;
        this.cur.jong = null;
      }
      this.commitCurrent();
      this.cur = { cho: movingCho, jung: jamo, jong: null };
    }
    this.emit();
  }

  inputRaw(char) {
    this.commitCurrent();
    this.committed += char;
    this.emit();
  }

  backspace() {
    if (this.cur) {
      if (this.cur.jong) {
        this.cur.jong = null;
      } else if (this.cur.jung) {
        this.cur.jung = null;
      } else {
        this.cur = null;
      }
    } else if (this.committed.length) {
      const last = this.committed[this.committed.length - 1];
      this.committed = this.committed.slice(0, -1);
      const decomposed = decomposeSyllable(last);
      if (decomposed) {
        if (decomposed.jong) decomposed.jong = null;
        else if (decomposed.jung) decomposed.jung = null;
        else decomposed.cho = null;
        this.cur = decomposed.cho ? decomposed : null;
      } else {
        this.cur = null;
      }
    }
    this.emit();
  }
}
