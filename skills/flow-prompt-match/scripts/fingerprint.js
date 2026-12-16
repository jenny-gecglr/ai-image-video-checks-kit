// Fingerprint a prompt the same way match_prompts.py does.
// Paste this file into a browser console (or load it in Node), then:
//   promptFingerprint(textShownOnTheItem)        -> "#1a2b3c4d"
//   promptFingerprint(textShownOnTheItem, 400)   -> same, 400 is the default length
// It only computes a hash. It does not read the page or send anything.
function promptFingerprint(text, length = 400) {
  const normalised = text
    .replace(/[\u201c\u201d]/g, '"')
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
  const head = Array.from(normalised).slice(0, length).join("");
  let h = 5381;
  for (let i = 0; i < head.length; i++) {
    h = (Math.imul(h, 33) + head.charCodeAt(i)) >>> 0;
  }
  return "#" + h.toString(16);
}

if (typeof module !== "undefined") {
  module.exports = promptFingerprint;
}
